// Bench test for the button board (XIAO ESP32-S3): switch its LEDs from the PC over WiFi.
// Not the button firmware -- flash button_s3/ back when done.
//
//   http://yadom-button.local/            page with on / off buttons
//   http://yadom-button.local/led?on=1    on   (on=0 off; plain-text answer, for curl)
//
// Drives both the XIAO's own orange user LED (GPIO21, lights when low) and the case LED on
// D10 (GPIO9, through 330R to GND). Joins the networks in the shooter's main/secrets.h.

#include <string.h>
#include "driver/gpio.h"
#include "esp_event.h"
#include "esp_http_server.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "mdns.h"
#include "nvs_flash.h"

#if __has_include("secrets.h")
#include "secrets.h"   // WIFI_NETWORKS, the shooter's file (git-ignored)
#else
#error "../main/secrets.h is missing: the shooter's WiFi list"
#endif

#define PIN_USER_LED    GPIO_NUM_21     // on the XIAO, active low
#define PIN_CASE_LED    GPIO_NUM_9      // D10
#define HOSTNAME        "yadom-button"

static const char *TAG = "ledtest";
static const struct { const char *ssid, *pass; } networks[] = WIFI_NETWORKS;
#define NETWORK_COUNT (int)(sizeof networks / sizeof networks[0])
static int network, fails;
static bool lit;

static void led(bool on)
{
    lit = on;
    gpio_set_level(PIN_USER_LED, !on);
    gpio_set_level(PIN_CASE_LED, on);
}

// ---------------------------------------------------------------- WiFi
static void use_network(int i)
{
    wifi_config_t cfg = {0};
    strncpy((char *)cfg.sta.ssid, networks[i].ssid, sizeof cfg.sta.ssid);
    strncpy((char *)cfg.sta.password, networks[i].pass, sizeof cfg.sta.password);
    esp_wifi_set_config(WIFI_IF_STA, &cfg);
    ESP_LOGI(TAG, "connecting to %s", networks[i].ssid);
}

static void on_event(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    if (base == WIFI_EVENT && id == WIFI_EVENT_STA_START) {
        esp_wifi_set_ps(WIFI_PS_NONE);   // answer at once
        esp_wifi_connect();
    } else if (base == WIFI_EVENT && id == WIFI_EVENT_STA_DISCONNECTED) {
        ESP_LOGW(TAG, "disconnected from %s, reason %d", networks[network].ssid,
                 ((wifi_event_sta_disconnected_t *)data)->reason);
        if (++fails >= 3) {
            fails = 0;
            network = (network + 1) % NETWORK_COUNT;
            use_network(network);
        }
        esp_wifi_connect();
    } else if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) {
        ip_event_got_ip_t *e = data;
        fails = 0;
        ESP_LOGI(TAG, "%s: http://" IPSTR "/  or  http://%s.local/", networks[network].ssid,
                 IP2STR(&e->ip_info.ip), HOSTNAME);
        for (int i = 0; i < 3; i++) {   // three blinks: on the network
            led(true); vTaskDelay(pdMS_TO_TICKS(100));
            led(false); vTaskDelay(pdMS_TO_TICKS(100));
        }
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
    ESP_ERROR_CHECK(esp_event_handler_register(WIFI_EVENT, ESP_EVENT_ANY_ID, on_event, NULL));
    ESP_ERROR_CHECK(esp_event_handler_register(IP_EVENT, IP_EVENT_STA_GOT_IP, on_event, NULL));
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    use_network(network);
    ESP_ERROR_CHECK(esp_wifi_start());
    ESP_ERROR_CHECK(mdns_init());
    mdns_hostname_set(HOSTNAME);
    mdns_service_add(NULL, "_http", "_tcp", 80, NULL, 0);
}

// ---------------------------------------------------------------- HTTP
static const char PAGE[] =
    "<!doctype html><meta name=viewport content='width=device-width'><title>Button LED</title>"
    "<style>body{font:18px sans-serif;margin:24px}button{font-size:22px;padding:14px 28px;margin:6px}</style>"
    "<h3>Button board LED: <span id=s>?</span></h3>"
    "<button onclick=go(1)>On</button><button onclick=go(0)>Off</button>"
    "<script>function go(v){fetch('/led?on='+v).then(r=>r.text()).then(t=>s.textContent=t)}"
    "fetch('/led').then(r=>r.text()).then(t=>s.textContent=t)</script>";

static esp_err_t root_get(httpd_req_t *req)
{
    httpd_resp_set_type(req, "text/html");
    return httpd_resp_send(req, PAGE, HTTPD_RESP_USE_STRLEN);
}

static esp_err_t led_get(httpd_req_t *req)
{
    char q[32], v[4];
    if (httpd_req_get_url_query_str(req, q, sizeof q) == ESP_OK &&
        httpd_query_key_value(q, "on", v, sizeof v) == ESP_OK) {
        led(v[0] == '1');
        ESP_LOGI(TAG, "LED %s", lit ? "on" : "off");
    }
    httpd_resp_set_type(req, "text/plain");
    return httpd_resp_sendstr(req, lit ? "on\n" : "off\n");
}

static void http_start(void)
{
    httpd_handle_t h;
    httpd_config_t cfg = HTTPD_DEFAULT_CONFIG();
    ESP_ERROR_CHECK(httpd_start(&h, &cfg));
    httpd_uri_t root = {.uri = "/", .method = HTTP_GET, .handler = root_get};
    httpd_uri_t ledu = {.uri = "/led", .method = HTTP_GET, .handler = led_get};
    httpd_register_uri_handler(h, &root);
    httpd_register_uri_handler(h, &ledu);
}

void app_main(void)
{
    gpio_config_t out = {.pin_bit_mask = BIT64(PIN_USER_LED) | BIT64(PIN_CASE_LED), .mode = GPIO_MODE_OUTPUT};
    gpio_config(&out);
    led(false);

    esp_err_t err = nvs_flash_init();
    if (err == ESP_ERR_NVS_NO_FREE_PAGES || err == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        nvs_flash_erase();
        nvs_flash_init();
    }
    wifi_start();
    http_start();
    for (;;) {   // status every 2 s, so a late serial reader still sees where it is
        vTaskDelay(pdMS_TO_TICKS(2000));
        wifi_ap_record_t ap;
        esp_netif_ip_info_t ip = {0};
        esp_netif_get_ip_info(esp_netif_get_handle_from_ifkey("WIFI_STA_DEF"), &ip);
        if (esp_wifi_sta_get_ap_info(&ap) == ESP_OK)
            ESP_LOGI(TAG, "on %s ch %d rssi %d  ip " IPSTR, (char *)ap.ssid, ap.primary, ap.rssi, IP2STR(&ip.ip));
        else
            ESP_LOGI(TAG, "not connected (trying %s)", networks[network].ssid);
    }
}
