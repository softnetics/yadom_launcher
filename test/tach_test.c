// Host test for main/tach_core.c
//
//   gcc -std=c11 -Wall -Wextra -D_USE_MATH_DEFINES -I main test/tach_test.c main/tach_core.c -lm -o build/tach_test && build/tach_test

#include "tach_core.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

static int fails = 0;
#define CHECK(cond, msg) do { if (!(cond)) { fails++; printf("FAIL %s:%d  %s\n", __FILE__, __LINE__, msg); } } while (0)

#define FS     40000.0
#define BASE   2220            // ~1689 mV, the bench SS49E at rest
#define HI     395             // 300 mV
#define LO     197             // 150 mV
#define PEAK   1100            // ~+840 mV, bench S pole close up

static unsigned rng = 1;
static int noise(int amp) { rng = rng * 1103515245u + 12345u; return (int)((rng >> 16) % (2 * amp + 1)) - amp; }

// One wheel turning at rpm for `seconds`, magnets at angles ang[] (deg), bump width w (fraction of
// a turn), sensor resting at base + drift per second, +-n counts of noise.
static void run(tach_wheel_t *w, double rpm, double seconds, const double *ang, int nmag, double width,
                int base, double drift, int n)
{
    long samples = (long)(seconds * FS);
    for (long i = 0; i < samples; i++) {
        double t = (double)(w->now) / FS;
        double turn = fmod(t * rpm / 60.0, 1.0);
        double v = base + drift * t;
        for (int m = 0; m < nmag; m++) {
            double d = fabs(turn - ang[m] / 360.0);
            if (d > 0.5) d = 1.0 - d;
            if (d < width) v += PEAK * 0.5 * (1.0 + cos(M_PI * d / width));   // smooth bump
        }
        tach_core_sample(w, (int)lround(v) + noise(n));
    }
}

int main(void)
{
    tach_wheel_t w;
    const double two[2] = {0.0, 180.0};
    const double tm = 0.03;                     // half width: ~6 % of a turn between the edges

    // steady speeds, 2 magnets
    const double speeds[] = {300, 3000, 12000, 25000};
    for (int i = 0; i < 4; i++) {
        tach_core_init(&w, HI, LO, 2);
        run(&w, speeds[i], 0.6, two, 2, tm, BASE, 0, 40);
        float r = tach_core_rpm(&w, FS, (uint64_t)(0.25 * FS));
        char msg[80];
        snprintf(msg, sizeof msg, "%.0f rpm read as %.1f", speeds[i], r);
        CHECK(fabs(r - speeds[i]) < speeds[i] * 0.01, msg);
        long expect = lround(speeds[i] / 60.0 * 2 * 0.6);
        CHECK(labs((long)w.pulses - expect) <= 1, "every pass counted");
        printf("  %6.0f rpm -> %8.1f   pulses %lu  peak %d  base %d\n", speeds[i], r,
               (unsigned long)w.pulses, w.peak, tach_core_base(&w));
    }

    // uneven magnets (170 / 190 deg apart): a full turn still gives the right speed
    {
        const double uneven[2] = {0.0, 170.0};
        tach_core_init(&w, HI, LO, 2);
        run(&w, 6000, 0.5, uneven, 2, tm, BASE, 0, 40);
        float r = tach_core_rpm(&w, FS, (uint64_t)(0.25 * FS));
        CHECK(fabs(r - 6000) < 60, "uneven magnets average over a turn");
    }

    // noise alone never counts
    {
        tach_core_init(&w, HI, LO, 2);
        run(&w, 0, 1.0, two, 0, tm, BASE, 0, 150);
        CHECK(w.pulses == 0, "noise of +-150 counts makes no pulses");
        CHECK(tach_core_rpm(&w, FS, (uint64_t)(0.25 * FS)) == 0.0f, "stopped reads 0");
    }

    // resting level drifts 200 counts/s (warm-up): still counts every pass
    {
        tach_core_init(&w, HI, LO, 2);
        run(&w, 5000, 1.0, two, 2, tm, BASE, 200, 40);
        long expect = lround(5000 / 60.0 * 2 * 1.0);
        CHECK(labs((long)w.pulses - expect) <= 1, "drifting base still counts every pass");
        CHECK(abs(tach_core_base(&w) - (BASE + 200)) < 60, "base follows the drift (sits on the low side of the noise)");
    }

    // wheel stops: rpm drops to 0 after the timeout
    {
        tach_core_init(&w, HI, LO, 2);
        run(&w, 8000, 0.3, two, 2, tm, BASE, 0, 40);
        CHECK(tach_core_rpm(&w, FS, (uint64_t)(0.25 * FS)) > 7900, "spinning before the stop");
        run(&w, 0, 0.3, two, 0, tm, BASE, 0, 40);
        CHECK(tach_core_rpm(&w, FS, (uint64_t)(0.25 * FS)) == 0.0f, "0 after 300 ms without a pulse");
    }

    // booted with a magnet parked under the sensor (first samples at the peak): no pass is lost
    {
        tach_core_init(&w, HI, LO, 2);
        run(&w, 3000, 1.0, two, 2, tm, BASE, 0, 40);   // turn 0 = magnet 0 right under it
        CHECK(labs((long)w.pulses - 100) <= 1, "parked magnet at boot: every pass after it counts");
    }

    // too few pulses for a full turn: 0, not a half-turn guess
    {
        tach_core_init(&w, HI, LO, 2);
        run(&w, 600, 0.06, two, 2, tm, BASE, 0, 40);   // 0.6 of a turn
        CHECK(tach_core_rpm(&w, FS, (uint64_t)(0.25 * FS)) == 0.0f, "no full turn yet reads 0");
    }

    printf(fails ? "tach_test: %d FAILED\n" : "tach_test: all passed\n", fails);
    return fails != 0;
}
