// Host test for main/aim.c. The "real world" here is an independent 3D simulation: forward
// kinematics with rotation matrices (Rz(pan) * Ry(tilt), right-hand rule, tilt + = nose down) and a
// fine-step flight in double precision, not the shot-plane code under test.
//
//   gcc -std=c11 -O2 -Wall -Wextra -I main test/aim_test.c main/aim.c -lm -o build/aim_test && build/aim_test

#include "aim.h"
#include <math.h>
#include <stdio.h>
#include <time.h>

#define DEG (3.14159265358979 / 180.0)
static int fails = 0;

#define CHECK(cond, ...) do { if (!(cond)) { fails++; printf("FAIL %s:%d  ", __FILE__, __LINE__); \
    printf(__VA_ARGS__); printf("\n"); } } while (0)

// "true" shooter: 40 % -> 2.4 m/s, 100 % -> 6.9 m/s, some drag, yadom leaves 2 deg nose-up of x_E
static const aim_params_t TRUTH = {.a = 0.075f, .b = 0.6f, .k = 0.05f, .tilt0 = -2.0f};

// geometry from the CAD (config.h); the robot stands on a 0.70 m stand
static aim_model_t model(aim_params_t p)
{
    return (aim_model_t){
        .pan = {0, 0, 0.0585f}, .tilt = {0, 0, 0.035f}, .muzzle = {0.0335f, 0, 0.034f}, .floor_z = -0.70f,
        .tilt_min = -30, .tilt_max = 30, .pan_min = -90, .pan_max = 90,
        .duty_min = 40, .duty_max = 100, .p = p,
    };
}

// same, with every joint off-centre: tests the pan solution and the forward kinematics
static aim_model_t model_offsets(aim_params_t p)
{
    aim_model_t m = model(p);
    m.pan = (aim_vec_t){0.010f, -0.006f, 0.055f};
    m.tilt = (aim_vec_t){0.008f, 0.015f, 0.035f};
    m.muzzle = (aim_vec_t){0.0335f, 0.005f, 0.034f};
    return m;
}

// ---- independent reference
typedef struct { double x, y, z; } v3;

static v3 ry(v3 v, double t) { return (v3){v.x * cos(t) + v.z * sin(t), v.y, -v.x * sin(t) + v.z * cos(t)}; }
static v3 rz(v3 v, double t) { return (v3){v.x * cos(t) - v.y * sin(t), v.x * sin(t) + v.y * cos(t), v.z}; }
static v3 add(v3 a, v3 b) { return (v3){a.x + b.x, a.y + b.y, a.z + b.z}; }
static v3 vec(aim_vec_t a) { return (v3){a.x, a.y, a.z}; }

// world muzzle position and launch velocity for a pose
static void ref_launch(const aim_model_t *m, double pan, double tilt, double v, v3 *pos, v3 *vel)
{
    v3 local = add(vec(m->tilt), ry(vec(m->muzzle), tilt * DEG));
    *pos = add(vec(m->pan), rz(local, pan * DEG));
    v3 dir = rz(ry((v3){1, 0, 0}, (tilt + m->p.tilt0) * DEG), pan * DEG);
    *vel = (v3){dir.x * v, dir.y * v, dir.z * v};
}

static void ref_step(v3 *p, v3 *u, double k, double dt)
{
    double sp = sqrt(u->x * u->x + u->y * u->y + u->z * u->z);
    u->x += -k * sp * u->x * dt;
    u->y += -k * sp * u->y * dt;
    u->z += (-9.81 - k * sp * u->z) * dt;
    p->x += u->x * dt; p->y += u->y * dt; p->z += u->z * dt;
}

// closest the flight comes to the target
static double ref_miss(const aim_model_t *m, double pan, double tilt, double v, aim_target_t t)
{
    v3 p, u;
    ref_launch(m, pan, tilt, v, &p, &u);
    double best = 1e9;
    for (int i = 0; i < 400000 && p.z > m->floor_z - 1; i++) {
        double d = sqrt((p.x - t.x) * (p.x - t.x) + (p.y - t.y) * (p.y - t.y) + (p.z - t.z) * (p.z - t.z));
        if (d < best) best = d;
        ref_step(&p, &u, m->p.k, 2e-5);
    }
    return best;
}

