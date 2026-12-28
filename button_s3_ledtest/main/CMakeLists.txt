idf_component_register(SRCS "main.c"
                    INCLUDE_DIRS "."
                    PRIV_REQUIRES esp_wifi esp_netif esp_event esp_driver_gpio esp_http_server nvs_flash)
# WIFI_NETWORKS from the shooter's main/secrets.h (git-ignored), so the test joins the same network
target_include_directories(${COMPONENT_LIB} PRIVATE "${CMAKE_CURRENT_LIST_DIR}/../../main")
