#include "aim.h"
#include <math.h>
#include <stddef.h>

#define G       9.81f
#define DEG     (3.14159265f / 180.0f)
#define DT      0.01f     // s, RK4 step: well under 1 mm error for these flights
#define V_MAX   30.0f     // m/s, upper bound for the speed search
#define T_MAX   5.0f      // s, give up on a flight after this long

// ---------------------------------------------------------------- model
float aim_speed_for_duty(const aim_model_t *m, float duty) { return m->p.a * duty - m->p.b; }
float aim_duty_for_speed(const aim_model_t *m, float speed) { return (speed + m->p.b) / m->p.a; }

typedef struct { float x, z, vx, vz; } state_t;

// Internally the shot is worked out with elevation e = -tilt (nose up +), in the vertical plane of
// the shot: x = horizontal distance along the shot from the pan axis, z = height in {0}.

static float side_offset(const aim_model_t *m) { return m->tilt.y + m->muzzle.y; }   // left of the shot plane

static void muzzle_home_rotated(const aim_model_t *m, float tilt_deg, float *fwd, float *up)
{
    float e = -tilt_deg * DEG, c = cosf(e), sn = sinf(e);   // tilt turns the muzzle about the left axis
    *fwd = m->muzzle.x * c - m->muzzle.z * sn;
    *up = m->muzzle.x * sn + m->muzzle.z * c;
}

static void launch(const aim_model_t *m, float tilt_deg, float speed, state_t *s)
{
    float fwd, up;
    muzzle_home_rotated(m, tilt_deg, &fwd, &up);
    s->x = m->tilt.x + fwd;
    s->z = m->pan.z + m->tilt.z + up;
    float e = -(tilt_deg + m->p.tilt0) * DEG;                // the yadom leaves at tilt + tilt0
    s->vx = speed * cosf(e);
    s->vz = speed * sinf(e);
}

aim_vec_t aim_muzzle_world(const aim_model_t *m, float pan_deg, float tilt_deg)
{
    float fwd, up, ps = pan_deg * DEG;
    muzzle_home_rotated(m, tilt_deg, &fwd, &up);
    float x = m->tilt.x + fwd, y = side_offset(m);           // in {1}
    return (aim_vec_t){m->pan.x + x * cosf(ps) - y * sinf(ps),
                       m->pan.y + x * sinf(ps) + y * cosf(ps),
                       m->pan.z + m->tilt.z + up};
}

static void accel(float k, float vx, float vz, float *ax, float *az)
{
    float v = sqrtf(vx * vx + vz * vz);
    *ax = -k * v * vx;
    *az = -G - k * v * vz;
}

static void rk4(float k, state_t *s)
{
    float ax1, az1, ax2, az2, ax3, az3, ax4, az4, h = DT / 2;
    accel(k, s->vx, s->vz, &ax1, &az1);
    accel(k, s->vx + h * ax1, s->vz + h * az1, &ax2, &az2);
    accel(k, s->vx + h * ax2, s->vz + h * az2, &ax3, &az3);
    accel(k, s->vx + DT * ax3, s->vz + DT * az3, &ax4, &az4);
    s->x += DT * (s->vx + DT / 6 * (ax1 + ax2 + ax3));
    s->z += DT * (s->vz + DT / 6 * (az1 + az2 + az3));
    s->vx += DT / 6 * (ax1 + 2 * ax2 + 2 * ax3 + ax4);
    s->vz += DT / 6 * (az1 + 2 * az2 + 2 * az3 + az4);
}

float aim_height_at(const aim_model_t *m, float tilt_deg, float speed, float dist, float *t_out)
{
    state_t s, prev;
    launch(m, tilt_deg, speed, &s);
    if (s.x >= dist) return -INFINITY;   // target inside the muzzle
    for (float t = 0; t < T_MAX; t += DT) {
        prev = s;
        rk4(m->p.k, &s);
        if (s.x >= dist) {               // crossed: interpolate inside the step
            float f = (dist - prev.x) / (s.x - prev.x);
            if (t_out) *t_out = t + f * DT;
            return prev.z + f * (s.z - prev.z);
        }
        if (s.z < -2.0f || s.vx <= 0) break;   // well below the floor
    }
    return -INFINITY;
}

