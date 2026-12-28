// Flywheel tach: SS49E per wheel on ADC1 continuous (DMA), pulse logic in tach_core.c.
// Pins and thresholds in config.h (PIN_TACH_A / PIN_TACH_B, TACH_*). A wheel whose pin is
// GPIO_NUM_NC is off and reads 0.
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

void tach_init(void);

typedef struct {
    bool on;            // pin set and sampling
    float rpm;          // 0 when stopped (no pulse for TACH_TIMEOUT_MS) or not on
    int base_mv;        // sensor resting output
    int peak_mv;        // height of the last magnet pass above base (sets TACH_HI_MV / the gap)
    uint32_t pulses;    // magnet passes since boot
} tach_wheel_info_t;

void tach_get(int wheel, tach_wheel_info_t *out);   // wheel 0 = A (+), 1 = B (-)
// "tach":{"a":{..},"b":{..}} fragment without braces around it, for /state
int tach_json(char *buf, size_t len);
