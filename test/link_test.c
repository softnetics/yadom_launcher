// Host test for common/yadom_link.c
//
//   gcc -std=c11 -Wall -Wextra -I common test/link_test.c common/yadom_link.c -o build/link_test && build/link_test

#include "yadom_link.h"
#include <stdio.h>
#include <string.h>

static int fails = 0;
#define CHECK(cond, msg) do { if (!(cond)) { fails++; printf("FAIL %s:%d  %s\n", __FILE__, __LINE__, msg); } } while (0)

int main(void)
{
    // SipHash-2-4 reference vectors (key 00..0f, message 00..len-1)
    uint8_t key[16], msg[64];
    for (int i = 0; i < 16; i++) key[i] = (uint8_t)i;
    for (int i = 0; i < 64; i++) msg[i] = (uint8_t)i;
    CHECK(yl_siphash(key, msg, 0) == 0x726fdb47dd0e0e31ULL, "vector len 0");
    CHECK(yl_siphash(key, msg, 15) == 0xa129ca6149be45e5ULL, "vector len 15");
    CHECK(yl_siphash(key, msg, 8) == 0x93f5f5799a932462ULL, "vector len 8");

    // streamed in any pieces == one shot
    uint8_t big[300];
    for (int i = 0; i < 300; i++) big[i] = (uint8_t)(i * 7 + 3);
    for (int len = 0; len <= 300; len += 13)
        for (int cut = 1; cut <= 11; cut += 2) {
            yl_sip_t s;
            yl_sip_init(&s, key);
            for (int at = 0; at < len; at += cut) yl_sip_update(&s, big + at, len - at < cut ? len - at : cut);
            CHECK(yl_sip_final(&s) == yl_siphash(key, big, len), "streamed SipHash differs");
        }

    const uint8_t button[6] = {0x34, 0x85, 0x18, 0x01, 0x02, 0x03}, other[6] = {0x34, 0x85, 0x18, 0x09, 0x09, 0x09};
    yl_msg_t m = {.type = YL_PRESS, .seq = 41};
    memcpy(m.mac, button, 6);
    yl_sign(&m, key);
    CHECK(yl_verify(&m, key, button), "good message rejected");
    CHECK(!yl_verify(&m, key, other), "accepted from another radio MAC");

    yl_msg_t t = m; t.seq = 42;
    CHECK(!yl_verify(&t, key, button), "accepted a changed seq");
    t = m; t.type = YL_PAIR;
    CHECK(!yl_verify(&t, key, button), "accepted a changed type");
    t = m; memcpy(t.mac, other, 6);
    CHECK(!yl_verify(&t, key, other), "accepted a re-addressed message");
    uint8_t wrong[16];
    memcpy(wrong, key, 16); wrong[15] ^= 1;
    CHECK(!yl_verify(&m, wrong, button), "accepted with a different key");
    CHECK(sizeof(yl_msg_t) == 22, "message size changed");   // v2: no battery field

    printf(fails ? "%d FAILED\n" : "all passed\n", fails);
    return fails != 0;
}
