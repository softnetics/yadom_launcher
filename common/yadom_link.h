// Table button <-> shooter radio protocol (ESP-NOW). Shared by the shooter (main/) and the
// button (button/main/). Pure C: tested on the computer by test/link_test.c.
//
// Every message carries the sender's MAC and a 64-bit SipHash-2-4 tag made with a 16-byte key
// both sides share (common/link_secrets.h, git-ignored). The tag stops forged and spoofed
// messages; the press counter (seq) stops replays: the shooter only acts on a seq higher than the
// last one it saw from that button, and answers a repeat of the last seq (a retry) with the same
// result without firing again.
//
//   button --PRESS{seq}-->           shooter      --ACK{seq, result, queue position}--> button
//   button --PAIR{seq}--> (broadcast) shooter     --PAIR_OK{seq}--> button
#pragma once

#include <stdbool.h>
#include <stdint.h>

#define YL_VERSION 2   // 2: battery field dropped (the button has no battery sense)

enum {
    YL_PRESS = 1,
    YL_PAIR = 2,
    YL_ACK = 3,
    YL_PAIR_OK = 4,
};

// ACK results
enum {
    YL_QUEUED = 0,         // will fire; queue_pos 0 = next
    YL_EMPTY = 1,          // magazine empty: reload first
    YL_NO_TARGET = 2,      // paired, but no table position set
    YL_OUT_OF_RANGE = 3,   // position can't be reached (too far / too close / outside pan)
    YL_NOT_FITTED = 4,     // shooter not calibrated yet
    YL_QUEUE_FULL = 5,
    YL_NOT_PAIRED = 6,     // PAIR outside the pairing window
};

typedef struct __attribute__((packed)) {
    uint8_t version;
    uint8_t type;
    uint8_t mac[6];        // sender's own MAC: the tag binds the message to it
    uint32_t seq;          // button press counter; replies echo it
    uint8_t result;        // YL_QUEUED.. (shooter -> button)
    uint8_t queue_pos;
    uint8_t tag[8];        // SipHash-2-4 over everything above
} yl_msg_t;

void yl_sign(yl_msg_t *m, const uint8_t key[16]);
// true if the tag is right and the claimed MAC is the one the radio saw
bool yl_verify(const yl_msg_t *m, const uint8_t key[16], const uint8_t src_mac[6]);

uint64_t yl_siphash(const uint8_t key[16], const void *data, int len);

// The same SipHash-2-4 fed in pieces (button OTA: the image arrives in chunks).
// yl_sip_final(after any split of the data) == yl_siphash(the whole data).
typedef struct {
    uint64_t v0, v1, v2, v3;
    uint64_t len;
    uint8_t buf[8];
    int nbuf;
} yl_sip_t;

void yl_sip_init(yl_sip_t *s, const uint8_t key[16]);
void yl_sip_update(yl_sip_t *s, const void *data, int len);
uint64_t yl_sip_final(yl_sip_t *s);
