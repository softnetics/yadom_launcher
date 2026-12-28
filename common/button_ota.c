#include "button_ota.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "esp_app_desc.h"
#include "esp_event.h"
#include "esp_http_server.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "esp_ota_ops.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "yadom_link.h"

#if __has_include("secrets.h")
#include "secrets.h"   // WIFI_NETWORKS: the shooter's main/secrets.h (git-ignored)
#else
#error "main/secrets.h is missing: the shooter's WiFi list, which the button joins for OTA"
#endif

#define WINDOW_US       (5 * 60 * 1000000LL)   // stays up this long after the last request
#define HOSTNAME        "yadom-button"

static const char *TAG = "ota";
static const struct { const char *ssid, *pass; } networks[] = WIFI_NETWORKS;
#define NETWORK_COUNT (int)(sizeof networks / sizeof networks[0])

static const uint8_t *link_key;
static int network, fails;
static volatile bool connected, busy;
static volatile int64_t deadline;

static void keep_open(void) { deadline = esp_timer_get_time() + WINDOW_US; }

// ---------------------------------------------------------------- WiFi
static void use_network(int i)
{
    wifi_config_t cfg = {0};
    strncpy((char *)cfg.sta.ssid, networks[i].ssid, sizeof cfg.sta.ssid);
    strncpy((char *)cfg.sta.password, networks[i].pass, sizeof cfg.sta.password);
    esp_wifi_set_config(WIFI_IF_STA, &cfg);
}

static void on_event(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    if (base == WIFI_EVENT && id == WIFI_EVENT_STA_START) {
        esp_wifi_set_ps(WIFI_PS_NONE);
        esp_wifi_connect();
    } else if (base == WIFI_EVENT && id == WIFI_EVENT_STA_DISCONNECTED) {
        connected = false;
        if (++fails >= 3) {   // try the next network, round and round
            fails = 0;
            network = (network + 1) % NETWORK_COUNT;
            use_network(network);
        }
        esp_wifi_connect();
    } else if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) {
        ip_event_got_ip_t *e = data;
        fails = 0;
        connected = true;
        ESP_LOGW(TAG, "OTA mode on %s: http://" IPSTR "/", networks[network].ssid, IP2STR(&e->ip_info.ip));
    }
}

static void wifi_start(void)
{
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    esp_netif_t *sta = esp_netif_create_default_wifi_sta();
    esp_netif_set_hostname(sta, HOSTNAME);
    wifi_init_config_t init = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&init));
    ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));
    ESP_ERROR_CHECK(esp_event_handler_register(WIFI_EVENT, ESP_EVENT_ANY_ID, on_event, NULL));
    ESP_ERROR_CHECK(esp_event_handler_register(IP_EVENT, IP_EVENT_STA_GOT_IP, on_event, NULL));
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    use_network(network);
    ESP_ERROR_CHECK(esp_wifi_start());
}

// ---------------------------------------------------------------- HTTP
static esp_err_t root_get(httpd_req_t *req)
{
    keep_open();
    const esp_app_desc_t *app = esp_app_get_description();
    uint8_t mac[6];
    esp_wifi_get_mac(WIFI_IF_STA, mac);
    char body[256];
    snprintf(body, sizeof body,
             "yadom button\nversion %s (%s %s)\nmac %02x:%02x:%02x:%02x:%02x:%02x\nrunning from %s\n",
             app->version, app->date, app->time, mac[0], mac[1], mac[2], mac[3], mac[4], mac[5],
             esp_ota_get_running_partition()->label);
    httpd_resp_set_type(req, "text/plain");
    return httpd_resp_sendstr(req, body);
}

static esp_err_t fail(httpd_req_t *req, httpd_err_code_t code, const char *why)
{
    ESP_LOGW(TAG, "upload refused: %s", why);
    busy = false;
    keep_open();
    return httpd_resp_send_err(req, code, why);
}

