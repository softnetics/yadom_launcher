#include "tach.h"
#include "tach_core.h"
#include "config.h"
#include <stdio.h>
#include <string.h>
#include "esp_adc/adc_continuous.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "tach";

#define FRAME_SAMPLES 256                                  // per DMA frame, all wheels interleaved
#define FRAME_BYTES   (FRAME_SAMPLES * SOC_ADC_DIGI_RESULT_BYTES)

static adc_continuous_handle_t adc;
static TaskHandle_t task;
static int n_on;                                           // wheels sampling
static adc_channel_t chan[2];
static bool on[2];
static tach_wheel_t wheel[2];                              // written by the tach task only
static tach_wheel_info_t pub[2];                           // published copy, under lock
static portMUX_TYPE lock = portMUX_INITIALIZER_UNLOCKED;

static int mv_to_counts(int mv) { return (int)(mv / TACH_MV_PER_COUNT + 0.5f); }
static int counts_to_mv(int c) { return (int)(c * TACH_MV_PER_COUNT + 0.5f); }

static bool IRAM_ATTR on_frame(adc_continuous_handle_t h, const adc_continuous_evt_data_t *e, void *arg)
{
    BaseType_t woken = pdFALSE;
    vTaskNotifyGiveFromISR(task, &woken);
    return woken == pdTRUE;
}

static void tach_task(void *arg)
{
    static uint8_t raw[FRAME_BYTES];
    static adc_continuous_data_t s[FRAME_SAMPLES];
    const float fs = (float)TACH_SAMPLE_HZ / n_on;         // per wheel
    const uint64_t timeout = (uint64_t)(fs * TACH_TIMEOUT_MS / 1000.0f);
    for (;;) {
        ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(100));
        uint32_t len, n;
        while (adc_continuous_read(adc, raw, sizeof raw, &len, 0) == ESP_OK) {
            if (adc_continuous_parse_data(adc, raw, len, s, &n) != ESP_OK) continue;
            for (uint32_t i = 0; i < n; i++) {
                if (!s[i].valid) continue;
                for (int k = 0; k < 2; k++)
                    if (on[k] && s[i].channel == chan[k]) tach_core_sample(&wheel[k], (int)s[i].raw_data);
            }
        }
        tach_wheel_info_t next[2] = {0};
        for (int k = 0; k < 2; k++) {
            if (!on[k]) continue;
            next[k].on = true;
            next[k].rpm = tach_core_rpm(&wheel[k], fs, timeout);
            next[k].base_mv = counts_to_mv(tach_core_base(&wheel[k]));
            next[k].peak_mv = counts_to_mv(wheel[k].peak);
            next[k].pulses = wheel[k].pulses;
        }
        portENTER_CRITICAL(&lock);
        memcpy(pub, next, sizeof pub);
        portEXIT_CRITICAL(&lock);
    }
}

void tach_init(void)
{
    if (!TACH_ON) {
        ESP_LOGI(TAG, "off (config.h TACH_ON 0)");
        return;
    }
    const int pins[2] = {PIN_TACH_A, PIN_TACH_B};
    adc_digi_pattern_config_t pat[2];
    for (int k = 0; k < 2; k++) {
        if (pins[k] == GPIO_NUM_NC) continue;
        adc_unit_t unit;
        if (adc_continuous_io_to_channel(pins[k], &unit, &chan[k]) != ESP_OK || unit != ADC_UNIT_1) {
            ESP_LOGE(TAG, "wheel %c: GPIO%d is not an ADC1 pad, off", 'A' + k, pins[k]);
            continue;
        }
        on[k] = true;
        tach_core_init(&wheel[k], mv_to_counts(TACH_HI_MV), mv_to_counts(TACH_LO_MV), TACH_MAGNETS);
        pat[n_on++] = (adc_digi_pattern_config_t){.atten = ADC_ATTEN_DB_12, .channel = chan[k],
                                                   .unit = ADC_UNIT_1, .bit_width = SOC_ADC_DIGI_MAX_BITWIDTH};
    }
    if (!n_on) {
        ESP_LOGI(TAG, "no tach pins set (config.h PIN_TACH_A/B), off");
        return;
    }
    adc_continuous_handle_cfg_t hcfg = {.max_store_buf_size = 4 * FRAME_BYTES, .conv_frame_size = FRAME_BYTES};
    ESP_ERROR_CHECK(adc_continuous_new_handle(&hcfg, &adc));
    adc_continuous_config_t cfg = {.pattern_num = n_on, .adc_pattern = pat, .sample_freq_hz = TACH_SAMPLE_HZ,
                                   .conv_mode = ADC_CONV_SINGLE_UNIT_1, .format = ADC_DIGI_OUTPUT_FORMAT_TYPE2};
    ESP_ERROR_CHECK(adc_continuous_config(adc, &cfg));
    adc_continuous_evt_cbs_t cbs = {.on_conv_done = on_frame};
    xTaskCreate(tach_task, "tach", 4096, NULL, 6, &task);
    ESP_ERROR_CHECK(adc_continuous_register_event_callbacks(adc, &cbs, NULL));
    ESP_ERROR_CHECK(adc_continuous_start(adc));
    ESP_LOGI(TAG, "%d wheel(s) at %d Hz each", n_on, TACH_SAMPLE_HZ / n_on);
}

void tach_get(int k, tach_wheel_info_t *out)
{
    portENTER_CRITICAL(&lock);
    *out = pub[k & 1];
    portEXIT_CRITICAL(&lock);
}

int tach_json(char *buf, size_t len)
{
    tach_wheel_info_t w[2];
    tach_get(0, &w[0]);
    tach_get(1, &w[1]);
    int n = snprintf(buf, len, "\"tach\":{");
    for (int k = 0; k < 2 && n < (int)len; k++)
        n += snprintf(buf + n, len - n, "%s\"%c\":{\"on\":%s,\"rpm\":%.0f,\"base\":%d,\"peak\":%d,\"pulses\":%lu}",
                      k ? "," : "", 'a' + k, w[k].on ? "true" : "false", w[k].rpm, w[k].base_mv,
                      w[k].peak_mv, (unsigned long)w[k].pulses);
    if (n < (int)len) n += snprintf(buf + n, len - n, "}");
    return n;
}
