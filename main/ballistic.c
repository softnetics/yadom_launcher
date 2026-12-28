#include "ballistic.h"
#include "config.h"
#include "launcher.h"
#include "settings.h"
#include <math.h>
#include <stdio.h>
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "ballistic";

static aim_shot_t shots[SETTINGS_MAX_SHOTS];
static int n_shots;
static float last_duty = NAN, last_tilt = NAN;   // last benchmark shot

static aim_model_t model(const settings_t *s)
{
    return (aim_model_t){
        .pan = {AIM_PAN_X, AIM_PAN_Y, AIM_PAN_Z}, .tilt = {AIM_TILT_X, AIM_TILT_Y, AIM_TILT_Z},
        .muzzle = {AIM_MUZZLE_X, AIM_MUZZLE_Y, AIM_MUZZLE_Z}, .floor_z = -s->base_h,
        .tilt_min = TILT_MIN, .tilt_max = TILT_MAX, .pan_min = PAN_MIN, .pan_max = PAN_MAX,
        .duty_min = s->duty_min, .duty_max = s->duty_max, .p = s->model,
    };
}

void ballistic_init(void)
{
    n_shots = settings_load_shots(shots, SETTINGS_MAX_SHOTS);
    ESP_LOGI(TAG, "%d benchmark shots", n_shots);
}

bool ballistic_set_height(float h)
{
    if (isnan(h) || h < 0 || h > 5) return false;
    settings_t *s = settings_edit();
    s->base_h = h;
    s->model_valid = false;   // the fit depends on the height: refit
    return settings_commit();
}

int ballistic_add_shot(float duty, float tilt, float dist)
{
    if (isnan(duty)) duty = last_duty;
    if (isnan(tilt)) tilt = last_tilt;
    if (isnan(duty) || isnan(tilt) || isnan(dist) || dist <= 0 || n_shots == SETTINGS_MAX_SHOTS) return -1;
    shots[n_shots++] = (aim_shot_t){duty, tilt, dist};
    settings_save_shots(shots, n_shots);
    return n_shots;
}

int ballistic_undo(void)
{
    if (n_shots) settings_save_shots(shots, --n_shots);
    return n_shots;
}

void ballistic_clear(void)
{
    n_shots = 0;
    settings_save_shots(shots, 0);
}

bool ballistic_bench_shot(float duty, float tilt, float pan)
{
    if (isnan(duty) || isnan(tilt)) return false;
    if (!launcher_shoot(isnan(pan) ? 0 : pan, tilt, duty)) return false;
    last_duty = duty;
    last_tilt = tilt;
    return true;
}

static void yield(void) { vTaskDelay(1); }   // keeps the idle task (watchdog) and the control loop running

int ballistic_fit(aim_fit_report_t *rep)
{
    settings_t s = settings_get();
    aim_model_t m = model(&s);
    int64_t t0 = esp_timer_get_time();
    int rc = aim_fit(&m, shots, n_shots, rep, yield);
    if (rc != AIM_FIT_OK) return rc;
    ESP_LOGI(TAG, "fit in %lld ms: a %.4f b %.3f k %.4f tilt0 %+.2f, rms %.1f mm",
             (esp_timer_get_time() - t0) / 1000, m.p.a, m.p.b, m.p.k, m.p.tilt0, rep->rms * 1000);
    settings_t *e = settings_edit();
    e->model = m.p;
    e->duty_min = m.duty_min;
    e->duty_max = m.duty_max;
    e->fit_rms = rep->rms;
    e->fit_max = rep->max_err;
    e->model_valid = true;
    settings_commit();
    return rc;
}

bool ballistic_solve(aim_target_t t, aim_solution_t *out)
{
    settings_t s = settings_get();
    if (!s.model_valid) return false;
    aim_model_t m = model(&s);
    *out = aim_solve(&m, t);
    return true;
}

int ballistic_json(char *buf, size_t len)
{
    settings_t s = settings_get();
    aim_model_t m = model(&s);
    int n = snprintf(buf, len,
                     "{\"height\":%.3f,\"fitted\":%s,\"a\":%.5f,\"b\":%.4f,\"k\":%.5f,\"tilt0\":%.3f,"
                     "\"dutyMin\":%.1f,\"dutyMax\":%.1f,\"rms\":%.4f,\"maxErr\":%.4f,\"shots\":[",
                     s.base_h, s.model_valid ? "true" : "false", s.model.a, s.model.b, s.model.k, -s.model.tilt0,
                     s.duty_min, s.duty_max, s.fit_rms, s.fit_max);
    for (int i = 0; i < n_shots && n < (int)len; i++) {
        char err[16] = "null";
        if (s.model_valid) {
            float v = aim_speed_for_duty(&m, shots[i].duty);
            snprintf(err, sizeof err, "%.4f", aim_landing(&m, shots[i].tilt, v) - shots[i].dist);
        }
        n += snprintf(buf + n, len - n, "%s[%.1f,%.1f,%.3f,%s]", i ? "," : "",
                      shots[i].duty, -shots[i].tilt, shots[i].dist, err);   // tilt shown nose-up +
    }
    if (n < (int)len) n += snprintf(buf + n, len - n, "]}");
    return n;
}
