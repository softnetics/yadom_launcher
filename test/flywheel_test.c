// Host test for main/flywheel_core.c against a motor model (XING-E Pro 2207 1800KV, Ø45 wheel) on 12 V and 24 V
//
//   gcc -std=c11 -Wall -Wextra -D_USE_MATH_DEFINES -I main test/flywheel_test.c main/flywheel_core.c -lm -o build/flywheel_test && build/flywheel_test

#include "flywheel_core.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

static int fails = 0;
#define CHECK(cond, msg) do { if (!(cond)) { fails++; printf("FAIL %s:%d  %s\n", __FILE__, __LINE__, msg); } } while (0)

#define KE (60.0 / (2 * M_PI * 1800))
static double J = 9.56e-6, R = 0.10, drag = 1.0;     // J: 5.9 J at 25 m/s
static double supply, volt, w[2], peak_w, peak_v;
static bool stuck, silent, jam_reading;
static fw_t f;

static float erpm_quantised(double rad_s)            // 9-bit mantissa period, 7 pole pairs
{
    double rpm = rad_s * 60 / (2 * M_PI);
    if (rpm < 200) return 0;
    long us = lround(60e6 / (rpm * 7)), e = 0;
    while (us >> e > 511) e++;
    return (float)(60e6 / ((us >> e) << e) / 7);
}

static void tick(double round_j)                     // round_j = energy each wheel gives up in this ms
{
    fw_meas_t m[2];
    for (int k = 0; k < 2; k++) {
        m[k] = (fw_meas_t){ !silent && rand() % 50, erpm_quantised(w[k]) };      // 2 % of the replies lost
        if (jam_reading && rand() % 40 == 0) m[k].rpm = 30000;                   // corrupt but passed the checksum
    }
    fw_step(&f, m);
    double bus = 0;
    for (int k = 0; k < 2; k++) {
        for (int s = 0; s < 10; s++) {
            double i = f.w[k].u > 0 ? (f.w[k].u * volt - KE * w[k]) / R : 0;
            if (i > 35) i = 35;
            if (i < -35) i = -35;
            double t = KE * i - (w[k] > 1 ? drag * KE * (1.2 + 2.0 * pow(w[k] / 1111, 2)) : 0);
            w[k] += t / J * 1e-4;
            if (w[k] < 0 || stuck) w[k] = 0;
            if (s == 0 && i > 0) bus += i * f.w[k].u;
            if (f.w[k].u * volt > peak_v) peak_v = f.w[k].u * volt;
        }
        double e = 0.5 * J * w[k] * w[k] - round_j;
        w[k] = e > 0 ? sqrt(2 * e / J) : 0;
    }
    if (bus * volt > peak_w) peak_w = bus * volt;
}

static void reset(void)
{
    volt = supply; w[0] = w[1] = 0; peak_w = peak_v = 0; stuck = silent = jam_reading = false;
    fw_init(&f, (float)(1800 * supply));
    for (int i = 0; i < 10; i++) tick(0);
}

static double run_until(fw_state_t s, double max_s)
{
    for (int i = 0; i < max_s * 1000; i++) { tick(0); if (f.state == s) return i / 1000.0; }
    return -1;
}

static void shot(double joule)                       // round in the wheels 30-36 ms after the push
{
    CHECK(fw_shot_begin(&f), "shot starts when ready");
    for (int i = 0; i < 305; i++) tick(i >= 30 && i < 36 ? joule / 6 : 0);
}

