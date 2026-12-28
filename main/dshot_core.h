// Bidirectional DShot: frame encoding and eRPM reply decoding. Pure C: tested by test/dshot_test.c.
//
// Frame: 11-bit value, telemetry bit, 4-bit checksum. In bidirectional mode the line idles high, the
// frame is sent inverted and its checksum is inverted. About 30 us later the ESC answers on the same
// wire with 21 bits at 5/4 of the DShot bit rate: a leading 0, then 20 bits where a level change means 1
// and no change means 0. Those 20 bits are 4 GCR symbols -> 16 bits: eee mmmmmmmmm cccc, the time of one
// electrical turn in us (m << e) and a checksum.
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define DSHOT_THROTTLE_MIN  48      // 0 = stop, 1-47 = commands
#define DSHOT_THROTTLE_MAX  2047
#define DSHOT_CMD_DIR_NORMAL    20  // until the ESC loses power; motor stopped, sent at least 6 times
#define DSHOT_CMD_DIR_REVERSED  21

typedef enum {
    DSHOT_REPLY_OK = 0,
    DSHOT_REPLY_NO_ECHO,    // our own frame was not seen on the pin: wiring or pin fault
    DSHOT_REPLY_NONE,       // no answer: ESC off, or its firmware has no bidirectional DShot
    DSHOT_REPLY_BAD,        // an answer that fails the GCR table or the checksum
} dshot_reply_t;

typedef struct { uint8_t level; uint16_t ticks; } dshot_run_t;     // ticks 0 = line idle from here on

uint16_t dshot_frame(uint16_t value, bool telemetry);      // bidirectional checksum
uint16_t dshot_throttle(float u);                          // u 0..1 -> 0 (stop) or 48..2047
// runs = everything seen on the pin from the start of our own frame. gap = ticks no bit can last,
// but shorter than the pause before the reply. bit = ticks of one reply bit.
dshot_reply_t dshot_decode(const dshot_run_t *runs, size_t n, float bit, uint16_t gap, float *erpm);
