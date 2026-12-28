#include "settings.h"
#include "config.h"
#include "esp_log.h"
#include "nvs.h"
#include "nvs_flash.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"

static const char *TAG = "settings";
#define NS        "yadom"
#define KEY       "settings"
#define KEY_SHOTS "shots"

// bump when settings_t changes shape; an old blob is then ignored instead of misread
#define VERSION 4
typedef struct { uint32_t version; settings_t s; } blob_t;

static settings_t current;
static SemaphoreHandle_t lock;   // settings are read and saved from several tasks

static void load(settings_t *s);

void settings_init(void)
{
    esp_err_t err = nvs_flash_init();
    if (err == ESP_ERR_NVS_NO_FREE_PAGES || err == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        err = nvs_flash_init();
    }
    ESP_ERROR_CHECK(err);
    lock = xSemaphoreCreateMutex();
    load(&current);
}

settings_t settings_get(void)
{
    xSemaphoreTake(lock, portMAX_DELAY);
    settings_t s = current;
    xSemaphoreGive(lock);
    return s;
}

static void load(settings_t *s)
{
    *s = (settings_t){.push_rest_deg = PUSH_REST_DEG, .push_fire_deg = PUSH_FIRE_DEG, .base_h = AIM_BASE_H,
                      .ammo = MAG_SIZE};
    nvs_handle_t h;
    if (nvs_open(NS, NVS_READONLY, &h) != ESP_OK) return;
    blob_t b;
    size_t len = sizeof b;
    if (nvs_get_blob(h, KEY, &b, &len) == ESP_OK && len == sizeof b && b.version == VERSION) {
        *s = b.s;
        ESP_LOGI(TAG, "pusher %.0f..%.0f, base %.3f m above the floor, model %s", s->push_rest_deg,
                 s->push_fire_deg, s->base_h, s->model_valid ? "fitted" : "not fitted");
    }
    nvs_close(h);
}

static bool put(const char *key, const void *data, size_t len)
{
    nvs_handle_t h;
    if (nvs_open(NS, NVS_READWRITE, &h) != ESP_OK) return false;
    bool ok = (len ? nvs_set_blob(h, key, data, len) : nvs_erase_key(h, key)) == ESP_OK || !len;
    ok = ok && nvs_commit(h) == ESP_OK;
    nvs_close(h);
    return ok;
}

settings_t *settings_edit(void)
{
    xSemaphoreTake(lock, portMAX_DELAY);
    return &current;
}

bool settings_commit(void)
{
    blob_t b = {.version = VERSION, .s = current};
    bool ok = put(KEY, &b, sizeof b);
    xSemaphoreGive(lock);
    return ok;
}

int settings_load_shots(aim_shot_t *shots, int max)
{
    nvs_handle_t h;
    if (nvs_open(NS, NVS_READONLY, &h) != ESP_OK) return 0;
    size_t len = max * sizeof *shots;
    int n = nvs_get_blob(h, KEY_SHOTS, shots, &len) == ESP_OK ? (int)(len / sizeof *shots) : 0;
    nvs_close(h);
    return n;
}

bool settings_save_shots(const aim_shot_t *shots, int n)
{
    return put(KEY_SHOTS, shots, n * sizeof *shots);
}