static esp_err_t ota_post(httpd_req_t *req)
{
    busy = true;
    keep_open();
    char hex[24];
    if (httpd_req_get_hdr_value_str(req, "X-Tag", hex, sizeof hex) != ESP_OK || strlen(hex) != 16)
        return fail(req, HTTPD_400_BAD_REQUEST, "missing X-Tag (use tools/button_ota.py)");
    uint64_t want = strtoull(hex, NULL, 16);
    int left = req->content_len;
    if (left <= 0) return fail(req, HTTPD_400_BAD_REQUEST, "empty image");

    const esp_partition_t *part = esp_ota_get_next_update_partition(NULL);
    if (!part || left > (int)part->size) return fail(req, HTTPD_400_BAD_REQUEST, "image too big for the OTA slot");
    esp_ota_handle_t h;
    if (esp_ota_begin(part, OTA_WITH_SEQUENTIAL_WRITES, &h) != ESP_OK)
        return fail(req, HTTPD_500_INTERNAL_SERVER_ERROR, "can't start OTA");
    ESP_LOGW(TAG, "receiving %d bytes into %s", left, part->label);

    static uint8_t buf[4096];
    yl_sip_t sip;
    yl_sip_init(&sip, link_key);
    while (left > 0) {
        int n = httpd_req_recv(req, (char *)buf, left < (int)sizeof buf ? left : (int)sizeof buf);
        if (n == HTTPD_SOCK_ERR_TIMEOUT) continue;
        if (n <= 0) { esp_ota_abort(h); return fail(req, HTTPD_400_BAD_REQUEST, "upload cut off"); }
        yl_sip_update(&sip, buf, n);
        if (esp_ota_write(h, buf, n) != ESP_OK) {
            esp_ota_abort(h);
            return fail(req, HTTPD_500_INTERNAL_SERVER_ERROR, "flash write failed");
        }
        left -= n;
        keep_open();
    }
    if (yl_sip_final(&sip) != want) {   // nothing boots unless it was signed with the link key
        esp_ota_abort(h);
        return fail(req, HTTPD_403_FORBIDDEN, "wrong tag: not signed with this button's link key");
    }
    if (esp_ota_end(h) != ESP_OK) return fail(req, HTTPD_400_BAD_REQUEST, "not a valid image for this chip");
    if (esp_ota_set_boot_partition(part) != ESP_OK)
        return fail(req, HTTPD_500_INTERNAL_SERVER_ERROR, "can't switch boot slot");

    httpd_resp_set_type(req, "text/plain");
    httpd_resp_sendstr(req, "ok: rebooting into the new firmware\n");
    ESP_LOGW(TAG, "new image in %s, rebooting", part->label);
    vTaskDelay(pdMS_TO_TICKS(500));
    esp_restart();
    return ESP_OK;
}

// ---------------------------------------------------------------- entry points
void button_ota_run(const uint8_t key[16], void (*led)(int on))
{
    link_key = key;
    wifi_start();
    httpd_handle_t srv;
    httpd_config_t cfg = HTTPD_DEFAULT_CONFIG();
    ESP_ERROR_CHECK(httpd_start(&srv, &cfg));
    httpd_uri_t root = {.uri = "/", .method = HTTP_GET, .handler = root_get};
    httpd_uri_t ota = {.uri = "/ota", .method = HTTP_POST, .handler = ota_post};
    httpd_register_uri_handler(srv, &root);
    httpd_register_uri_handler(srv, &ota);

    keep_open();
    while (busy || esp_timer_get_time() < deadline) {
        if (busy) {                 // receiving: steady
            led(1);
            vTaskDelay(pdMS_TO_TICKS(100));
        } else if (!connected) {    // joining WiFi: 2 Hz
            led(1); vTaskDelay(pdMS_TO_TICKS(250));
            led(0); vTaskDelay(pdMS_TO_TICKS(250));
        } else {                    // ready: a blip every 2 s
            led(1); vTaskDelay(pdMS_TO_TICKS(60));
            led(0); vTaskDelay(pdMS_TO_TICKS(1940));
        }
    }
    ESP_LOGW(TAG, "OTA window closed");
    led(0);
    httpd_stop(srv);
    esp_wifi_stop();
}

void button_ota_confirm(void)
{
    esp_ota_img_states_t st;
    if (esp_ota_get_state_partition(esp_ota_get_running_partition(), &st) == ESP_OK &&
        st == ESP_OTA_IMG_PENDING_VERIFY) {
        esp_ota_mark_app_valid_cancel_rollback();
        ESP_LOGW(TAG, "new firmware confirmed");
    }
}
