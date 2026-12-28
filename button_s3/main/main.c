// Yadom table button -- Seeed XIAO ESP32-S3 (no camera) + small LiPo
// S3 stand-in for button/ (XIAO ESP32-C3): same pads, same behaviour. Any change goes into both.
//
// Wiring (same XIAO pads as the C3 version, different GPIO numbers)
//   D2  GPIO3   push button to GND (deep-sleep wake pin, RTC GPIO; internal pull-up, an
//               external 100k to 3V3 is recommended)
//   D10 GPIO9   LED + 330R to GND (the XIAO's orange LED on GPIO21 shows the same)
//   no battery sense: a charge lasts over a year
//   the LED runs on LEDC PWM: full for the result blinks, dim while a press is on its way
//
// Lives in deep sleep (~14 uA board, Seeed wiki). A press wakes it from scratch:
//   short press   -> PRESS to the shooter, LED shows the answer, back to sleep
//   hold 3 s      -> PAIR (the LED flashes at 3 s; let go then): searches every WiFi channel for
//                    a shooter whose pairing window is open
//   hold 10 s     -> OTA mode: joins the office WiFi for 5 min to take new firmware
//                    (common/button_ota.c, tools/button_ota.py)
// Protocol and LED codes: common/yadom_link.h, button/README.md.

#include <string.h>
#include "driver/gpio.h"
#include "driver/ledc.h"
#include "driver/rtc_io.h"
#include "esp_event.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "esp_now.h"
#include "esp_sleep.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "nvs.h"
#include "nvs_flash.h"
#include "button_ota.h"
#include "yadom_link.h"

#if __has_include("link_secrets.h")
#include "link_secrets.h"   // YL_KEY, the same file the shooter is built with (git-ignored)
#else
#error "common/link_secrets.h is missing: copy it from the machine that built the shooter"
#endif

#define PIN_BUTTON      GPIO_NUM_3
#define PIN_LED         GPIO_NUM_9
#define PIN_USER_LED    GPIO_NUM_21      // the XIAO's own orange LED (lit when low): mirrors PIN_LED

#define PAIR_HOLD_MS    3000
#define OTA_HOLD_MS     10000
#define PAIR_SEARCH_MS  30000
#define ACK_WAIT_MS     700              // the shooter solves the shot before it answers
#define SCAN_WAIT_MS    150
#define MAX_CHANNEL     13

// local results, next to the shooter's YL_* codes
#define R_NO_LINK       100
#define R_UNPAIRED      101
#define R_PAIRED        102

static const char *TAG = "button";
static const uint8_t key[16] = YL_KEY;
static const uint8_t BROADCAST[6] = {0xff, 0xff, 0xff, 0xff, 0xff, 0xff};

typedef struct {
    bool paired;
    uint8_t shooter[6];
    uint8_t channel;
    uint32_t seq;
} state_t;

static state_t st;
static uint8_t my_mac[6];
static QueueHandle_t rxq;
typedef struct { uint8_t src[6]; yl_msg_t m; } rx_t;

// ---------------------------------------------------------------- storage
static void load(void)
{
    nvs_handle_t h;
    size_t len = sizeof st;
    if (nvs_open("button", NVS_READONLY, &h) != ESP_OK) return;
    if (nvs_get_blob(h, "state", &st, &len) != ESP_OK || len != sizeof st) memset(&st, 0, sizeof st);
    nvs_close(h);
}

static void save(void)
{
    nvs_handle_t h;
    if (nvs_open("button", NVS_READWRITE, &h) != ESP_OK) return;
    nvs_set_blob(h, "state", &st, sizeof st);
    nvs_commit(h);
    nvs_close(h);
}

// ---------------------------------------------------------------- LED + button
#define LED_FULL        1023             // 10-bit LEDC duty
#define LED_DIM         48               // "sending": clearly fainter than a result blink

static void led_duty(uint32_t d)
{
    for (ledc_channel_t ch = LEDC_CHANNEL_0; ch <= LEDC_CHANNEL_1; ch++) {
        ledc_set_duty(LEDC_LOW_SPEED_MODE, ch, d);
        ledc_update_duty(LEDC_LOW_SPEED_MODE, ch);
    }
}

static void led(int on) { led_duty(on ? LED_FULL : 0); }
static void led_dim(void) { led_duty(LED_DIM); }   // stays on until the result blinks

static void blink(int n, int on_ms, int off_ms)
{
    for (int i = 0; i < n; i++) {
        led(1); vTaskDelay(pdMS_TO_TICKS(on_ms));
        led(0); vTaskDelay(pdMS_TO_TICKS(off_ms));
    }
}

