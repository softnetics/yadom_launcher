// Two flywheels: speed ramp, PI loop, ready gate, shot detection, faults. Pure C: test/flywheel_test.c.
// Spec: openspec/changes/rebuild-bldc-shooter/specs/launcher.
//
// Call fw_step() every FW_DT with each wheel's measured rpm; it sets u[] (throttle 0..1). A fault cuts
// the throttle and stays until fw_set_target(). Dip = largest fall below the speed just before the push,
// as a fraction of it.
#pragma once

#include <stdbool.h>

#define FW_DT           0.001f      // s
#define FW_MIN_RPM      2000.0f     // slower than this the ESC does not run smoothly
#define FW_RAMP_S       1.5f        // 0 -> target (supply power budget)
#define FW_FULL_V_RPM  21600.0f    // most voltage a motor ever gets, as no-load rpm (1800 KV x 12 V), on any supply
#define FW_START_RPM    1300.0f     // least voltage while running, same measure: the ESC needs it to start the motor
#define FW_TOL          0.02f       // ready: both wheels inside +-2 % ...
#define FW_READY_S      0.1f        // ... for this long
#define FW_LATE_S       3.0f        // out of tolerance this long after the ramp = fault
#define FW_BLIND_S      0.1f        // no valid speed reading this long = fault
#define FW_STALL_S      1.0f        // still not turning this long after the start = fault
#define FW_WINDOW_S     0.3f        // a round must pass within this time of the push
#define FW_DIP_MIN      0.03f       // both wheels must fall this much for a round to count

typedef enum { FW_OFF, FW_SPINUP, FW_READY, FW_FAULT } fw_state_t;
typedef enum { FW_OK, FW_LATE, FW_BLIND, FW_STALL, FW_OVERSPEED } fw_fault_t;
typedef enum { FW_SHOT_IDLE, FW_SHOT_OPEN, FW_SHOT_SEEN, FW_SHOT_MISSED } fw_shot_t;

typedef struct { bool valid; float rpm; } fw_meas_t;

typedef struct {
    bool on;
    float u, rpm, i;                // throttle, filtered speed, integral
    float last[3];                  // median of 3: one corrupt reading must not reach the loop
    int seen;
    float blind_s, over_s, base, before, dip, dip_s;
} fw_wheel_t;

typedef struct {
    fw_state_t state;
    fw_fault_t fault;
    int fault_wheel;
    float full_rpm;                 // no-load rpm at full throttle: KV x supply
    float u_min, u_max;             // throttle limits that give the voltages above on this supply
    float target, sp;               // rpm asked for, ramped set point
    float run_s, in_s, out_s;
    fw_shot_t shot;
    float shot_s;
    fw_wheel_t w[2];
} fw_t;

void fw_init(fw_t *f, float full_rpm);
void fw_set_target(fw_t *f, float rpm, bool a, bool b);     // rpm 0 = stop; clears a fault
void fw_step(fw_t *f, const fw_meas_t m[2]);
bool fw_shot_begin(fw_t *f);        // call when the pusher fires; false unless READY with both wheels
const char *fw_fault_name(fw_fault_t e);
