#include "net.h"
#include "config.h"
#include <string.h>
#include "esp_event.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/event_groups.h"
#include "mdns.h"

#if __has_include("secrets.h")
#include "secrets.h"   // WIFI_NETWORKS (git-ignored)
#else
#error "main/secrets.h is missing: copy main/secrets.example.h to main/secrets.h and fill it in"
#endif

static const char *TAG = "net";
static EventGroupHandle_t events;
#define CONNECTED_BIT BIT0

static const struct { const char *ssid, *pass; } networks[] = WIFI_NETWORKS;
#define NETWORK_COUNT (int)(sizeof networks / sizeof networks[0])
static int network, fails;

static void use_network(int i)
{
    wifi_config_t cfg = {0};
    strncpy((char *)cfg.sta.ssid, networks[i].ssid, sizeof cfg.sta.ssid);
    strncpy((char *)cfg.sta.password, networks[i].pass, sizeof cfg.sta.password);
    ESP_ERROR_CHECK_WITHOUT_ABORT(esp_wifi_set_config(WIFI_IF_STA, &cfg));   // called from the event handler too
    ESP_LOGI(TAG, "connecting to %s", networks[i].ssid);
}

static void on_event(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    if (base == WIFI_EVENT && id == WIFI_EVENT_STA_START) {
        // Before the first connect: STA_START comes from inside esp_wifi_start(), so setting
        // these after it in net_start() left the first attempt at full power with power save on.
        esp_wifi_set_ps(WIFI_PS_NONE);                     // lower latency
        esp_wifi_set_max_tx_power(WIFI_TX_POWER_QDBM);
        esp_wifi_connect();
    } else if (base == WIFI_EVENT && id == WIFI_EVENT_STA_DISCONNECTED) {
        xEventGroupClearBits(events, CONNECTED_BIT);
        if (++fails >= WIFI_TRIES_PER_NETWORK) {   // this one is gone: try the next, round and round
            fails = 0;
            network = (network + 1) % NETWORK_COUNT;
            use_network(network);
        }
        esp_wifi_connect();
    } else if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) {
        ip_event_got_ip_t *e = data;
        fails = 0;
        ESP_LOGI(TAG, "%s: http://" IPSTR "/  or  http://%s.local/", networks[network].ssid, IP2STR(&e->ip_info.ip), HOSTNAME);
        xEventGroupSetBits(events, CONNECTED_BIT);
    }
}

void net_start(void)
{
    events = xEventGroupCreate();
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
    ESP_ERROR_CHECK(esp_wifi_start());   // power + PS are set on STA_START, before the first connect

    xEventGroupWaitBits(events, CONNECTED_BIT, pdFALSE, pdTRUE, portMAX_DELAY);

    ESP_ERROR_CHECK(mdns_init());
    mdns_hostname_set(HOSTNAME);
    mdns_service_add(NULL, "_http", "_tcp", 80, NULL, 0);
}

bool net_connected(void)
{
    return xEventGroupGetBits(events) & CONNECTED_BIT;
}

int net_rssi(void)
{
    wifi_ap_record_t ap;
    return net_connected() && esp_wifi_sta_get_ap_info(&ap) == ESP_OK ? ap.rssi : 0;
}

void net_log_status(void)
{
    esp_netif_ip_info_t ip = {0};
    esp_netif_get_ip_info(esp_netif_get_handle_from_ifkey("WIFI_STA_DEF"), &ip);
    ESP_LOGI(TAG, "wifi %s  rssi %d dBm  " IPSTR, net_connected() ? "up" : "down", net_rssi(), IP2STR(&ip.ip));
}
