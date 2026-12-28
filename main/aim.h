// Target position -> pan / tilt / flywheel duty, from a ballistic model fitted to test shots.
// Pure math: no ESP-IDF calls, so it is unit-tested on the computer (test/aim_test.c).
//
// Frames (right-hand rule, metres, degrees):
//   {0} world   origin at the bottom centre of the robot base. x front, y LEFT, z up.
//   {1} pan     joint origin `pan` in {0}; rotates by pan about z (+ = left, counter-clockwise from above).
//   {2} tilt    joint origin `tilt` from {1} at home pose; axis points left (z2 = +y1), so by the
//               right-hand rule + tilt = nose DOWN. Interfaces that show tilt to people (HTTP API,
//               viewer, benchmark script) flip the sign so nose up reads +.
//   {E} muzzle  the point of most contact between the wheels and the yadom, `muzzle` from {2} at
//               home pose. Rigid on the tilting link; at home it is aligned with {0}. Shots leave
//               along x_E.
//
// Model (4 fitted numbers, aim_params_t):
//   exit speed      v = a * duty - b               flywheel duty in %, steady supply voltage
//   launch angle    tilt + tilt0                   the yadom may not leave exactly along x_E
//   flight          gravity + air drag  dv/dt = -k |v| v
//
// The solver picks the LOWEST exit speed that reaches the target inside the tilt range: the yadom
// arrives slowest, which is the easiest to catch. It only uses duties inside the range the model
// was fitted on (no extrapolation).
#pragma once

typedef struct {
    float a;          // m/s per % duty
    float b;          // m/s lost to friction
    float k;          // 1/m, air drag
    float tilt0;      // deg, same sign as tilt
} aim_params_t;

typedef struct { float x, y, z; } aim_vec_t;

typedef struct {
    aim_vec_t pan;               // pan joint origin in {0}
    aim_vec_t tilt;              // tilt joint origin from {1}, home pose
    aim_vec_t muzzle;            // muzzle from {2}, home pose
    float floor_z;               // where benchmark shots land, in {0} (minus the base height)
    float tilt_min, tilt_max;    // deg, kinematic sign (+ = nose down)
    float pan_min, pan_max;      // deg (+ = left)
    float duty_min, duty_max;    // % benchmarked range: the solver stays inside it
    aim_params_t p;
} aim_model_t;

typedef aim_vec_t aim_target_t;  // in {0}

typedef enum {
    AIM_OK,
    AIM_OUTSIDE_PAN,     // target is behind / beside the pan range
    AIM_TOO_CLOSE,       // even the lowest benchmarked duty overshoots at every tilt
    AIM_TOO_FAR,         // needs more than the highest benchmarked duty
} aim_status_t;

typedef struct {
    aim_status_t status;
    float pan, tilt;     // deg, kinematic signs
    float speed;         // m/s at the muzzle
    float duty;          // %
    float flight_s;      // muzzle to target
} aim_solution_t;

aim_solution_t aim_solve(const aim_model_t *m, aim_target_t t);

// Muzzle position in {0} for a pan / tilt pose (forward kinematics)
aim_vec_t aim_muzzle_world(const aim_model_t *m, float pan_deg, float tilt_deg);

float aim_speed_for_duty(const aim_model_t *m, float duty);
float aim_duty_for_speed(const aim_model_t *m, float speed);

// The functions below work in the vertical plane of the shot. `dist` is measured horizontally
// along the shot direction from the pan axis; the muzzle's sideways offset (if any) is off-plane.
//
// Height in {0} when the yadom is `dist` along, or -INFINITY if it lands well before.
// *t_out (optional) gets the time from the muzzle.
float aim_height_at(const aim_model_t *m, float tilt_deg, float speed, float dist, float *t_out);
// Where the yadom reaches floor_z: horizontal distance from the pan axis (as measured with a tape)
float aim_landing(const aim_model_t *m, float tilt_deg, float speed);
// Exit speed needed at a given tilt to pass through (dist, z). NAN if no speed up to 30 m/s does.
float aim_required_speed(const aim_model_t *m, float tilt_deg, float dist, float z);

// ---------------------------------------------------------------- calibration
// One test shot: fired at `duty` and `tilt` (kinematic sign), landed on the floor `dist` from
// the point under the pan axis.
typedef struct { float duty, tilt, dist; } aim_shot_t;

typedef struct {
    float rms;           // m, landing-distance error over all shots after the fit
    float max_err;       // m, worst single shot
    int iterations;
} aim_fit_report_t;

enum {
    AIM_FIT_OK = 0,
    AIM_FIT_TOO_FEW = -1,    // needs 6+ shots over 2+ duties and 2+ tilts
    AIM_FIT_BAD_DATA = -2,   // longer shots at lower duty: speed does not rise with duty
};

// Fits a, b, k, tilt0 to the shots (Levenberg-Marquardt, least squares on landing distance) and
// sets m->p plus m->duty_min / duty_max from the shots. m's geometry must already be right.
// `yield` (optional) is called once per iteration so a long fit does not starve other tasks.
int aim_fit(aim_model_t *m, const aim_shot_t *shots, int n, aim_fit_report_t *rep, void (*yield)(void));
