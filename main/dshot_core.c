#include "dshot_core.h"

#define REPLY_BITS 21
#define FRAME_BITS 16

uint16_t dshot_frame(uint16_t value, bool telemetry)
{
    uint16_t v = (uint16_t)((value & 0x7FF) << 1 | (telemetry ? 1 : 0));
    uint16_t crc = ~(v ^ (v >> 4) ^ (v >> 8)) & 0xF;
    return (uint16_t)(v << 4 | crc);
}

uint16_t dshot_throttle(float u)
{
    if (!(u > 0.0f)) return 0;      // also NaN
    if (u > 1.0f) u = 1.0f;
    return (uint16_t)(DSHOT_THROTTLE_MIN + u * (DSHOT_THROTTLE_MAX - DSHOT_THROTTLE_MIN) + 0.5f);
}

static int gcr_nibble(uint32_t five)
{
    static const uint8_t code[16] = { 0x19, 0x1B, 0x12, 0x13, 0x1D, 0x15, 0x16, 0x17,
                                      0x1A, 0x09, 0x0A, 0x0B, 0x1E, 0x0D, 0x0E, 0x0F };
    for (int i = 0; i < 16; i++) if (code[i] == five) return i;
    return -1;
}

dshot_reply_t dshot_decode(const dshot_run_t *runs, size_t n, float bit, uint16_t gap, float *erpm)
{
    // our own frame: 16 low pulses, then a long high
    size_t i = 0, lows = 0;
    for (; i < n; i++) {
        if (runs[i].level == 0) lows++;
        else if (lows && (runs[i].ticks == 0 || runs[i].ticks >= gap)) break;
    }
    if (lows != FRAME_BITS) return DSHOT_REPLY_NO_ECHO;
    if (i >= n || runs[i].ticks == 0) return DSHOT_REPLY_NONE;
    i++;
    if (i >= n || runs[i].level != 0 || runs[i].ticks == 0) return DSHOT_REPLY_NONE;

    uint32_t v = 0;
    int bits = 0;
    for (; i < n && bits < REPLY_BITS && runs[i].ticks && runs[i].ticks < gap; i++) {
        int k = (int)(runs[i].ticks / bit + 0.5f);
        if (k < 1 || bits + k > REPLY_BITS) return DSHOT_REPLY_BAD;
        while (k--) { v = v << 1 | runs[i].level; bits++; }
    }
    while (bits < REPLY_BITS) { v = v << 1 | 1; bits++; }           // a high end merges with the idle line

    uint32_t gcr = (v ^ (v >> 1)) & 0xFFFFF;
    uint32_t w = 0;
    for (int s = 15; s >= 0; s -= 5) {
        int d = gcr_nibble(gcr >> s & 0x1F);
        if (d < 0) return DSHOT_REPLY_BAD;
        w = w << 4 | (uint32_t)d;
    }
    if (((w ^ w >> 4 ^ w >> 8 ^ w >> 12) & 0xF) != 0xF) return DSHOT_REPLY_BAD;
    uint32_t p = w >> 4;
    if (p == 0xFFF) { *erpm = 0.0f; return DSHOT_REPLY_OK; }        // stopped
    uint32_t us = (p & 0x1FF) << (p >> 9);
    if (us == 0) return DSHOT_REPLY_BAD;
    *erpm = 60e6f / us;
    return DSHOT_REPLY_OK;
}
