idf_component_register(SRCS "main.c" "settings.c" "outputs.c" "launcher.c" "aim.c" "ballistic.c" "targets.c" "shotq.c" "presslog.c" "link.c" "net.c" "web.c" "console.c" "tach.c" "tach_core.c"
                         "../common/yadom_link.c"
                    INCLUDE_DIRS "." "../common"
                    PRIV_REQUIRES esp_driver_ledc esp_driver_gpio esp_wifi esp_netif esp_event
                                  esp_http_server esp_timer app_update nvs_flash lwip esp_adc)
