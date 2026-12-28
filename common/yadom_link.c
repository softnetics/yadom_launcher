#include "yadom_link.h"
#include <stddef.h>
#include <string.h>

// SipHash-2-4 (Aumasson & Bernstein), reference algorithm
#define ROTL(x, b) (uint64_t)(((x) << (b)) | ((x) >> (64 - (b))))
#define ROUND(v0, v1, v2, v3) do {                                         \
    v0 += v1; v1 = ROTL(v1, 13); v1 ^= v0; v0 = ROTL(v0, 32);              \
    v2 += v3; v3 = ROTL(v3, 16); v3 ^= v2;                                 \
    v0 += v3; v3 = ROTL(v3, 21); v3 ^= v0;                                 \
    v2 += v1; v1 = ROTL(v1, 17); v1 ^= v2; v2 = ROTL(v2, 32);              \
} while (0)

static uint64_t le64(const uint8_t *p)
{
    uint64_t v = 0;
    for (int i = 7; i >= 0; i--) v = (v << 8) | p[i];
    return v;
}

uint64_t yl_siphash(const uint8_t key[16], const void *data, int len)
{
    const uint8_t *in = data;
    uint64_t k0 = le64(key), k1 = le64(key + 8);
    uint64_t v0 = 0x736f6d6570736575ULL ^ k0, v1 = 0x646f72616e646f6dULL ^ k1;
    uint64_t v2 = 0x6c7967656e657261ULL ^ k0, v3 = 0x7465646279746573ULL ^ k1;
    int end = len - (len % 8);
    for (int i = 0; i < end; i += 8) {
        uint64_t m = le64(in + i);
        v3 ^= m;
        ROUND(v0, v1, v2, v3);
        ROUND(v0, v1, v2, v3);
        v0 ^= m;
    }
    uint64_t b = (uint64_t)len << 56;
    for (int i = 0; i < len % 8; i++) b |= (uint64_t)in[end + i] << (8 * i);
    v3 ^= b;
    ROUND(v0, v1, v2, v3);
    ROUND(v0, v1, v2, v3);
    v0 ^= b;
    v2 ^= 0xff;
    for (int i = 0; i < 4; i++) ROUND(v0, v1, v2, v3);
    return v0 ^ v1 ^ v2 ^ v3;
}

void yl_sip_init(yl_sip_t *s, const uint8_t key[16])
{
    uint64_t k0 = le64(key), k1 = le64(key + 8);
    s->v0 = 0x736f6d6570736575ULL ^ k0;
    s->v1 = 0x646f72616e646f6dULL ^ k1;
    s->v2 = 0x6c7967656e657261ULL ^ k0;
    s->v3 = 0x7465646279746573ULL ^ k1;
    s->len = 0;
    s->nbuf = 0;
}

static void sip_block(yl_sip_t *s, uint64_t m)
{
    s->v3 ^= m;
    ROUND(s->v0, s->v1, s->v2, s->v3);
    ROUND(s->v0, s->v1, s->v2, s->v3);
    s->v0 ^= m;
}

void yl_sip_update(yl_sip_t *s, const void *data, int len)
{
    const uint8_t *in = data;
    s->len += (uint64_t)len;
    while (len > 0 && s->nbuf > 0) {   // top up a part block left from last time
        s->buf[s->nbuf++] = *in++;
        len--;
        if (s->nbuf == 8) { sip_block(s, le64(s->buf)); s->nbuf = 0; }
    }
    for (; len >= 8; in += 8, len -= 8) sip_block(s, le64(in));
    while (len-- > 0) s->buf[s->nbuf++] = *in++;
}

uint64_t yl_sip_final(yl_sip_t *s)
{
    uint64_t b = s->len << 56;
    for (int i = 0; i < s->nbuf; i++) b |= (uint64_t)s->buf[i] << (8 * i);
    sip_block(s, b);
    s->v2 ^= 0xff;
    for (int i = 0; i < 4; i++) ROUND(s->v0, s->v1, s->v2, s->v3);
    return s->v0 ^ s->v1 ^ s->v2 ^ s->v3;
}

static void tag_of(const yl_msg_t *m, const uint8_t key[16], uint8_t out[8])
{
    uint64_t h = yl_siphash(key, m, offsetof(yl_msg_t, tag));
    for (int i = 0; i < 8; i++) out[i] = (uint8_t)(h >> (8 * i));
}

void yl_sign(yl_msg_t *m, const uint8_t key[16])
{
    m->version = YL_VERSION;
    tag_of(m, key, m->tag);
}

bool yl_verify(const yl_msg_t *m, const uint8_t key[16], const uint8_t src_mac[6])
{
    uint8_t t[8], diff = 0;
    if (m->version != YL_VERSION || memcmp(m->mac, src_mac, 6) != 0) return false;
    tag_of(m, key, t);
    for (int i = 0; i < 8; i++) diff |= t[i] ^ m->tag[i];   // constant time
    return diff == 0;
}