static bool pressed(void) { return gpio_get_level(PIN_BUTTON) == 0; }

static void show(int result)
{
    switch (result) {
    case YL_QUEUED:       blink(1, 600, 200); break;   // on its way
    case YL_EMPTY:        blink(3, 120, 120); break;   // magazine empty
    case YL_NO_TARGET:
    case YL_NOT_FITTED:   blink(2, 120, 120); break;   // shooter not set up for this table
    case YL_OUT_OF_RANGE: blink(2, 500, 250); break;
    case YL_QUEUE_FULL:   blink(4, 120, 120); break;
    case YL_NOT_PAIRED:
    case R_UNPAIRED:      blink(1, 120, 300); blink(1, 600, 200); break;   // short-long: pair me
    default:              blink(6, 50, 50); break;      // no answer from the shooter
    }
}

// ---------------------------------------------------------------- radio
static void on_recv(const esp_now_recv_info_t *info, const uint8_t *data, int len)
{
    if (len != sizeof(yl_msg_t)) return;
    rx_t r;
    memcpy(r.src, info->src_addr, 6);
    memcpy(&r.m, data, sizeof r.m);
    xQueueSend(rxq, &r, 0);
}

static void radio_start(void)
{
    rxq = xQueueCreate(4, sizeof(rx_t));
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));
    ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_start());
    ESP_ERROR_CHECK(esp_wifi_get_mac(WIFI_IF_STA, my_mac));
    ESP_ERROR_CHECK(esp_now_init());
    ESP_ERROR_CHECK(esp_now_register_recv_cb(on_recv));
}

static void add_peer(const uint8_t mac[6])
{
    if (esp_now_is_peer_exist(mac)) return;
    esp_now_peer_info_t p = {.channel = 0, .ifidx = WIFI_IF_STA, .encrypt = false};   // 0 = current channel
    memcpy(p.peer_addr, mac, 6);
    esp_now_add_peer(&p);
}

// send, then wait for a signed reply of `want` type with the same seq (from `from`, any if NULL)
static bool exchange(const uint8_t to[6], yl_msg_t *msg, uint8_t want, const uint8_t *from,
                     int wait_ms, rx_t *reply)
{
    xQueueReset(rxq);
    if (esp_now_send(to, (const uint8_t *)msg, sizeof *msg) != ESP_OK) return false;
    int64_t until = esp_timer_get_time() + wait_ms * 1000LL;
    for (;;) {
        int64_t left = until - esp_timer_get_time();
        if (left <= 0 || !xQueueReceive(rxq, reply, pdMS_TO_TICKS(left / 1000 + 1))) return false;
        if (reply->m.type == want && reply->m.seq == msg->seq && yl_verify(&reply->m, key, reply->src) &&
            (!from || !memcmp(reply->src, from, 6)))
            return true;
    }
}

static yl_msg_t make(uint8_t type)
{
    st.seq++;
    save();   // before sending: a counter that went backwards would look like a replay
    yl_msg_t m = {.type = type, .seq = st.seq};
    memcpy(m.mac, my_mac, 6);
    yl_sign(&m, key);
    return m;
}

static int do_press(void)
{
    if (!st.paired) return R_UNPAIRED;
    yl_msg_t m = make(YL_PRESS);
    rx_t r;
    add_peer(st.shooter);
    // the remembered channel first; retries carry the same seq, so the shooter fires once at most
    esp_wifi_set_channel(st.channel ? st.channel : 1, WIFI_SECOND_CHAN_NONE);
    for (int i = 0; i < 3; i++)
        if (exchange(st.shooter, &m, YL_ACK, st.shooter, ACK_WAIT_MS, &r)) return r.m.result;
    // the router may have moved the shooter to another channel: look for it
    for (int pass = 0; pass < 2; pass++)
        for (uint8_t ch = 1; ch <= MAX_CHANNEL; ch++) {
            esp_wifi_set_channel(ch, WIFI_SECOND_CHAN_NONE);
            if (exchange(st.shooter, &m, YL_ACK, st.shooter, pass ? ACK_WAIT_MS : SCAN_WAIT_MS, &r)) {
                st.channel = ch;
                save();
                return r.m.result;
            }
        }
    return R_NO_LINK;
}

