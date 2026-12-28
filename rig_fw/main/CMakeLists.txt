# The cores and the DShot driver live in ../../main: the turret firmware will use the same files.
idf_component_register(SRCS "main.c" "../../main/dshot_core.c" "../../main/dshot_rmt.c"
                            "../../main/flywheel_core.c" "../../main/safety.c"
                       INCLUDE_DIRS "." "../../main"
                       PRIV_REQUIRES esp_driver_rmt esp_driver_gpio esp_driver_usb_serial_jtag esp_hal_gpio esp_timer)
