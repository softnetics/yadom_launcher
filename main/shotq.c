#include "shotq.h"
#include "launcher.h"
#include <stdbool.h>
#include <string.h>
#include "esp_log.h"
#include "freertos/FreeRTOS.h"

static const char *TAG = "shotq";

typedef struct { uint8_t mac[6]; aim_solution_t s; } entry_t;
static entry_t q[SHOTQ_MAX];
static int len;
static portMUX_TYPE mux = portMUX_INITIALIZER_UNLOCKED;

int shotq_push(const uint8_t mac[6], const aim_solution_t *s)
{
    int pos = -1;
    portENTER_CRITICAL(&mux);
    for (int i = 0; i < len; i++)
        if (!memcmp(q[i].mac, mac, 6)) pos = i;
    if (pos < 0 && len < SHOTQ_MAX) {
        memcpy(q[len].mac, mac, 6);
        q[len].s = *s;
        pos = len++;
    }
    portEXIT_CRITICAL(&mux);
    return pos;
}

int shotq_len(void)
{
    portENTER_CRITICAL(&mux);
    int n = len;
    portEXIT_CRITICAL(&mux);
    return n;
}

void shotq_clear(void)
{
    portENTER_CRITICAL(&mux);
    len = 0;
    portEXIT_CRITICAL(&mux);
}

void shotq_tick(void)
{
    if (launcher_busy()) return;
    entry_t e;
    bool have = false;
    portENTER_CRITICAL(&mux);
    if (len) { e = q[0]; have = true; }
    portEXIT_CRITICAL(&mux);
    // only this function removes entries, so the head is still e; drop it once the shot started
    if (!have || !launcher_shoot(e.s.pan, e.s.tilt, e.s.duty)) return;
    portENTER_CRITICAL(&mux);
    memmove(q, q + 1, --len * sizeof q[0]);
    portEXIT_CRITICAL(&mux);
    ESP_LOGI(TAG, "shooting %02x:%02x:%02x: pan %.1f tilt %.1f duty %.1f",
             e.mac[3], e.mac[4], e.mac[5], e.s.pan, e.s.tilt, e.s.duty);
}
