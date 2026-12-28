#include "flywheel_core.h"
#include <math.h>
#include <string.h>

// Wheel + motor under a throttle step is a first-order lag of about 40 ms (J 9.6e-6 kg m2, R 0.1 ohm,
// KV 1800). Ki = Kp / lag cancels it and leaves a loop of about 20 rad/s.
#define LAG_S   0.04f
#define LOOP    20.0f

void fw_init(fw_t *f, float full_rpm)
{
    memset(f, 0, sizeof *f);
    f->full_rpm = full_rpm;
    f->u_min = FW_START_RPM / full_rpm;
    f->u_max = fminf(FW_FULL_V_RPM / full_rpm, 1.0f);
}

void fw_set_target(fw_t *f, float rpm, bool a, bool b)
{
    bool running = f->state == FW_SPINUP || f->state == FW_READY;
    if (!(rpm > 0.0f) || !(a || b)) {
        f->state = FW_OFF;
        f->target = f->sp = 0;
        f->shot = FW_SHOT_IDLE;
        f->w[0].u = f->w[1].u = 0;
        return;
    }
    if (rpm < FW_MIN_RPM) rpm = FW_MIN_RPM;
    if (running && rpm == f->target && a == f->w[0].on && b == f->w[1].on) return;
    f->target = rpm;
    f->state = FW_SPINUP;
    f->fault = FW_OK;
    f->shot = FW_SHOT_IDLE;
    f->in_s = f->out_s = 0;
    if (!running) f->sp = f->run_s = 0;
    f->w[0].on = a;
    f->w[1].on = b;
    for (int k = 0; k < 2; k++) {
        fw_wheel_t *w = &f->w[k];
        w->blind_s = w->over_s = 0;
        if (!running || !w->on) w->i = w->u = 0;
    }
    if (!running) {                                 // start the ramp from wheels that still coast
        float lo = a && b ? fminf(f->w[0].rpm, f->w[1].rpm) : f->w[a ? 0 : 1].rpm;
        f->sp = fminf(lo, rpm);
    }
}

static void fail(fw_t *f, fw_fault_t e, int wheel)
{
    f->state = FW_FAULT;
    f->fault = e;
    f->fault_wheel = wheel;
    f->shot = FW_SHOT_IDLE;
    f->w[0].u = f->w[1].u = 0;
}

static float median3(const float *v)
{
    return fmaxf(fminf(v[0], v[1]), fminf(fmaxf(v[0], v[1]), v[2]));
}

static void measure(fw_wheel_t *w, fw_meas_t m)
{
    if (!m.valid) { w->blind_s += FW_DT; return; }
    w->blind_s = 0;
    w->last[w->seen++ % 3] = m.rpm;
    if (w->seen >= 6) w->seen -= 3;
    w->rpm = w->seen >= 3 ? median3(w->last) : m.rpm;
    w->base += (w->rpm - w->base) * FW_DT / 0.03f;
}

static void drive(fw_t *f, fw_wheel_t *w)
{
    float kp = LOOP * LAG_S / f->full_rpm;
    float e = f->sp - w->rpm;
    float i = w->i + e * kp / LAG_S * FW_DT;
    float u = f->sp / f->full_rpm + kp * e + i;
    if ((u < f->u_max || e < 0) && (u > f->u_min || e > 0)) w->i = i;     // no wind-up at the limits
    w->u = fminf(fmaxf(u, f->u_min), f->u_max);
}

void fw_step(fw_t *f, const fw_meas_t m[2])
{
    for (int k = 0; k < 2; k++) measure(&f->w[k], m[k]);
    if (f->state != FW_SPINUP && f->state != FW_READY) return;

    f->run_s += FW_DT;
    float step = f->target / FW_RAMP_S * FW_DT;
    f->sp = f->sp < f->target ? fminf(f->sp + step, f->target) : fmaxf(f->sp - step, f->target);

    bool in = f->sp == f->target;
    for (int k = 0; k < 2; k++) {
        fw_wheel_t *w = &f->w[k];
        if (!w->on) continue;
        if (w->blind_s >= FW_BLIND_S) { fail(f, FW_BLIND, k); return; }
        if (f->run_s >= FW_STALL_S && w->rpm < 300.0f) { fail(f, FW_STALL, k); return; }
        w->over_s = w->rpm > fmaxf(f->sp, f->target) * 1.25f + 500.0f ? w->over_s + FW_DT : 0;
        if (w->over_s >= 0.05f) { fail(f, FW_OVERSPEED, k); return; }
        if (fabsf(w->rpm - f->target) > FW_TOL * f->target) in = false;
        drive(f, w);
    }
    f->in_s = in ? f->in_s + FW_DT : 0;
    f->out_s = in || f->sp != f->target ? 0 : f->out_s + FW_DT;
    if (f->out_s >= FW_LATE_S) {
        int worst = !f->w[0].on || (f->w[1].on && fabsf(f->w[1].rpm - f->target) > fabsf(f->w[0].rpm - f->target));
        fail(f, FW_LATE, worst);
        return;
    }
    f->state = f->in_s >= FW_READY_S ? FW_READY : FW_SPINUP;

    if (f->shot == FW_SHOT_OPEN) {
        f->shot_s += FW_DT;
        for (int k = 0; k < 2; k++) {
            float d = 1.0f - f->w[k].rpm / f->w[k].before;
            if (d > f->w[k].dip) { f->w[k].dip = d; f->w[k].dip_s = f->shot_s; }
        }
        if (f->shot_s >= FW_WINDOW_S)
            f->shot = f->w[0].dip >= FW_DIP_MIN && f->w[1].dip >= FW_DIP_MIN ? FW_SHOT_SEEN : FW_SHOT_MISSED;
    }
}

bool fw_shot_begin(fw_t *f)
{
    if (f->state != FW_READY || !f->w[0].on || !f->w[1].on || f->shot == FW_SHOT_OPEN) return false;
    f->shot = FW_SHOT_OPEN;
    f->shot_s = 0;
    for (int k = 0; k < 2; k++) {
        f->w[k].before = f->w[k].base;
        f->w[k].dip = f->w[k].dip_s = 0;
    }
    return true;
}

const char *fw_fault_name(fw_fault_t e)
{
    switch (e) {
    case FW_OK:        return "none";
    case FW_LATE:      return "speed not reached or not held";
    case FW_BLIND:     return "no speed reading from the ESC";
    case FW_STALL:     return "wheel does not turn";
    case FW_OVERSPEED: return "wheel too fast";
    }
    return "?";
}