static int do_pair(void)
{
    yl_msg_t m = make(YL_PAIR);
    rx_t r;
    add_peer(BROADCAST);
    int64_t until = esp_timer_get_time() + PAIR_SEARCH_MS * 1000LL;
    while (esp_timer_get_time() < until) {
        for (uint8_t ch = 1; ch <= MAX_CHANNEL; ch++) {
            led(ch & 1);   // flicker while searching
            esp_wifi_set_channel(ch, WIFI_SECOND_CHAN_NONE);
            if (!exchange(BROADCAST, &m, YL_PAIR_OK, NULL, SCAN_WAIT_MS, &r)) continue;
            led(0);
            if (r.m.result != YL_QUEUED) return r.m.result;   // shooter found, pairing window closed
            memcpy(st.shooter, r.src, 6);
            st.channel = ch;
            st.paired = true;
            save();
            ESP_LOGW(TAG, "paired with %02x:%02x:%02x:%02x:%02x:%02x on channel %d",
                     r.src[0], r.src[1], r.src[2], r.src[3], r.src[4], r.src[5], ch);
            return R_PAIRED;
        }
    }
    led(0);
    return R_NO_LINK;
}

// ---------------------------------------------------------------- main
static void sleep_now(void)
{
    led(0);
    for (int i = 0; i < 300 && pressed(); i++) vTaskDelay(pdMS_TO_TICKS(10));   // let go first
    vTaskDelay(pdMS_TO_TICKS(30));                                            // debounce
    // ext0 keeps the RTC domain on, so the RTC pull-up holds the pin high while asleep
    rtc_gpio_pullup_en(PIN_BUTTON);
    rtc_gpio_pulldown_dis(PIN_BUTTON);
    esp_sleep_enable_ext0_wakeup(PIN_BUTTON, 0);
    esp_deep_sleep_start();
}

void app_main(void)
{
    rtc_gpio_deinit(PIN_BUTTON);   // ext0 left it as an RTC pin: hand it back to the digital GPIO
    ledc_timer_config_t lt = {.speed_mode = LEDC_LOW_SPEED_MODE, .duty_resolution = LEDC_TIMER_10_BIT,
                              .timer_num = LEDC_TIMER_0, .freq_hz = 5000, .clk_cfg = LEDC_AUTO_CLK};
    ledc_timer_config(&lt);
    ledc_channel_config_t lc = {.gpio_num = PIN_LED, .speed_mode = LEDC_LOW_SPEED_MODE, .channel = LEDC_CHANNEL_0,
                                .timer_sel = LEDC_TIMER_0, .duty = 0};
    ledc_channel_config(&lc);
    lc.gpio_num = PIN_USER_LED;   // same pattern on the board's LED, inverted (it lights when low)
    lc.channel = LEDC_CHANNEL_1;
    lc.flags.output_invert = 1;
    ledc_channel_config(&lc);
    bool woke_by_button = esp_sleep_get_wakeup_causes() & BIT(ESP_SLEEP_WAKEUP_EXT0);
    if (woke_by_button) led_dim();   // press seen: dim light at once, until the shooter answers
    gpio_config_t in = {.pin_bit_mask = BIT64(PIN_BUTTON), .mode = GPIO_MODE_INPUT, .pull_up_en = GPIO_PULLUP_ENABLE};
    gpio_config(&in);

    esp_err_t err = nvs_flash_init();
    if (err == ESP_ERR_NVS_NO_FREE_PAGES || err == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        nvs_flash_erase();
        nvs_flash_init();
    }
    load();
    button_ota_confirm();   // got this far: keep a freshly OTA'd image

    // how long is it held? under 3 s: press; let go between 3 and 10 s: pair; still held at 10 s: OTA
    // (holding it through a power-on counts the same)
    int64_t t0 = esp_timer_get_time();
    bool pair_shown = false;
    while (pressed() && esp_timer_get_time() - t0 < OTA_HOLD_MS * 1000LL) {
        if (!pair_shown && esp_timer_get_time() - t0 >= PAIR_HOLD_MS * 1000LL) {
            led(1); vTaskDelay(pdMS_TO_TICKS(300)); led(0);   // "let go now to pair"
            pair_shown = true;
        }
        vTaskDelay(pdMS_TO_TICKS(10));
    }
    bool ota = pressed();
    bool pair = !ota && pair_shown;
    if (!woke_by_button && !pair && !ota) {   // plain power-on / reset: say hello, then sleep
        blink(2, 80, 80);
        sleep_now();
    }
    if (ota) {
        led(1); vTaskDelay(pdMS_TO_TICKS(1000)); led(0);   // long light: OTA mode
        button_ota_run(key, led);                         // reboots if new firmware came in
        sleep_now();
    }

    radio_start();
    int result = pair ? do_pair() : do_press();
    if (result == R_PAIRED) blink(1, 1500, 200);
    else show(result);
    ESP_LOGW(TAG, "%s -> %d, seq %lu", pair ? "pair" : "press", result, (unsigned long)st.seq);
    sleep_now();
}
