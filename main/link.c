#include "link.h"
#include "ballistic.h"
#include "launcher.h"
#include "presslog.h"
#include "shotq.h"
#include "targets.h"
#include "yadom_link.h"
#include <math.h>
#include <string.h>
#include "esp_log.h"
#include "esp_now.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"

#if __has_include("link_secrets.h")
#include "link_secrets.h"   // YL_KEY, shared with the buttons (git-ignored)
#else
#error "common/link_secrets.h is missing: copy common/link_secrets.example.h and put your own key in it"
#endif

static const char *TAG = "link";
static const uint8_t key[16] = YL_KEY;
static uint8_t my_mac[6];
static QueueHandle_t rxq;
static volatile int64_t pair_until = 0;   // us

typedef struct { uint8_t src[6]; yl_msg_t m; } rx_t;

// runs in the WiFi task: copy out and return
static void on_recv(const esp_now_recv_info_t *info, const uint8_t *data, int len)
{
    if (len != sizeof(yl_msg_t)) return;
    rx_t r;
    memcpy(r.src, info->src_addr, 6);
    memcpy(&r.m, data, sizeof r.m);
    xQueueSend(rxq, &r, 0);
}

static void reply(const uint8_t to[6], uint8_t type, uint32_t seq, uint8_t result, uint8_t pos)
{
    if (!esp_now_is_peer_exist(to)) {
        esp_now_peer_info_t p = {.channel = 0, .ifidx = WIFI_IF_STA, .encrypt = false};
        memcpy(p.peer_addr, to, 6);
        if (esp_now_add_peer(&p) != ESP_OK) return;
    }
    yl_msg_t m = {.type = type, .seq = seq, .result = result, .queue_pos = pos};
    memcpy(m.mac, my_mac, 6);
    yl_sign(&m, key);
    esp_now_send(to, (const uint8_t *)&m, sizeof m);
}

static uint8_t press_result(const target_t *t, uint8_t *pos)
{
    if (isnan(t->x) || isnan(t->y) || isnan(t->z)) return YL_NO_TARGET;
    if (launcher_rounds_free() - shotq_len() <= 0) return YL_EMPTY;   // check ammo before anything moves
    aim_solution_t s;
    if (!ballistic_solve((aim_target_t){t->x, t->y, t->z}, &s)) return YL_NOT_FITTED;
    if (s.status != AIM_OK) return YL_OUT_OF_RANGE;
    int p = shotq_push(t->mac, &s);
    if (p < 0) return YL_QUEUE_FULL;
    *pos = (uint8_t)p;
    return YL_QUEUED;
}

static void handle(const rx_t *r)
{
    const yl_msg_t *m = &r->m;
    if (!yl_verify(m, key, r->src)) {
        ESP_LOGW(TAG, "bad signature from %02x:%02x:%02x:%02x:%02x:%02x", r->src[0], r->src[1], r->src[2],
                 r->src[3], r->src[4], r->src[5]);
        return;
    }
    target_t t;
    bool paired = targets_get(r->src, &t);

    if (m->type == YL_PAIR) {
        bool open = esp_timer_get_time() < pair_until;
        if (paired || open) {
            targets_pair(r->src, m->seq);
            reply(r->src, YL_PAIR_OK, m->seq, YL_QUEUED, 0);
            ESP_LOGI(TAG, "paired %02x:%02x:%02x", r->src[3], r->src[4], r->src[5]);
        } else {
            reply(r->src, YL_PAIR_OK, m->seq, YL_NOT_PAIRED, 0);
        }
        return;
    }
    if (m->type != YL_PRESS) return;
    if (!paired) { reply(r->src, YL_ACK, m->seq, YL_NOT_PAIRED, 0); return; }
    if (m->seq < t.last_seq) return;                                      // replayed
    if (m->seq == t.last_seq) { reply(r->src, YL_ACK, m->seq, t.last_result, 0); return; }   // retry

    uint8_t pos = 0, result = press_result(&t, &pos);
    targets_note_press(r->src, m->seq, result);
    presslog_add(r->src, m->seq, result, pos, (uint32_t)(esp_timer_get_time() / 1000));
    reply(r->src, YL_ACK, m->seq, result, pos);
    ESP_LOGI(TAG, "press %s: result %d, queue %d", t.name, result, pos);
}

static void task(void *arg)
{
    rx_t r;
    for (;;)
        if (xQueueReceive(rxq, &r, portMAX_DELAY)) handle(&r);
}

void link_start(void)
{
    rxq = xQueueCreate(8, sizeof(rx_t));
    ESP_ERROR_CHECK(esp_wifi_get_mac(WIFI_IF_STA, my_mac));
    ESP_ERROR_CHECK(esp_now_init());
    ESP_ERROR_CHECK(esp_now_register_recv_cb(on_recv));
    // the solver runs in here (a few hundred ms on the C3), below the web server's priority
    xTaskCreate(task, "link", 6144, NULL, 3, NULL);
    ESP_LOGI(TAG, "ESP-NOW up, shooter %02x:%02x:%02x:%02x:%02x:%02x", my_mac[0], my_mac[1], my_mac[2],
             my_mac[3], my_mac[4], my_mac[5]);
}

uint8_t link_fire(const uint8_t mac[6], uint8_t *queue_pos)
{
    target_t t;
    *queue_pos = 0;
    if (!targets_get(mac, &t)) return YL_NOT_PAIRED;
    uint8_t result = press_result(&t, queue_pos);
    presslog_add(mac, 0, result, *queue_pos, (uint32_t)(esp_timer_get_time() / 1000));   // seq 0: test fire
    ESP_LOGI(TAG, "test fire %s: result %d, queue %d", t.name, result, *queue_pos);
    return result;
}

void link_pair_window(int secs)
{
    pair_until = secs > 0 ? esp_timer_get_time() + (int64_t)secs * 1000000 : 0;
}

int link_pair_remaining(void)
{
    int64_t left = pair_until - esp_timer_get_time();
    return left > 0 ? (int)(left / 1000000) : 0;
}
