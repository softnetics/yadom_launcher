// SS49E linear hall sensor + magnet polarity test on the XIAO ESP32-S3 (button stand-in board).
// Wire SS49E (branded face toward you, legs down, left to right): 1 VCC -> 3V3, 2 GND -> GND,
// 3 OUT -> D3 (GPIO4, ADC1 ch3). Power it from 3V3, not 5V: the output swings across
// the supply and the ADC tops out near 3.1 V.
// Output sits at ~VCC/2 with no field; it rises with a SOUTH pole at the branded face and falls
// with a NORTH pole.
// Every 10 ms D3 is read; a line is printed only when it moves >= STEP_MV from the last
// value printed for it.
#include <stdio.h>
#include <stdlib.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/gpio.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"
#include "esp_timer.h"

#define PIN_USER_LED GPIO_NUM_21   // lit when low
#define STEP_MV      30            // print when a pin moved this much since its last print
#define FIELD_MV     60            // |out - baseline| above this counts as a magnet (LED on)
#define SAMPLES      8

static const struct { const char *name; gpio_num_t gpio; adc_channel_t ch; } pins[] = {
    {"D3", GPIO_NUM_4, ADC_CHANNEL_3},
};
#define N (sizeof pins / sizeof pins[0])

static adc_oneshot_unit_handle_t adc;
static adc_cali_handle_t cali;

static int read_mv(int i)
{
    int sum = 0, raw, mv;
    for (int k = 0; k < SAMPLES; k++) {
        adc_oneshot_read(adc, pins[i].ch, &raw);
        adc_cali_raw_to_voltage(cali, raw, &mv);
        sum += mv;
    }
    return sum / SAMPLES;
}

void app_main(void)
{
    adc_oneshot_unit_init_cfg_t ucfg = {.unit_id = ADC_UNIT_1};
    ESP_ERROR_CHECK(adc_oneshot_new_unit(&ucfg, &adc));
    adc_oneshot_chan_cfg_t ccfg = {.atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_DEFAULT};
    for (int i = 0; i < N; i++) {
        ESP_ERROR_CHECK(adc_oneshot_config_channel(adc, pins[i].ch, &ccfg));
    }
    adc_cali_curve_fitting_config_t kcfg = {.unit_id = ADC_UNIT_1, .atten = ADC_ATTEN_DB_12,
                                            .bitwidth = ADC_BITWIDTH_DEFAULT};
    ESP_ERROR_CHECK(adc_cali_create_scheme_curve_fitting(&kcfg, &cali));

    gpio_config_t out = {.pin_bit_mask = BIT64(PIN_USER_LED), .mode = GPIO_MODE_OUTPUT};
    gpio_config(&out);
    gpio_set_level(PIN_USER_LED, 1);

    vTaskDelay(pdMS_TO_TICKS(100));
    int base[N], shown[N];
    for (int i = 0; i < N; i++) base[i] = shown[i] = read_mv(i);
    printf("\nhall_test SS49E: D3 every 10 ms, prints on a change >= %d mV\n", STEP_MV);
    printf("baseline (keep magnets away at boot):");
    for (int i = 0; i < N; i++) printf(" %s=%d", pins[i].name, base[i]);
    printf(" mV\n");

    for (;;) {
        bool field = false;
        for (int i = 0; i < N; i++) {
            int mv = read_mv(i);
            int d = mv - base[i];
            if (abs(d) >= FIELD_MV) field = true;   // only pins with a sensor on them
            if (abs(mv - shown[i]) >= STEP_MV) {
                shown[i] = mv;
                const char *pole = abs(d) < FIELD_MV ? "no field"
                                 : d > 0 ? "SOUTH at the branded face" : "NORTH at the branded face";
                printf("%8.3f s  %-3s %5d mV  %+5d mV  %s\n", esp_timer_get_time() / 1e6,
                       pins[i].name, mv, d, pole);
            }
        }
        gpio_set_level(PIN_USER_LED, field ? 0 : 1);
        vTaskDelay(1);
    }
}