float aim_landing(const aim_model_t *m, float tilt_deg, float speed)
{
    state_t s, prev;
    float x = NAN, side = side_offset(m);
    launch(m, tilt_deg, speed, &s);
    for (float t = 0; t < T_MAX; t += DT) {
        prev = s;
        rk4(m->p.k, &s);
        if (s.z <= m->floor_z) {
            x = prev.x + (s.x - prev.x) * (prev.z - m->floor_z) / (prev.z - s.z);
            break;
        }
    }
    if (isnan(x)) x = s.x;
    return sqrtf(x * x + side * side);   // measured straight from the point under the pan axis
}

float aim_required_speed(const aim_model_t *m, float tilt_deg, float dist, float z)
{
    // height at `dist` rises with speed, so bisect on speed
    if (aim_height_at(m, tilt_deg, V_MAX, dist, NULL) < z) return NAN;
    float lo = 0.05f, hi = V_MAX;
    if (aim_height_at(m, tilt_deg, lo, dist, NULL) >= z) return lo;
    for (int i = 0; i < 22; i++) {
        float mid = (lo + hi) / 2;
        if (aim_height_at(m, tilt_deg, mid, dist, NULL) < z) lo = mid; else hi = mid;
    }
    return (lo + hi) / 2;
}

// ---------------------------------------------------------------- solver
static float speed_or_inf(const aim_model_t *m, float tilt, float dist, float z)
{
    float v = aim_required_speed(m, tilt, dist, z);
    return isnan(v) ? INFINITY : v;
}

// tilt in [lo, hi] where the required speed equals v (speed is monotonic on that side)
static float tilt_for_speed(const aim_model_t *m, float lo, float hi, float v, float dist, float z)
{
    int rising = speed_or_inf(m, hi, dist, z) > speed_or_inf(m, lo, dist, z);
    for (int i = 0; i < 20; i++) {
        float mid = (lo + hi) / 2;
        int above = speed_or_inf(m, mid, dist, z) > v;
        if (above == rising) hi = mid; else lo = mid;
    }
    return (lo + hi) / 2;
}

