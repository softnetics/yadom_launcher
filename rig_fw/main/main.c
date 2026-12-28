// Test rig firmware (spikes 3.1 and 3.3, print set v46): two flywheels and the solenoid, over USB serial.
// XIAO ESP32-S3, pins as in hardware/PINS.md. Type "help" in the monitor. An empty line (Enter) stops.
//
// One task runs everything each ms: read both wheels, step the speed loop, send both ESCs their throttle.
// If it hangs, the ESCs stop by themselves (no frames) and the solenoid's own timer lets go.
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "driver/gpio.h"
#include "driver/usb_serial_jtag.h"
#include "driver/usb_serial_jtag_vfs.h"
#include "esp_task_wdt.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "dshot_rmt.h"
#include "flywheel_core.h"
#include "safety.h"

#define PIN_WHEEL_A     GPIO_NUM_1      // D0
#define PIN_WHEEL_B     GPIO_NUM_2      // D1
#define PIN_SOLENOID    GPIO_NUM_4      // D3, MOSFET module, 10 k pull-down

#define POLE_PAIRS      7               // 2207: 12N14P
#define SUPPLY_V        24.0f           // motors and the 24 V solenoid run straight from it
#define FULL_RPM        (1800.0f * SUPPLY_V)
#define WHEEL_D         0.045f          // m, over the tyre
#define IDLE_MS         10000           // wheels stop this long after they were last needed
#define PULSE_MIN_MS    10
#define PULSE_MAX_MS    150             // JF-0826B is not made to stay on
#define PULSE_REST_MS   1000
#define LINK_MS         1000            // both ESCs must have answered this long before a start
#define DIR_FRAMES      12              // direction command repeats (the ESC wants at least 6)
#define TRACE_PRE       50              // ms kept before the push
#define TRACE_LEN       450

typedef enum { DO_STOP, DO_SPIN, DO_FIRE, DO_KICK, DO_STATUS } what_t;
typedef struct { what_t what; float rpm; bool a, b; int pulse_ms; uint8_t dir[2]; } order_t;
typedef struct { char text[200]; } line_t;

static QueueHandle_t orders, lines;
static esp_timer_handle_t release;
static struct { uint16_t rpm[2]; } trace[TRACE_LEN];
static volatile int trace_n;            // samples of the last shot, once it is complete

// ---------------------------------------------------------------- control task
#define SAY(...) do { line_t l_; snprintf(l_.text, sizeof l_.text, __VA_ARGS__); xQueueSend(lines, &l_, 0); } while (0)

static void solenoid_off(void *arg) { gpio_set_level(PIN_SOLENOID, 0); }

static bool solenoid_kick(int ms)
{
    static int64_t last = -PULSE_REST_MS * 1000LL;
    int64_t now = esp_timer_get_time();
    if (now - last < PULSE_REST_MS * 1000LL) return false;
    if (ms < PULSE_MIN_MS) ms = PULSE_MIN_MS;
    if (ms > PULSE_MAX_MS) ms = PULSE_MAX_MS;
    esp_timer_stop(release);
    if (esp_timer_start_once(release, ms * 1000) != ESP_OK) return false;       // no timer, no pulse
    gpio_set_level(PIN_SOLENOID, 1);
    last = now;
    return true;
}

static const char *link_text(dshot_reply_t r)
{
    switch (r) {
    case DSHOT_REPLY_OK:      return "ok";
    case DSHOT_REPLY_NO_ECHO: return "PIN FAULT (own signal not seen: short on the wire?)";
    case DSHOT_REPLY_NONE:    return "NO ANSWER (24 V on? signal + GND? Bluejay / BLHeli_32 on the ESC?)";
    case DSHOT_REPLY_BAD:     return "GARBLED (noise, or wire too long)";
    }
    return "?";
}

