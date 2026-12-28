// RDS3225 tilt bench test on D3 (GPIO4), driven from the USB serial terminal.
//   <number>  go to that tilt, nose up +, clamped to -45..45 like main/config.h
//   c / u / d centre (0) / full up (+45) / full down (-45)
// Prints the pulse, so a level head gives TILT_CENTER_US directly. Moves are ramped like the firmware's.
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include "driver/gpio.h"
#include "driver/ledc.h"
#include "driver/usb_serial_jtag.h"
#include "driver/usb_serial_jtag_vfs.h"
#include "esp_check.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#define PIN_TILT   GPIO_NUM_4
#define CENTER_US  1500.0f
#define SPAN_DEG   270.0f
#define TILT_LIMIT 45.0f
#define RATE_DPS   60.0f    // slower than the firmware's 120, easier on USB power
#define STEP_MS    20

static float cur = 0;

static float pulse_us(float up_deg)
{
    return CENTER_US + up_deg * 2000 / SPAN_DEG;    // same as TILT_DIR -1 in main/config.h: nose up is the longer pulse
}

static void write_us(float us)
{
    ledc_set_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0, (uint32_t)(us * ((1 << 14) - 1) / 20000.0f));
    ledc_update_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0);
}

static void go(float deg)
{
    if (deg < -TILT_LIMIT) deg = -TILT_LIMIT;
    if (deg > TILT_LIMIT) deg = TILT_LIMIT;
    float step = RATE_DPS * STEP_MS / 1000;
    while (fabsf(deg - cur) > step) {
        cur += deg > cur ? step : -step;
        write_us(pulse_us(cur));
        vTaskDelay(pdMS_TO_TICKS(STEP_MS));
    }
    cur = deg;
    write_us(pulse_us(cur));
    printf("-> %+.1f deg (%.0f us)\n", cur, pulse_us(cur));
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
        .gpio_num = PIN_TILT,
        .speed_mode = LEDC_LOW_SPEED_MODE,
        .channel = LEDC_CHANNEL_0,
        .timer_sel = LEDC_TIMER_0,
    };
    ESP_ERROR_CHECK(ledc_channel_config(&ch));

    printf("\nTilt test: type an angle -45..45 (nose up +), c = centre, u = up, d = down, then Enter\n");
    go(0);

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
        if (line[0] == 'c') go(0);
        else if (line[0] == 'u') go(TILT_LIMIT);
        else if (line[0] == 'd') go(-TILT_LIMIT);
        else {
            char *end;
            float deg = strtof(line, &end);
            if (end != line && *end == 0) go(deg);
            else printf("? type an angle -45..45, c, u or d\n");
        }
    }
}