aim_solution_t aim_solve(const aim_model_t *m, aim_target_t t)
{
    aim_solution_t r = {.status = AIM_TOO_FAR, .pan = NAN, .tilt = NAN, .speed = NAN, .duty = NAN, .flight_s = NAN};
    // pan: turn so the shot plane (offset `side` to the left of the pan axis) passes the target
    float rx = t.x - m->pan.x, ry = t.y - m->pan.y, rho = sqrtf(rx * rx + ry * ry), side = side_offset(m);
    if (rho <= fabsf(side) + 0.01f) { r.status = AIM_TOO_CLOSE; return r; }
    float dist = sqrtf(rho * rho - side * side);
    r.pan = (atan2f(ry, rx) - atan2f(side, dist)) / DEG;
    if (r.pan < m->pan_min || r.pan > m->pan_max) { r.status = AIM_OUTSIDE_PAN; return r; }
    float v_lo = aim_speed_for_duty(m, m->duty_min), v_hi = aim_speed_for_duty(m, m->duty_max);

    // lowest required speed over the tilt range: golden-section search (one dip), then the ends
    const float gr = 0.618034f;
    float a = m->tilt_min, b = m->tilt_max;
    float c = b - gr * (b - a), d = a + gr * (b - a);
    float fc = speed_or_inf(m, c, dist, t.z), fd = speed_or_inf(m, d, dist, t.z);
    for (int i = 0; i < 18; i++) {
        if (fc < fd) { b = d; d = c; fd = fc; c = b - gr * (b - a); fc = speed_or_inf(m, c, dist, t.z); }
        else         { a = c; c = d; fc = fd; d = a + gr * (b - a); fd = speed_or_inf(m, d, dist, t.z); }
    }
    float best = (a + b) / 2, v = speed_or_inf(m, best, dist, t.z);
    // ends of the range: "up" = most nose-up = tilt_min (kinematic sign); on a tie the higher arc wins
    float f_up = speed_or_inf(m, m->tilt_min, dist, t.z), f_dn = speed_or_inf(m, m->tilt_max, dist, t.z);
    if (f_up <= v) { best = m->tilt_min; v = f_up; }
    if (f_dn < v)  { best = m->tilt_max; v = f_dn; }

    if (v > v_hi) return r;                                  // TOO_FAR (also unreachable: INFINITY)
    if (v < v_lo) {
        // even the slowest allowed shot overshoots at the best tilt: move away from it until the
        // needed speed rises to v_lo. Prefer the higher arc (softer landing).
        if (f_up >= v_lo && f_up < INFINITY)      best = tilt_for_speed(m, m->tilt_min, best, v_lo, dist, t.z);
        else if (f_dn >= v_lo && f_dn < INFINITY) best = tilt_for_speed(m, best, m->tilt_max, v_lo, dist, t.z);
        else { r.status = AIM_TOO_CLOSE; return r; }
        v = speed_or_inf(m, best, dist, t.z);
    }
    r.status = AIM_OK;
    r.tilt = best;
    r.speed = v;
    r.duty = aim_duty_for_speed(m, v);
    aim_height_at(m, best, v, dist, &r.flight_s);
    return r;
}

// ---------------------------------------------------------------- fit
#define NP 4

static void set_params(aim_model_t *m, const float q[NP])
{
    m->p = (aim_params_t){q[0], q[1], q[2] < 0 ? 0 : q[2], q[3]};
}

static float residual(aim_model_t *m, const aim_shot_t *s)
{
    float v = aim_speed_for_duty(m, s->duty);
    if (v <= 0.05f) return -s->dist;                         // model says it never leaves
    return aim_landing(m, s->tilt, v) - s->dist;
}

static float cost(aim_model_t *m, const aim_shot_t *shots, int n)
{
    float c = 0;
    for (int i = 0; i < n; i++) { float r = residual(m, &shots[i]); c += r * r; }
    return c;
}

// solves A x = y for NP x NP (Gaussian elimination, partial pivot); 0 if singular
static int solve(float A[NP][NP], float y[NP], float x[NP])
{
    for (int c = 0; c < NP; c++) {
        int p = c;
        for (int r = c + 1; r < NP; r++) if (fabsf(A[r][c]) > fabsf(A[p][c])) p = r;
        if (fabsf(A[p][c]) < 1e-12f) return 0;
        for (int k = 0; k < NP; k++) { float t = A[c][k]; A[c][k] = A[p][k]; A[p][k] = t; }
        float t = y[c]; y[c] = y[p]; y[p] = t;
        for (int r = c + 1; r < NP; r++) {
            float f = A[r][c] / A[c][c];
            for (int k = c; k < NP; k++) A[r][k] -= f * A[c][k];
            y[r] -= f * y[c];
        }
    }
    for (int r = NP - 1; r >= 0; r--) {
        float s = y[r];
        for (int k = r + 1; k < NP; k++) s -= A[r][k] * x[k];
        x[r] = s / A[r][r];
    }
    return 1;
}

