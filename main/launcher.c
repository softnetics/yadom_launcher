#include "launcher.h"
#include "config.h"
#include "outputs.h"
#include "settings.h"
#include "shotq.h"
#include <math.h>
#include <stdbool.h>
#include <stdio.h>
#include "esp_system.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"

typedef struct { float cur, target, rate; } axis_t;
// SPINUP: /fire (fixed wait). AIMING: aimed shot, waits until aim and wheels have settled.
typedef enum { IDLE, SPINUP, AIMING, PUSHING, RETRACTING } fire_step_t;

static axis_t pan = {0, 0, PAN_RATE}, tilt = {0, 0, TILT_RATE};
static float push = 0;                       // 0 rest .. 1 fired
static float push_cur = 0;                   // where the pusher is now, slews to push
static float motor_target = 0, motor_cur = 0;  // %
static uint32_t last_contact = 0;
static uint8_t motor_mask = 3;               // bit 0 = A, bit 1 = B; /test spins one side only
static uint32_t test_until = 0;

// pusher calibration: angles from flash, and a raw angle that overrides push while calibrating
static float push_rest, push_fire;
static float push_raw = NAN;

static fire_step_t fire_step = IDLE;
static uint32_t fire_at = 0;
static float motor_before_fire = 0;
static bool aimed = false;                   // aimed shot: wheels off afterwards
static uint32_t ready_at = 0;                // aimed shot: when the settle wait ends (0 = not settled)
static int ammo;                             // rounds left in the magazine (kept in flash)
static bool ammo_dirty = false;              // save it after the lock is released

static SemaphoreHandle_t lock;

static uint32_t millis(void) { return (uint32_t)(esp_timer_get_time() / 1000); }
static float clampf(float v, float lo, float hi) { return v < lo ? lo : v > hi ? hi : v; }

static void step(axis_t *a, float dt)
{
    float m = a->rate * dt;
    a->cur += clampf(a->target - a->cur, -m, m);
}

static float push_deg(void)
{
    return isnan(push_raw) ? push_rest + (push_fire - push_rest) * push_cur : push_raw;
}

static void write_motors(void)
{
    outputs_motors(motor_mask & 1 ? motor_cur : 0, motor_mask & 2 ? motor_cur : 0);
}

// ---------------------------------------------------------------- fire sequence
static void start_push(uint32_t now)
{
    push = 1; fire_step = PUSHING; fire_at = now + PUSH_MS;
    if (ammo > 0) ammo--;                    // counted even when empty: a warning, not a block
    ammo_dirty = true;
}

static void run_fire(uint32_t now)
{
    if (fire_step == AIMING) {
        bool settled = fabsf(pan.cur - pan.target) < 0.05f && fabsf(tilt.cur - tilt.target) < 0.05f &&
                       fabsf(motor_cur - motor_target) < 0.01f;
        if (!settled) { ready_at = 0; return; }
        if (!ready_at) { ready_at = now + SETTLE_MS; return; }   // let the wheels reach full speed
        if ((int32_t)(now - ready_at) < 0) return;
        start_push(now);
        return;
    }
    if (fire_step == IDLE || (int32_t)(now - fire_at) < 0) return;
    switch (fire_step) {
    case SPINUP:     start_push(now); break;
    case PUSHING:    push = 0; fire_step = RETRACTING; fire_at = now + RETRACT_MS; break;
    case RETRACTING: motor_target = aimed ? 0 : motor_before_fire; fire_step = IDLE; aimed = false; break;
    default: break;
    }
}

void launcher_fire(void)
{
    xSemaphoreTake(lock, portMAX_DELAY);
    if (fire_step == IDLE && isnan(push_raw)) {
        aimed = false;
        motor_before_fire = motor_target;
        if (motor_target < 30) motor_target = FIRE_SPEED;
        fire_step = SPINUP;
        // wheels already at speed: no wait
        fire_at = millis() + (motor_cur >= motor_target - 1 ? 0 :
                  (uint32_t)((motor_target - motor_cur) * 1000.0f / MOTOR_RAMP) + SPINUP_MS);
    }
    xSemaphoreGive(lock);
}