static void control(void *arg)
{
    static fw_t f;
    dshot_esc_t esc[2];
    ESP_ERROR_CHECK(dshot_new(PIN_WHEEL_A, &esc[0]));
    ESP_ERROR_CHECK(dshot_new(PIN_WHEEL_B, &esc[1]));
    fw_init(&f, FULL_RPM);
    ESP_ERROR_CHECK(esp_task_wdt_add(NULL));

    dshot_reply_t link[2] = { DSHOT_REPLY_NONE, DSHOT_REPLY_NONE };
    int link_ms[2] = { 0, 0 };              // time since the ESC's answers were last interrupted
    float good[2] = { 0, 0 };               // share of good replies, about 1 s average
    int dir_left = 0, idle_ms = 0, shots = 0;
    int tr = -1;                            // trace: index being written, -1 = ring before the push
    static uint16_t pre[TRACE_PRE][2];
    int pre_i = 0;
    bool fire = false;
    order_t o = { 0 };
    fw_state_t was = FW_OFF;

    for (TickType_t t = xTaskGetTickCount();;) {
        xTaskDelayUntil(&t, 1);
        esp_task_wdt_reset();

        fw_meas_t m[2];
        for (int k = 0; k < 2; k++) {
            float e = 0;
            link[k] = dshot_reply(esc[k], &e);
            m[k] = (fw_meas_t){ link[k] == DSHOT_REPLY_OK, e / POLE_PAIRS };
            good[k] += (m[k].valid - good[k]) * 0.001f;
            static int lost[2];
            lost[k] = m[k].valid ? 0 : lost[k] + 1;
            link_ms[k] = lost[k] >= 50 ? 0 : link_ms[k] + 1;
        }

        order_t n;
        if (xQueueReceive(orders, &n, 0)) {
            bool turning = f.state == FW_SPINUP || f.state == FW_READY;
            if (n.what == DO_STOP) {
                fw_set_target(&f, 0, false, false);
                esp_timer_stop(release);
                solenoid_off(NULL);
                if (fire || tr >= 0) SAY("shot cancelled");
                fire = false; tr = -1; dir_left = 0;
                SAY("stopped");
            } else if (n.what == DO_STATUS) {
                for (int k = 0; k < 2; k++)
                    SAY("wheel %c: %5.0f rpm, throttle %4.1f %%, ESC %s, good replies %.0f %%",
                        'A' + k, f.w[k].rpm, 100 * f.w[k].u, link_text(link[k]), 100 * good[k]);
                static const char *names[] = { "off", "spinning up", "READY", "FAULT" };
                SAY("state: %s%s%s, shots seen: %d", names[f.state], f.state == FW_FAULT ? ": " : "",
                    f.state == FW_FAULT ? fw_fault_name(f.fault) : "", shots);
            } else if (n.what == DO_KICK) {
                if (turning || f.w[0].rpm > 0 || f.w[1].rpm > 0) SAY("refused: kick is for stopped wheels, use fire");
                else SAY(solenoid_kick(n.pulse_ms) ? "kick %d ms" : "refused: wait 1 s between pulses", n.pulse_ms);
            } else if (fire || tr >= 0) {
                SAY("busy: shot in progress");
            } else if ((n.a && link_ms[0] < LINK_MS) || (n.b && link_ms[1] < LINK_MS)) {
                SAY("refused, ESC not ready. A: %s", n.a ? link_text(link[0]) : "not used");
                SAY("                       B: %s", n.b ? link_text(link[1]) : "not used");
            } else {
                o = n;
                idle_ms = 0;
                fire = n.what == DO_FIRE;
                trace_n = fire ? 0 : trace_n;
                // the ESC takes a direction only while its motor stands still; it keeps it until power-off
                if (!turning && f.w[0].rpm == 0 && f.w[1].rpm == 0) dir_left = DIR_FRAMES;
                else fw_set_target(&f, o.rpm, o.a, o.b);
            }
        }

        if (dir_left > 0) {
            for (int k = 0; k < 2; k++)
                dshot_send(esc[k], o.dir[k] ? DSHOT_CMD_DIR_REVERSED : DSHOT_CMD_DIR_NORMAL, true);
            if (--dir_left == 0) fw_set_target(&f, o.rpm, o.a, o.b);
            fw_step(&f, m);
            was = f.state;
            continue;
        }

        fw_step(&f, m);
        for (int k = 0; k < 2; k++) dshot_send(esc[k], dshot_throttle(f.w[k].u), false);

        if (f.state == FW_FAULT && was != FW_FAULT) {
            solenoid_off(NULL);
            SAY("FAULT wheel %c: %s. Wheels off%s", 'A' + f.fault_wheel, fw_fault_name(f.fault),
                fire ? ", shot cancelled" : "");
            fire = false; tr = -1;
        }
        if (f.state == FW_READY && was == FW_SPINUP && tr < 0 && !fire)
            SAY("ready: A %.0f, B %.0f rpm", f.w[0].rpm, f.w[1].rpm);
        was = f.state;

        // one shot: wait for speed, push, watch the dip
        if (tr < 0) {
            for (int k = 0; k < 2; k++) pre[pre_i][k] = (uint16_t)f.w[k].rpm;
            pre_i = (pre_i + 1) % TRACE_PRE;
        }
        if (fire && f.state == FW_READY) {
            if (solenoid_kick(o.pulse_ms)) {
                fw_shot_begin(&f);
                for (int i = 0; i < TRACE_PRE; i++) memcpy(trace[i].rpm, pre[(pre_i + i) % TRACE_PRE], sizeof trace[i].rpm);
                fire = false;
                tr = TRACE_PRE;
            }                                               // else: solenoid still resting, try again next ms
        } else if (tr >= 0) {
            for (int k = 0; k < 2; k++) trace[tr].rpm[k] = (uint16_t)f.w[k].rpm;
            if (++tr >= TRACE_LEN) {
                bool seen = f.shot == FW_SHOT_SEEN;
                shots += seen;
                SAY("%s: set %.0f rpm, before A %.0f B %.0f, dip A %.1f %% at %.0f ms, B %.1f %% at %.0f ms, pulse %d ms",
                    seen ? "SHOT" : "NO SHOT", f.target, f.w[0].before, f.w[1].before, 100 * f.w[0].dip,
                    1000 * f.w[0].dip_s, 100 * f.w[1].dip, 1000 * f.w[1].dip_s, o.pulse_ms);
                trace_n = TRACE_LEN;
                tr = -1;
                idle_ms = 0;
            }
        }
        if (f.state == FW_READY && !fire && tr < 0 && ++idle_ms >= IDLE_MS) {
            fw_set_target(&f, 0, false, false);
            was = FW_OFF;
            SAY("idle for %d s: wheels off", IDLE_MS / 1000);
        }
    }
}

