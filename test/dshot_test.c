// Host test for main/dshot_core.c
//
//   gcc -std=c11 -Wall -Wextra -I main test/dshot_test.c main/dshot_core.c -lm -o build/dshot_test && build/dshot_test

#include "dshot_core.h"
#include <math.h>
#include <stdio.h>
#include <string.h>

static int fails = 0;
#define CHECK(cond, msg) do { if (!(cond)) { fails++; printf("FAIL %s:%d  %s\n", __FILE__, __LINE__, msg); } } while (0)

#define BIT 106.67f     // 40 MHz ticks of one reply bit at DShot300
#define GAP 480

// What the pin shows: our frame, the pause, then the ESC's reply built the way the ESC builds it.
static size_t line(dshot_run_t *r, uint16_t frame, int reply12, float clock, int flip)
{
    size_t n = 0;
    for (int b = 15; b >= 0; b--) {
        int low = frame >> b & 1 ? 100 : 50;
        r[n++] = (dshot_run_t){ 0, low };
        r[n++] = (dshot_run_t){ 1, 133 - low };
    }
    if (reply12 < 0) { r[n - 1].ticks = 0; return n; }
    r[n - 1].ticks = 1200;
    static const uint8_t code[16] = { 0x19, 0x1B, 0x12, 0x13, 0x1D, 0x15, 0x16, 0x17, 0x1A, 0x09, 0x0A, 0x0B, 0x1E, 0x0D, 0x0E, 0x0F };
    unsigned crc = ~(reply12 ^ reply12 >> 4 ^ reply12 >> 8) & 0xF, w = reply12 << 4 | crc, gcr = 0;
    for (int s = 12; s >= 0; s -= 4) gcr = gcr << 5 | code[w >> s & 0xF];
    int level = 0, run = 1;
    for (int b = 19; b >= 0; b--) {
        int next = level ^ (gcr >> b & 1);
        if (b == flip) next ^= 1;
        if (next == level) { run++; continue; }
        r[n++] = (dshot_run_t){ level, (uint16_t)(run * BIT * clock) };
        level = next; run = 1;
    }
    if (level == 0) r[n++] = (dshot_run_t){ 0, (uint16_t)(run * BIT * clock) };
    r[n++] = (dshot_run_t){ 1, 0 };
    return n;
}

int main(void)
{
    dshot_run_t r[80];
    float e = -1;

    // published example: throttle 1046 without telemetry = 0x82C, plain checksum 6, inverted 9
    CHECK(dshot_frame(1046, false) == 0x82C9, "frame and inverted checksum");
    CHECK(dshot_throttle(0) == 0 && dshot_throttle(-1) == 0 && dshot_throttle(NAN) == 0, "stop");
    CHECK(dshot_throttle(1e-6f) == 48 && dshot_throttle(1) == 2047 && dshot_throttle(9) == 2047, "throttle limits");

    // every period the ESC can send, with its clock 5 % off either way
    int bad = 0;
    for (int p = 1; p < 0xFFF; p++) {
        int us = (p & 0x1FF) << (p >> 9);
        if (!us) continue;
        for (int c = -1; c <= 1; c++) {
            size_t n = line(r, dshot_frame(700, false), p, 1 + 0.05f * c, -1);
            if (dshot_decode(r, n, BIT, GAP, &e) != DSHOT_REPLY_OK || fabsf(e * us / 60e6f - 1) > 1e-5f) bad++;
        }
    }
    CHECK(bad == 0, "every period decodes");
    CHECK(dshot_decode(r, line(r, 0x000F, 0xFFF, 1, -1), BIT, GAP, &e) == DSHOT_REPLY_OK && e == 0, "stopped = 0 rpm");

    int slipped = 0;
    for (int b = 0; b < 20; b++)
        if (dshot_decode(r, line(r, 0x000F, 0x5A7, 1, b), BIT, GAP, &e) == DSHOT_REPLY_OK) slipped++;
    CHECK(slipped == 0, "one wrong level is rejected");
    CHECK(dshot_decode(r, line(r, 0x000F, -1, 1, -1), BIT, GAP, &e) == DSHOT_REPLY_NONE, "silent ESC");
    CHECK(dshot_decode(r, 0, BIT, GAP, &e) == DSHOT_REPLY_NO_ECHO, "nothing on the pin");
    CHECK(dshot_decode(r, 10, BIT, GAP, &e) == DSHOT_REPLY_NO_ECHO, "half a frame");

    printf(fails ? "dshot: %d FAILED\n" : "dshot: OK\n", fails);
    return fails != 0;
}