static void all(void)
{
    printf("supply %.0f V\n", supply);
    const float speeds[] = { 2000, 2500, 5000, 6700, 10600 };
    for (int s = 0; s < 5; s++) for (int v = 0; v < 3; v++) {
        reset();
        R = v == 1 ? 0.2 : 0.10; drag = v == 2 ? 2.5 : 1.0;
        fw_set_target(&f, speeds[s], true, true);
        CHECK(!fw_shot_begin(&f), "no shot during spin-up");
        double t = run_until(FW_READY, 4);
        CHECK(t >= 1.5 && t < 2.2, "ready after the ramp");
        // case 2 (2.5x the drag) tests the loop only: there the drag alone takes about 120 W
        if (v != 2) CHECK(peak_w < 96, "spin-up stays inside the power budget");
        double lo = 1e9, hi = 0;
        for (int i = 0; i < 3000; i++) {
            tick(0);
            double rpm = w[i & 1] * 60 / (2 * M_PI);
            if (rpm < lo) lo = rpm;
            if (rpm > hi) hi = rpm;
        }
        printf("%6.0f rpm case %d: ready %.2f s, holds %+.2f/%+.2f %%, peak %.0f W\n", speeds[s], v, t,
               100 * (lo / speeds[s] - 1), 100 * (hi / speeds[s] - 1), peak_w);
        CHECK(lo > speeds[s] * 0.98 && hi < speeds[s] * 1.02, "holds +-2 %");
        CHECK(f.state == FW_READY, "stays ready");
    }
    R = 0.10; drag = 1;

    // 1 V sag during the spin-up
    reset(); fw_set_target(&f, 10600, true, true);
    for (int i = 0; i < 700; i++) tick(0);
    volt = supply - 1;
    CHECK(run_until(FW_READY, 4) >= 0, "ready despite a 1 V sag");

    // a round, then no round, with corrupt readings on the line
    reset(); jam_reading = true; fw_set_target(&f, 5900, true, true);
    CHECK(run_until(FW_READY, 4) >= 0, "corrupt readings do not block ready");
    shot(0.45);
    printf("shot: dip %.1f / %.1f %%, %.0f ms after the push\n", 100 * f.w[0].dip, 100 * f.w[1].dip, 1000 * f.w[0].dip_s);
    CHECK(f.shot == FW_SHOT_SEEN && f.w[0].dip > 0.08 && f.w[0].dip < 0.16, "round seen");
    CHECK(run_until(FW_READY, 1) >= 0, "recovers for the next shot");
    for (int i = 0; i < 300; i++) tick(0);
    CHECK(run_until(FW_READY, 1) >= 0, "ready again");      // two corrupt readings in a row drop it for 0.1 s; the rig waits too
    shot(0);
    CHECK(f.shot == FW_SHOT_MISSED, "empty push is not a shot");

    // faults cut the throttle
    reset(); stuck = true; fw_set_target(&f, 5000, true, true);
    CHECK(run_until(FW_FAULT, 2) >= 0 && f.fault == FW_STALL && f.w[0].u == 0 && f.w[1].u == 0, "stall");
    reset(); fw_set_target(&f, 5000, true, true); run_until(FW_READY, 4); silent = true;
    CHECK(run_until(FW_FAULT, 0.15) >= 0 && f.fault == FW_BLIND && f.w[0].u == 0, "lost telemetry");
    reset(); volt = 5; fw_set_target(&f, 10600, true, true);
    CHECK(run_until(FW_FAULT, 6) >= 0 && f.fault == FW_LATE, "cannot reach speed");
    CHECK(!fw_shot_begin(&f), "no shot after a fault");
    volt = supply; fw_set_target(&f, 5000, true, true);
    CHECK(run_until(FW_READY, 5) >= 0, "a new target clears the fault");
    fw_set_target(&f, 0, false, false);
    CHECK(f.state == FW_OFF && f.w[0].u == 0, "stop");

    // one wheel only
    reset(); fw_set_target(&f, 2500, true, false);
    CHECK(run_until(FW_READY, 4) >= 0 && w[1] == 0, "one wheel alone");
    CHECK(!fw_shot_begin(&f), "no shot on one wheel");

    // a wheel that cannot keep up gets full throttle: still no more than 12 V at the motor
    reset(); drag = 60; fw_set_target(&f, 10600, true, true);
    run_until(FW_FAULT, 6);
    CHECK(peak_v > 11 && peak_v < 12.1, "motor voltage capped");
    drag = 1;
}

int main(void)
{
    supply = 12; all();
    supply = 24; all();

    printf(fails ? "flywheel: %d FAILED\n" : "flywheel: OK\n", fails);
    return fails != 0;
}