// ---------------------------------------------------------------- console
static void printer(void *arg)
{
    for (line_t l;;) if (xQueueReceive(lines, &l, portMAX_DELAY)) { printf("%s\n", l.text); fflush(stdout); }
}

static float surface(float rpm) { return rpm / 60.0f * (float)M_PI * WHEEL_D; }

static void help(void)
{
    printf("\nYadom rig: wheels A (D0) and B (D1), solenoid (D3)\n"
           "  Enter          STOP: wheels and solenoid off\n"
           "  status         both wheels, ESC link, last fault\n"
           "  spin [a|b]     run both wheels, or one, at the set speed (off after 10 s)\n"
           "  fire           spin up, wait for speed, push once, report the speed dip\n"
           "  rpm N          set speed (%.0f to the energy cap)      ms V  the same as tyre surface m/s\n"
           "  dir a|b 0|1    turning direction of a wheel, from its next start (not kept after a reset)\n"
           "  pulse N        solenoid pulse, %d-%d ms\n"
           "  kick           solenoid only, wheels stopped\n"
           "  trace          last shot as CSV: ms after the push, rpm A, rpm B\n\n", FW_MIN_RPM, PULSE_MIN_MS, PULSE_MAX_MS);
}

void app_main(void)
{
    gpio_set_level(PIN_SOLENOID, 0);
    gpio_config_t out = { .pin_bit_mask = BIT64(PIN_SOLENOID), .mode = GPIO_MODE_OUTPUT, .pull_down_en = 1 };
    ESP_ERROR_CHECK(gpio_config(&out));
    esp_timer_create_args_t ta = { .callback = solenoid_off, .name = "solenoid" };
    ESP_ERROR_CHECK(esp_timer_create(&ta, &release));
    usb_serial_jtag_driver_config_t uc = USB_SERIAL_JTAG_DRIVER_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(usb_serial_jtag_driver_install(&uc));
    usb_serial_jtag_vfs_use_driver();
    orders = xQueueCreate(4, sizeof(order_t));
    lines = xQueueCreate(16, sizeof(line_t));
    xTaskCreatePinnedToCore(control, "control", 6144, NULL, configMAX_PRIORITIES - 2, NULL, 1);
    xTaskCreatePinnedToCore(printer, "printer", 4096, NULL, 2, NULL, 0);

    // A round never leaves faster than the tyre surface, so capping the surface caps the energy (12 g).
    const float cap = safety_max_speed(0) / ((float)M_PI * WHEEL_D) * 60.0f;
    order_t o = { .rpm = 5000, .pulse_ms = 60, .dir = { 0, 1 } };
    help();
    for (char s[64];;) {
        int n = 0;
        static int64_t ended;               // when the previous line ended
        for (;;) {
            int c = getchar();
            if (c == EOF) { vTaskDelay(pdMS_TO_TICKS(10)); continue; }
            if (c == '\n' || c == '\r') {
                bool pair = n == 0 && esp_timer_get_time() - ended < 20000;     // other half of CR LF, not a STOP
                ended = esp_timer_get_time();
                if (pair) continue;
                break;
            }
            if ((c == 8 || c == 127) && n) { n--; printf("\b \b"); }
            else if (c >= ' ' && n < (int)sizeof s - 1) { s[n++] = (char)c; putchar(c); }
            fflush(stdout);
        }
        s[n] = 0;
        if (n) printf("\n");
        char cmd[12] = "", x[12] = "", y[12] = "";
        sscanf(s, "%11s %11s %11s", cmd, x, y);
        float v = strtof(x, NULL);
        bool send = true;
        o.a = o.b = true;
        if (!cmd[0] || !strcmp(cmd, "stop")) o.what = DO_STOP;
        else if (!strcmp(cmd, "status")) o.what = DO_STATUS;
        else if (!strcmp(cmd, "fire")) o.what = DO_FIRE;
        else if (!strcmp(cmd, "kick")) o.what = DO_KICK;
        else if (!strcmp(cmd, "spin") && (!x[0] || !strcmp(x, "a") || !strcmp(x, "b"))) {
            o.what = DO_SPIN;
            o.a = x[0] != 'b';
            o.b = x[0] != 'a';
        } else {
            send = false;
            if (!strcmp(cmd, "rpm") || !strcmp(cmd, "ms")) {
                float rpm = cmd[0] == 'r' ? v : v / ((float)M_PI * WHEEL_D) * 60.0f;
                if (rpm >= FW_MIN_RPM && rpm <= cap) o.rpm = rpm;
                else printf("refused: %.0f to %.0f rpm (%.1f to %.1f m/s, %.1f J cap)\n", FW_MIN_RPM, cap,
                            surface(FW_MIN_RPM), surface(cap), SAFETY_MAX_ENERGY_J);
            } else if (!strcmp(cmd, "dir") && (x[0] == 'a' || x[0] == 'b') && (y[0] == '0' || y[0] == '1')) {
                o.dir[x[0] - 'a'] = y[0] - '0';
            } else if (!strcmp(cmd, "pulse") && v >= PULSE_MIN_MS && v <= PULSE_MAX_MS) {
                o.pulse_ms = (int)v;
            } else if (!strcmp(cmd, "trace")) {
                if (!trace_n) printf("no finished shot yet\n");
                for (int i = 0; i < trace_n; i++) printf("%d,%u,%u\n", i - TRACE_PRE, trace[i].rpm[0], trace[i].rpm[1]);
                continue;
            } else {
                help();
            }
            printf("set: %.0f rpm (surface %.1f m/s), pulse %d ms, dir A %d B %d\n", o.rpm, surface(o.rpm), o.pulse_ms,
                   o.dir[0], o.dir[1]);
        }
        if (send) xQueueSend(orders, &o, portMAX_DELAY);
    }
}
