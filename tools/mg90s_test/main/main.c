// MG90S bench test on D4 (GPIO5), driven from the USB serial terminal.
//   <number>  go to that angle, 0..180 (only 44..140 once the crank is on the yoke)
//   r / f     rest (44) / fire (140), same as main/config.h
#include <stdio.h>
#include <stdlib.h>
#include "driver/gpio.h"
#include "driver/ledc.h"
#include "driver/usb_serial_jtag.h"
#include "driver/usb_serial_jtag_vfs.h"
#include "esp_check.h"

#define PIN_PUSH  GPIO_NUM_5
#define REST_DEG  44.0f
#define FIRE_DEG  140.0f

static void go(float deg)
{
    if (deg < 0) deg = 0;
    if (deg > 180) deg = 180;
    float us = 500 + deg * 2000 / 180;
    ledc_set_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0, (uint32_t)(us * ((1 << 14) - 1) / 20000.0f));
    ledc_update_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0);
    printf("-> %.1f deg (%.0f us)\n", deg, us);
}

void app_main(void)
{
    // Motor driver inputs stay low, in case the driver is still powered
    gpio_config_t low = {.pin_bit_mask = BIT64(GPIO_NUM_9) | BIT64(GPIO_NUM_8) | BIT64(GPIO_NUM_7) | BIT64(GPIO_NUM_44),
                         .mode = GPIO_MODE_OUTPUT};
    ESP_ERROR_CHECK(gpio_config(&low));

    usb_serial_jtag_driver_config_t usb = USB_SERIAL_JTAG_DRIVER_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(usb_serial_jtag_driver_install(&usb));
    usb_serial_jtag_vfs_use_driver();
    setvbuf(stdout, NULL, _IONBF, 0);

    ledc_timer_config_t timer = {
        .speed_mode = LEDC_LOW_SPEED_MODE,
        .duty_resolution = LEDC_TIMER_14_BIT,
        .timer_num = LEDC_TIMER_0,
        .freq_hz = 50,
        .clk_cfg = LEDC_AUTO_CLK,
    };
    ESP_ERROR_CHECK(ledc_timer_config(&timer));
    ledc_channel_config_t ch = {
        .gpio_num = PIN_PUSH,
        .speed_mode = LEDC_LOW_SPEED_MODE,
        .channel = LEDC_CHANNEL_0,
        .timer_sel = LEDC_TIMER_0,
    };
    ESP_ERROR_CHECK(ledc_channel_config(&ch));

    printf("\nMG90S test: type an angle 0..180, r = rest, f = fire, then Enter\n");
    go(REST_DEG);

    char line[16];
    int n = 0;
    for (;;) {
        char c;
        if (usb_serial_jtag_read_bytes(&c, 1, portMAX_DELAY) <= 0) continue;
        if (c != '\r' && c != '\n') {
            if (n < (int)sizeof line - 1) line[n++] = c;
            putchar(c);
            continue;
        }
        if (n == 0) continue;
        line[n] = 0;
        n = 0;
        putchar('\n');
        if (line[0] == 'r') go(REST_DEG);
        else if (line[0] == 'f') go(FIRE_DEG);
        else {
            char *end;
            float deg = strtof(line, &end);
            if (end != line && *end == 0) go(deg);
            else printf("? type an angle 0..180, r or f\n");
        }
    }
}
