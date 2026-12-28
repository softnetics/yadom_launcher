#include "tach_core.h"
#include <string.h>

// The resting level climbs slowly (4096 samples, ~0.1 s at 40 kHz) and drops fast (64 samples): a
// magnet only ever pushes the output up, so a level that started on a parked magnet comes down
// within a couple of ms instead of hiding the first passes.
#define BASE_UP_SHIFT   12
#define BASE_DOWN_SHIFT 6

void tach_core_init(tach_wheel_t *w, int hi, int lo, int magnets)
{
    memset(w, 0, sizeof *w);
    w->hi = hi;
    w->lo = lo;
    w->magnets = magnets < 1 ? 1 : magnets > TACH_MAX_MAGNETS ? TACH_MAX_MAGNETS : magnets;
}

void tach_core_sample(tach_wheel_t *w, int raw)
{
    if (!w->started) {
        w->base_q8 = raw << 8;
        w->started = true;
    }
    int d = raw - (w->base_q8 >> 8);
    if (!w->in_pulse) {
        if (d >= w->hi) {
            w->in_pulse = true;
            w->start = w->now;
            w->cur_peak = d;
        } else {
            int32_t e = (raw << 8) - w->base_q8;
            w->base_q8 += e >> (e < 0 ? BASE_DOWN_SHIFT : BASE_UP_SHIFT);
        }
    } else {
        if (d > w->cur_peak) w->cur_peak = d;
        if (d < w->lo) {
            w->in_pulse = false;
            w->peak = w->cur_peak;
            w->t[w->pulses % (TACH_MAX_MAGNETS + 1)] = (w->start + w->now) / 2;
            w->pulses++;
        }
    }
    w->now++;
}

float tach_core_rpm(const tach_wheel_t *w, float sample_hz, uint64_t timeout_samples)
{
    uint32_t m = (uint32_t)w->magnets;
    if (w->pulses < m + 1) return 0.0f;
    uint64_t last = w->t[(w->pulses - 1) % (TACH_MAX_MAGNETS + 1)];
    uint64_t prev = w->t[(w->pulses - 1 - m) % (TACH_MAX_MAGNETS + 1)];
    if (w->now - last > timeout_samples || last <= prev) return 0.0f;
    return 60.0f * sample_hz / (float)(last - prev);
}

int tach_core_base(const tach_wheel_t *w)
{
    return w->base_q8 >> 8;
}