bool launcher_shoot(float p, float t, float duty)
{
    bool ok = false;
    xSemaphoreTake(lock, portMAX_DELAY);
    if (fire_step == IDLE && isnan(push_raw) && !test_until) {
        pan.target = clampf(p, PAN_MIN, PAN_MAX);
        tilt.target = clampf(t, TILT_MIN, TILT_MAX);
        motor_target = clampf(duty, 0, 100);
        motor_mask = 3;
        aimed = true;
        ready_at = 0;
        fire_step = AIMING;
        ok = true;
    }
    xSemaphoreGive(lock);
    return ok;
}

bool launcher_busy(void)
{
    xSemaphoreTake(lock, portMAX_DELAY);
    bool busy = fire_step != IDLE || !isnan(push_raw) || test_until;
    xSemaphoreGive(lock);
    return busy;
}

int launcher_rounds_free(void)
{
    xSemaphoreTake(lock, portMAX_DELAY);
    int n = ammo - (fire_step == SPINUP || fire_step == AIMING);   // a shot about to push
    xSemaphoreGive(lock);
    return n;
}

int launcher_ammo(void)
{
    xSemaphoreTake(lock, portMAX_DELAY);
    int n = ammo;
    xSemaphoreGive(lock);
    return n;
}

void launcher_reload(int rounds)
{
    xSemaphoreTake(lock, portMAX_DELAY);
    ammo = rounds < 0 ? 0 : rounds > MAG_SIZE ? MAG_SIZE : rounds;
    ammo_dirty = true;
    xSemaphoreGive(lock);
}

// ---------------------------------------------------------------- commands
void launcher_heartbeat(void)
{
    xSemaphoreTake(lock, portMAX_DELAY);
    last_contact = millis();
    xSemaphoreGive(lock);
}

void launcher_set(float p, float t, float pu, float m)
{
    xSemaphoreTake(lock, portMAX_DELAY);
    if (!isnan(p) && !aimed) pan.target  = clampf(p, PAN_MIN, PAN_MAX);   // an aimed shot owns the aim
    if (!isnan(t) && !aimed) tilt.target = clampf(t, TILT_MIN, TILT_MAX);
    if (!isnan(pu) && fire_step == IDLE) { push = clampf(pu, 0, 1); push_raw = NAN; }
    if (!isnan(m) && isnan(push_raw) && !aimed) {
        motor_target = clampf(m, 0, 100);
        if (fire_step != IDLE) motor_before_fire = motor_target;
    }
    xSemaphoreGive(lock);
}

void launcher_stop(void)
{
    xSemaphoreTake(lock, portMAX_DELAY);
    motor_target = 0; motor_before_fire = 0; push = 0; fire_step = IDLE; push_raw = NAN; aimed = false;
    xSemaphoreGive(lock);
}

void launcher_test(char ch, float pct, int ms)
{
    xSemaphoreTake(lock, portMAX_DELAY);
    if (fire_step == IDLE && isnan(push_raw)) {
        motor_mask = ch == 'b' ? 2 : 1;
        motor_target = clampf(pct, 0, 100);
        test_until = millis() + ms;
    }
    xSemaphoreGive(lock);
}

void launcher_all_stop(void)
{
    xSemaphoreTake(lock, portMAX_DELAY);
    motor_target = motor_cur = 0; motor_before_fire = 0; push = push_cur = 0; fire_step = IDLE; aimed = false;
    write_motors();
    outputs_push_deg(push_deg());
    xSemaphoreGive(lock);
}

// ---------------------------------------------------------------- pusher calibration
void launcher_pusher_raw(float deg)
{
    xSemaphoreTake(lock, portMAX_DELAY);
    if (fire_step == IDLE) {
        push_raw = clampf(deg, 0, 180);
        motor_target = 0; motor_before_fire = 0; test_until = 0;   // wheels stay off while calibrating
    }
    xSemaphoreGive(lock);
}

void launcher_pusher_release(void)
{
    xSemaphoreTake(lock, portMAX_DELAY);
    push_raw = NAN;
    push = 0;
    xSemaphoreGive(lock);
}

