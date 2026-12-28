// Flywheel tach, pulse detection only (no ESP-IDF): one SS49E per wheel, sampled at a fixed rate.
// The magnets face the sensor with their SOUTH pole, so each pass is a positive bump above the
// sensor's resting output (~VCC/2). A pass starts above base + hi and ends below base + lo
// (hysteresis); its time is the middle of the bump. The resting level is tracked slowly between
// pulses, so drift and a different sensor don't need a trim.
// Host test: test/tach_test.c
#pragma once

#include <stdbool.h>
#include <stdint.h>

#define TACH_MAX_MAGNETS 8

typedef struct {
    int hi, lo;              // counts above base: start / end of a pulse
    int magnets;             // pulses per revolution
    int32_t base_q8;         // resting level, counts * 256
    bool started;
    bool in_pulse;
    uint64_t now;            // samples seen
    uint64_t start;          // sample where the current pulse crossed hi
    int peak, cur_peak;      // counts above base: last finished pulse / the one running
    uint32_t pulses;         // finished pulses since init
    uint64_t t[TACH_MAX_MAGNETS + 1];   // middles of the last magnets + 1 pulses (ring)
} tach_wheel_t;

void tach_core_init(tach_wheel_t *w, int hi, int lo, int magnets);
void tach_core_sample(tach_wheel_t *w, int raw);
// rpm from the last full revolution (all magnets, so uneven spacing cancels); 0 before a full
// revolution has been seen or when no pulse came for timeout_samples
float tach_core_rpm(const tach_wheel_t *w, float sample_hz, uint64_t timeout_samples);
int tach_core_base(const tach_wheel_t *w);   // resting level, counts
