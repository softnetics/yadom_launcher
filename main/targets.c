#include "targets.h"
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "nvs.h"

static const char *TAG = "targets";
#define NS  "yadom"
#define KEY "targets"

static target_t list[TARGETS_MAX];
static int count;
static SemaphoreHandle_t lock;

static int find(const uint8_t mac[6])
{
    for (int i = 0; i < count; i++)
        if (!memcmp(list[i].mac, mac, 6)) return i;
    return -1;
}

static void save(void)   // with the lock held
{
    nvs_handle_t h;
    if (nvs_open(NS, NVS_READWRITE, &h) != ESP_OK) return;
    if (count) nvs_set_blob(h, KEY, list, count * sizeof list[0]);
    else nvs_erase_key(h, KEY);
    nvs_commit(h);
    nvs_close(h);
}

void targets_init(void)
{
    lock = xSemaphoreCreateMutex();
    nvs_handle_t h;
    if (nvs_open(NS, NVS_READONLY, &h) == ESP_OK) {
        size_t len = sizeof list;
        if (nvs_get_blob(h, KEY, list, &len) == ESP_OK) count = len / sizeof list[0];
        nvs_close(h);
    }
    ESP_LOGI(TAG, "%d paired buttons", count);
}

bool targets_get(const uint8_t mac[6], target_t *out)
{
    xSemaphoreTake(lock, portMAX_DELAY);
    int i = find(mac);
    if (i >= 0) *out = list[i];
    xSemaphoreGive(lock);
    return i >= 0;
}

bool targets_pair(const uint8_t mac[6], uint32_t seq)
{
    xSemaphoreTake(lock, portMAX_DELAY);
    int i = find(mac);
    if (i < 0 && count < TARGETS_MAX) {
        i = count++;
        list[i] = (target_t){.x = NAN, .y = NAN, .z = NAN};
        memcpy(list[i].mac, mac, 6);
        snprintf(list[i].name, sizeof list[i].name, "button %d", i + 1);
    }
    if (i >= 0) {
        if (seq > list[i].last_seq) list[i].last_seq = seq;
        save();
    }
    xSemaphoreGive(lock);
    return i >= 0;
}

bool targets_set(const uint8_t mac[6], const char *name, float x, float y, float z)
{
    xSemaphoreTake(lock, portMAX_DELAY);
    int i = find(mac);
    if (i >= 0) {
        if (name && *name) snprintf(list[i].name, sizeof list[i].name, "%s", name);
        if (!isnan(x)) list[i].x = x;
        if (!isnan(y)) list[i].y = y;
        if (!isnan(z)) list[i].z = z;
        save();
    }
    xSemaphoreGive(lock);
    return i >= 0;
}

bool targets_delete(const uint8_t mac[6])
{
    xSemaphoreTake(lock, portMAX_DELAY);
    int i = find(mac);
    if (i >= 0) {
        list[i] = list[--count];
        save();
    }
    xSemaphoreGive(lock);
    return i >= 0;
}

void targets_note_press(const uint8_t mac[6], uint32_t seq, uint8_t result)
{
    xSemaphoreTake(lock, portMAX_DELAY);
    int i = find(mac);
    if (i >= 0) {
        list[i].last_seq = seq;
        list[i].last_result = result;
        save();   // the replay guard has to survive a reboot
    }
    xSemaphoreGive(lock);
}

int targets_list(uint8_t macs[][6], int max)
{
    xSemaphoreTake(lock, portMAX_DELAY);
    int n = count < max ? count : max;
    for (int i = 0; i < n; i++) memcpy(macs[i], list[i].mac, 6);
    xSemaphoreGive(lock);
    return n;
}

static void num(char *out, size_t len, float v)
{
    if (isnan(v)) snprintf(out, len, "null"); else snprintf(out, len, "%.3f", v);
}

int targets_json(char *buf, size_t len)
{
    xSemaphoreTake(lock, portMAX_DELAY);
    int n = snprintf(buf, len, "[");
    for (int i = 0; i < count && n < (int)len; i++) {
        const target_t *t = &list[i];
        char x[16], y[16], z[16];
        num(x, sizeof x, t->x); num(y, sizeof y, t->y); num(z, sizeof z, t->z);
        n += snprintf(buf + n, len - n,
                      "%s{\"mac\":\"%02x:%02x:%02x:%02x:%02x:%02x\",\"name\":\"%s\",\"x\":%s,\"y\":%s,\"z\":%s,"
                      "\"seq\":%lu}",
                      i ? "," : "", t->mac[0], t->mac[1], t->mac[2], t->mac[3], t->mac[4], t->mac[5],
                      t->name, x, y, z, (unsigned long)t->last_seq);
    }
    if (n < (int)len) n += snprintf(buf + n, len - n, "]");
    xSemaphoreGive(lock);
    return n;
}

bool targets_parse_mac(const char *s, uint8_t mac[6])
{
    unsigned v[6];
    if (!s || sscanf(s, "%x:%x:%x:%x:%x:%x", &v[0], &v[1], &v[2], &v[3], &v[4], &v[5]) != 6) return false;
    for (int i = 0; i < 6; i++) {
        if (v[i] > 255) return false;
        mac[i] = (uint8_t)v[i];
    }
    return true;
}