bool launcher_pusher_save(float rest, float fire)
{
    if (isnan(rest) || isnan(fire) || rest < 0 || rest > 180 || fire < 0 || fire > 180 ||
        fabsf(fire - rest) < PUSH_MIN_SWING_DEG)
        return false;
    xSemaphoreTake(lock, portMAX_DELAY);
    push_rest = rest;
    push_fire = fire;
    xSemaphoreGive(lock);
    settings_t *s = settings_edit();
    s->push_rest_deg = rest;
    s->push_fire_deg = fire;
    return settings_commit();
}

static const char *boot_reason(void)   // why the board last restarted: tells a brown-out from a crash
{
    switch (esp_reset_reason()) {
    case ESP_RST_POWERON:  return "power-on";
    case ESP_RST_BROWNOUT: return "brownout";
    case ESP_RST_SW:       return "software";
    case ESP_RST_PANIC:    return "panic";
    case ESP_RST_INT_WDT: case ESP_RST_TASK_WDT: case ESP_RST_WDT: return "watchdog";
    case ESP_RST_EXT:      return "reset-pin";
    case ESP_RST_USB:      return "usb";
    default:               return "other";
    }
}

int launcher_state_json(char *buf, size_t len, int rssi)
{
    xSemaphoreTake(lock, portMAX_DELAY);
    int n = snprintf(buf, len,
                     "{\"pan\":%.1f,\"tilt\":%.1f,\"push\":%.2f,\"motor\":%.0f,\"motorTarget\":%.0f,"
                     "\"firing\":%s,\"rssi\":%d,"
                     "\"pushDeg\":%.0f,\"pushRaw\":%s,\"pushRest\":%.0f,\"pushFire\":%.0f,"
                     "\"ammo\":%d,\"magazine\":%d,\"queue\":%d,\"boot\":\"%s\",\"uptime\":%lu}",
                     pan.cur, -tilt.cur, push, motor_cur, motor_target,   // tilt shown nose-up +
                     fire_step != IDLE ? "true" : "false", rssi,
                     push_deg(), isnan(push_raw) ? "false" : "true", push_rest, push_fire,
                     ammo, MAG_SIZE, shotq_len(), boot_reason(), (unsigned long)(esp_timer_get_time() / 1000000));
    xSemaphoreGive(lock);
    return n;
}

// ---------------------------------------------------------------- control tick
void launcher_init(void)
{
    lock = xSemaphoreCreateMutex();
    settings_t s = settings_get();
    push_rest = s.push_rest_deg;
    push_fire = s.push_fire_deg;
    ammo = s.ammo;
    outputs_init();
    outputs_push_deg(push_deg());
    last_contact = millis();
}

void launcher_tick(float dt)
{
    xSemaphoreTake(lock, portMAX_DELAY);
    uint32_t now = millis();
    if (!isnan(push_raw)) motor_target = 0;
    // failsafe: wheels the viewer left spinning. A running shot is never cut off (button shots
    // don't come with a heartbeat), it switches its own wheels off at the end.
    if (fire_step == IDLE && motor_target > 0 && now - last_contact > FAILSAFE_MS) { motor_target = 0; motor_before_fire = 0; }

    if (test_until && (int32_t)(now - test_until) >= 0) { test_until = 0; motor_target = 0; }
    if (!test_until && motor_cur == 0) motor_mask = 3;
    run_fire(now);
    step(&pan, dt);  outputs_pan(pan.cur);
    step(&tilt, dt); outputs_tilt(tilt.cur);
    float pm = dt * 1000.0f / PUSH_SLEW_MS;
    push_cur += clampf(push - push_cur, -pm, pm);
    outputs_push_deg(push_deg());
    float m = MOTOR_RAMP * dt;
    motor_cur += clampf(motor_target - motor_cur, -m, m);
    write_motors();
    bool save_ammo = ammo_dirty;
    int rounds = ammo;
    ammo_dirty = false;
    xSemaphoreGive(lock);
    if (save_ammo) {   // flash write outside the lock
        settings_edit()->ammo = rounds;
        settings_commit();
    }
}