// where it lands on the floor, measured straight from the point under the pan axis
static double ref_landing(const aim_model_t *m, double tilt, double v)
{
    v3 p, u;
    ref_launch(m, 0, tilt, v, &p, &u);
    while (p.z > m->floor_z) ref_step(&p, &u, m->p.k, 1e-5);
    return sqrt((p.x - m->pan.x) * (p.x - m->pan.x) + (p.y - m->pan.y) * (p.y - m->pan.y));
}

// ---- tests
static void test_forward_kinematics(void)
{
    aim_model_t m = model_offsets(TRUTH);
    const double poses[][2] = {{0, 0}, {90, 0}, {-45, -30}, {30, 20}};
    for (int i = 0; i < 4; i++) {
        v3 want, vel;
        ref_launch(&m, poses[i][0], poses[i][1], 1, &want, &vel);
        aim_vec_t got = aim_muzzle_world(&m, poses[i][0], poses[i][1]);
        double e = fabs(got.x - want.x) + fabs(got.y - want.y) + fabs(got.z - want.z);
        CHECK(e < 1e-5, "pose %d: muzzle (%.4f %.4f %.4f) want (%.4f %.4f %.4f)", i, got.x, got.y, got.z,
              want.x, want.y, want.z);
    }
    // signs: nose up (tilt < 0) lifts the muzzle, pan + turns it left (+y)
    aim_model_t c = model(TRUTH);
    CHECK(aim_muzzle_world(&c, 0, -30).z > aim_muzzle_world(&c, 0, 30).z, "tilt sign");
    CHECK(aim_muzzle_world(&c, 45, 0).y > 0, "pan sign");
}

static void test_drag_free_matches_formula(void)
{
    // no drag, no offset: the speed must match the closed-form projectile formula
    aim_model_t m = model((aim_params_t){0.075f, 0.6f, 0, 0});
    const float tilts[] = {10, 0, -15, -30};   // kinematic: nose up is negative
    for (int i = 0; i < 4; i++) {
        double e = -tilts[i] * DEG;
        double mx = m.muzzle.x * cos(e) - m.muzzle.z * sin(e);
        double mz = m.pan.z + m.tilt.z + m.muzzle.x * sin(e) + m.muzzle.z * cos(e);
        double d = 2.2 - mx, dz = -0.6 - mz;   // low enough that the 10 deg nose-down shot reaches it
        double want = sqrt(9.81 * d * d / (2 * cos(e) * cos(e) * (d * tan(e) - dz)));
        float got = aim_required_speed(&m, tilts[i], 2.2f, -0.6f);
        CHECK(fabs(got - want) < 1e-3 * want, "tilt %.0f: %.4f m/s, formula %.4f", tilts[i], got, want);
    }
}

static void reach(const char *label, aim_model_t m)
{
    // tables 0.75 m above the floor = 0.05 m above the base (stand is 0.70)
    const aim_target_t targets[] = {
        {2.0f, 0.0f, 0.05f},     // straight ahead
        {2.5f, -1.5f, 0.05f},    // ahead, to the right (y < 0)
        {1.5f, 1.0f, 0.05f},     // ahead, to the left
        {3.0f, 0.5f, -0.70f},    // floor
        {1.2f, 0.0f, 0.40f},     // above the muzzle
    };
    printf("  %s\n", label);
    for (unsigned i = 0; i < sizeof targets / sizeof targets[0]; i++) {
        aim_target_t t = targets[i];
        aim_solution_t s = aim_solve(&m, t);
        CHECK(s.status == AIM_OK, "%s target %u: status %d", label, i, s.status);
        if (s.status != AIM_OK) continue;
        double miss = ref_miss(&m, s.pan, s.tilt, s.speed, t);
        CHECK(miss < 0.01, "%s target %u: misses by %.3f m", label, i, miss);
        CHECK(fabs(aim_speed_for_duty(&m, s.duty) - s.speed) < 1e-3, "%s target %u: duty", label, i);
        CHECK(s.duty >= 40 - 1e-3 && s.duty <= 100 + 1e-3, "%s target %u: duty %.1f", label, i, s.duty);
        printf("    (%.1f, %+.1f, %+.2f)  pan %+6.1f  tilt %+5.1f (nose up %+5.1f)  v %.2f  duty %5.1f %%  miss %.1f mm\n",
               t.x, t.y, t.z, s.pan, s.tilt, -s.tilt, s.speed, s.duty, miss * 1000);
    }
}