int aim_fit(aim_model_t *m, const aim_shot_t *shots, int n, aim_fit_report_t *rep, void (*yield)(void))
{
    // enough spread to separate the four numbers?
    float dmin = INFINITY, dmax = -INFINITY, tmin = INFINITY, tmax = -INFINITY;
    for (int i = 0; i < n; i++) {
        dmin = fminf(dmin, shots[i].duty); dmax = fmaxf(dmax, shots[i].duty);
        tmin = fminf(tmin, shots[i].tilt); tmax = fmaxf(tmax, shots[i].tilt);
    }
    if (n < 6 || dmax - dmin < 1 || tmax - tmin < 1) return AIM_FIT_TOO_FEW;

    // starting point: no drag, no tilt offset, each shot's speed from the drag-free formula,
    // then a straight line speed vs duty
    m->p = (aim_params_t){0, 0, 0, 0};
    float sx = 0, sy = 0, sxx = 0, sxy = 0;
    int cnt = 0;
    float side = side_offset(m);
    for (int i = 0; i < n; i++) {
        float along = sqrtf(fmaxf(shots[i].dist * shots[i].dist - side * side, 0));
        float v = aim_required_speed(m, shots[i].tilt, along, m->floor_z);
        if (isnan(v)) continue;
        sx += shots[i].duty; sy += v; sxx += shots[i].duty * shots[i].duty; sxy += shots[i].duty * v;
        cnt++;
    }
    float den = cnt * sxx - sx * sx;
    if (cnt < 2 || den <= 0) return AIM_FIT_TOO_FEW;
    float slope = (cnt * sxy - sx * sy) / den;
    if (slope <= 0) return AIM_FIT_BAD_DATA;
    float q[NP] = {slope, -(sy - slope * sx) / cnt, 0.0f, 0.0f};
    const float step[NP] = {1e-4f, 1e-3f, 1e-3f, 0.02f};      // finite-difference steps

    set_params(m, q);
    float c0 = cost(m, shots, n), lambda = 1e-3f;
    int it;
    for (it = 0; it < 60; it++) {
        if (yield) yield();
        // J^T J and J^T r from finite differences
        float JtJ[NP][NP] = {{0}}, Jtr[NP] = {0};
        for (int i = 0; i < n; i++) {
            set_params(m, q);
            float r = residual(m, &shots[i]), J[NP];
            for (int j = 0; j < NP; j++) {
                float qj[NP] = {q[0], q[1], q[2], q[3]};
                qj[j] += step[j];
                set_params(m, qj);
                J[j] = (residual(m, &shots[i]) - r) / step[j];
            }
            for (int j = 0; j < NP; j++) {
                Jtr[j] += J[j] * r;
                for (int k = 0; k < NP; k++) JtJ[j][k] += J[j] * J[k];
            }
        }
        // try steps, raising damping until the cost drops
        int improved = 0;
        while (lambda < 1e8f) {
            float A[NP][NP], y[NP], dq[NP], qn[NP];
            for (int j = 0; j < NP; j++) {
                for (int k = 0; k < NP; k++) A[j][k] = JtJ[j][k];
                A[j][j] += lambda * (JtJ[j][j] + 1e-9f);
                y[j] = -Jtr[j];
            }
            if (!solve(A, y, dq)) { lambda *= 10; continue; }
            for (int j = 0; j < NP; j++) qn[j] = q[j] + dq[j];
            if (qn[2] < 0) qn[2] = 0;                       // drag can't be negative
            set_params(m, qn);
            float c1 = cost(m, shots, n);
            if (c1 < c0) {
                int done = c0 - c1 < 1e-7f * c0 + 1e-10f;
                for (int j = 0; j < NP; j++) q[j] = qn[j];
                c0 = c1; lambda = fmaxf(lambda / 3, 1e-7f); improved = 1;
                if (done) improved = 2;
                break;
            }
            lambda *= 4;
        }
        if (improved != 1) break;                           // converged or stuck
    }

    set_params(m, q);
    m->duty_min = dmin;
    m->duty_max = dmax;
    if (rep) {
        float worst = 0;
        for (int i = 0; i < n; i++) worst = fmaxf(worst, fabsf(residual(m, &shots[i])));
        rep->rms = sqrtf(c0 / n);
        rep->max_err = worst;
        rep->iterations = it;
    }
    return AIM_FIT_OK;
}
