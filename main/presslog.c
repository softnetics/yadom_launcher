#include "presslog.h"
#include <stdarg.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>

#ifdef ESP_PLATFORM
#include "freertos/FreeRTOS.h"
static portMUX_TYPE mux = portMUX_INITIALIZER_UNLOCKED;
#define LOCK()   portENTER_CRITICAL(&mux)
#define UNLOCK() portEXIT_CRITICAL(&mux)
#else
#define LOCK()
#define UNLOCK()
#endif

typedef struct {
    uint32_t id, seq, ms;
    uint8_t mac[6], result, pos;
} press_t;

static press_t ring[PRESSLOG_MAX];
static uint32_t boot, next_id = 1;

void presslog_init(uint32_t boot_id)
{
    LOCK();
    boot = boot_id;
    next_id = 1;
    memset(ring, 0, sizeof ring);
    UNLOCK();
}

uint32_t presslog_add(const uint8_t mac[6], uint32_t seq, uint8_t result, uint8_t queue_pos, uint32_t ms)
{
    LOCK();
    uint32_t id = next_id++;
    press_t *p = &ring[id % PRESSLOG_MAX];
    p->id = id;
    p->seq = seq;
    p->ms = ms;
    memcpy(p->mac, mac, 6);
    p->result = result;
    p->pos = queue_pos;
    UNLOCK();
    return id;
}

// append, never past the end; *n stays < len
static void put(char *buf, size_t len, int *n, const char *fmt, ...)
{
    if ((size_t)*n >= len - 1) return;
    va_list ap;
    va_start(ap, fmt);
    int w = vsnprintf(buf + *n, len - *n, fmt, ap);
    va_end(ap);
    if (w < 0) return;
    *n = (size_t)(*n + w) >= len ? (int)len - 1 : *n + w;
}

int presslog_json(uint32_t since, char *buf, size_t len)
{
    if (!len) return 0;
    buf[0] = 0;
    int n = 0;
    LOCK();
    press_t copy[PRESSLOG_MAX];
    memcpy(copy, ring, sizeof copy);
    uint32_t b = boot, next = next_id;
    UNLOCK();

    put(buf, len, &n, "{\"boot\":%lu,\"next\":%lu,\"presses\":[", (unsigned long)b, (unsigned long)next);
    uint32_t first = next > PRESSLOG_MAX ? next - PRESSLOG_MAX : 1;
    if (first <= since) first = since + 1;
    bool comma = false;
    for (uint32_t id = first; id < next; id++) {
        const press_t *p = &copy[id % PRESSLOG_MAX];
        put(buf, len, &n, "%s{\"id\":%lu,\"mac\":\"%02x:%02x:%02x:%02x:%02x:%02x\",\"seq\":%lu,\"result\":%u,\"pos\":%u,\"ms\":%lu}",
            comma ? "," : "", (unsigned long)p->id, p->mac[0], p->mac[1], p->mac[2], p->mac[3], p->mac[4], p->mac[5],
            (unsigned long)p->seq, p->result, p->pos, (unsigned long)p->ms);
        comma = true;
    }
    put(buf, len, &n, "]}");
    return n;
}