static void test_reaches_targets(void)
{
    reach("CAD geometry", model(TRUTH));
    reach("off-centre joints", model_offsets(TRUTH));
}

static void test_lowest_speed(void)
{
    aim_model_t m = model(TRUTH);
    aim_solution_t s = aim_solve(&m, (aim_target_t){2.5f, 0, 0.1f});
    CHECK(s.status == AIM_OK, "status %d", s.status);
    for (float tilt = -30; tilt <= 30; tilt += 0.5f) {
        float v = aim_required_speed(&m, tilt, 2.5f, 0.1f);
        CHECK(isnan(v) || v >= s.speed - 2e-3f, "tilt %.1f is slower (%.3f < %.3f)", tilt, v, s.speed);
    }
}

static void test_close_target_uses_high_arc(void)
{
    // so close that the best tilt would need less than the 40 % speed: stay at 40 % and steepen
    aim_model_t m = model(TRUTH);
    m.tilt_min = -70;   // room above the best (~50 deg nose up) for this test
    aim_target_t t = {0.4f, 0, 0.2f};
    aim_solution_t s = aim_solve(&m, t);
    CHECK(s.status == AIM_OK, "status %d", s.status);
    CHECK(fabsf(s.duty - 40) < 0.1f, "duty %.2f, want 40", s.duty);
    CHECK(s.tilt < -50, "tilt %.1f should be the steep (nose-up) side", s.tilt);
    double miss = ref_miss(&m, s.pan, s.tilt, s.speed, t);
    CHECK(miss < 0.01, "misses by %.3f", miss);
    printf("  close target: nose up %.1f deg at %.1f %%\n", -s.tilt, s.duty);
}

static void test_limits(void)
{
    aim_model_t m = model(TRUTH);
    CHECK(aim_solve(&m, (aim_target_t){-1, 0.5f, 0.05f}).status == AIM_OUTSIDE_PAN, "behind");
    CHECK(aim_solve(&m, (aim_target_t){12, 0, 0.05f}).status == AIM_TOO_FAR, "12 m");
    CHECK(aim_solve(&m, (aim_target_t){0.15f, 0, -0.70f}).status == AIM_TOO_CLOSE, "15 cm to the floor");
}

// benchmark grid: 7 duties x 4 tilts (nose up 0..30) x 3 repeats, landings from the reference world
static int make_grid(aim_model_t truth, aim_shot_t *shots, double noise_m)
{
    int n = 0;
    unsigned seed = 12345;
    for (int duty = 40; duty <= 100; duty += 10)
        for (int up = 0; up <= 30; up += 10)
            for (int rep = 0; rep < 3; rep++) {
                seed = seed * 1103515245u + 12345u;
                double u = ((seed >> 8) & 0xffff) / 65535.0 - 0.5;   // -0.5 .. 0.5
                double d = ref_landing(&truth, -up, TRUTH.a * duty - TRUTH.b) + 2 * noise_m * u;
                shots[n++] = (aim_shot_t){(float)duty, (float)-up, (float)d};
            }
    return n;
}

