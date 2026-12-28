idf_component_register(SRCS "main.c" "../../common/yadom_link.c" "../../common/button_ota.c"
                    INCLUDE_DIRS "." "../../common"
                    PRIV_INCLUDE_DIRS "../../main"   # the shooter's secrets.h: WiFi list for OTA mode
                    PRIV_REQUIRES esp_wifi esp_netif esp_event esp_driver_gpio esp_driver_ledc esp_timer nvs_flash esp_http_server app_update)