static void fit_case(const char *label, aim_model_t truth, double noise)
{
    aim_shot_t shots[100];
    int n = make_grid(truth, shots, noise);
    aim_model_t m = truth;
    m.p = (aim_params_t){0};
    aim_fit_report_t rep;
    int rc = aim_fit(&m, shots, n, &rep, NULL);
    CHECK(rc == AIM_FIT_OK, "%s: rc %d", label, rc);
    printf("  fit (%s):  a %.4f  b %.3f  k %.4f  tilt0 %+.2f  rms %.1f mm  worst %.1f mm  %d it\n", label,
           m.p.a, m.p.b, m.p.k, m.p.tilt0, rep.rms * 1000, rep.max_err * 1000, rep.iterations);
    if (noise == 0) {
        CHECK(fabsf(m.p.a - TRUTH.a) < 0.002f, "a %.4f", m.p.a);
        CHECK(fabsf(m.p.b - TRUTH.b) < 0.08f, "b %.3f", m.p.b);
        CHECK(fabsf(m.p.k - TRUTH.k) < 0.01f, "k %.4f", m.p.k);
        CHECK(fabsf(m.p.tilt0 - TRUTH.tilt0) < 0.3f, "tilt0 %.2f", m.p.tilt0);
        CHECK(rep.rms < 0.003f, "rms %.4f", rep.rms);
        CHECK(m.duty_min == 40 && m.duty_max == 100, "duty range %.0f..%.0f", m.duty_min, m.duty_max);
    }
    // new targets, fired in the TRUE world with the fitted pan, tilt and duty
    const aim_target_t targets[] = {{1.8f, 0.4f, 0.05f}, {2.6f, -0.8f, 0.05f}, {3.2f, 0.0f, 0.05f}};
    for (int i = 0; i < 3; i++) {
        aim_solution_t s = aim_solve(&m, targets[i]);
        CHECK(s.status == AIM_OK, "%s target %d status %d", label, i, s.status);
        double miss = ref_miss(&truth, s.pan, s.tilt, TRUTH.a * s.duty - TRUTH.b, targets[i]);
        CHECK(miss < 0.04, "%s target %d: misses by %.3f m", label, i, miss);
        printf("    true-world miss at (%.1f, %+.1f): %.1f cm\n", targets[i].x, targets[i].y, miss * 100);
    }
}

static void test_fit(void)
{
    fit_case("no noise", model(TRUTH), 0);
    fit_case("+-2 cm", model(TRUTH), 0.02);
    fit_case("off-centre, +-2 cm", model_offsets(TRUTH), 0.02);
}

static void test_fit_rejects(void)
{
    aim_model_t m = model((aim_params_t){0});
    aim_shot_t few[] = {{50, -10, 1.5f}, {70, -20, 2.0f}};
    CHECK(aim_fit(&m, few, 2, NULL, NULL) == AIM_FIT_TOO_FEW, "2 shots accepted");
    aim_shot_t one_tilt[6] = {{40, -20, 1}, {50, -20, 1.3f}, {60, -20, 1.6f}, {70, -20, 1.9f}, {80, -20, 2.2f}, {90, -20, 2.5f}};
    CHECK(aim_fit(&m, one_tilt, 6, NULL, NULL) == AIM_FIT_TOO_FEW, "single tilt accepted");
    aim_shot_t falling[6] = {{40, -10, 3}, {60, -10, 2}, {80, -10, 1}, {40, -30, 3}, {60, -30, 2}, {80, -30, 1}};
    CHECK(aim_fit(&m, falling, 6, NULL, NULL) == AIM_FIT_BAD_DATA, "falling speed accepted");
}

static void time_solve(void)
{
    aim_model_t m = model(TRUTH);
    clock_t c = clock();
    for (int i = 0; i < 20; i++) aim_solve(&m, (aim_target_t){2.0f + i * 0.05f, 0.3f, 0.05f});
    printf("  solve: %.2f ms each on this PC\n", (clock() - c) * 1000.0 / CLOCKS_PER_SEC / 20);
}

int main(void)
{
    test_forward_kinematics();
    test_drag_free_matches_formula();
    test_reaches_targets();
    test_lowest_speed();
    test_close_target_uses_high_arc();
    test_limits();
    test_fit();
    test_fit_rejects();
    time_solve();
    printf(fails ? "%d FAILED\n" : "all passed\n", fails);
    return fails != 0;
}
