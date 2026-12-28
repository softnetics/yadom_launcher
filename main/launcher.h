// Launcher state: pan/tilt slew, pusher, flywheel ramp, fire sequence, failsafe.
// All functions are thread-safe (the web server and the control loop run in different tasks).
#pragma once

#include <stdbool.h>
#include <stddef.h>

void launcher_init(void);
void launcher_tick(float dt);                // call at CONTROL_PERIOD_MS

void launcher_heartbeat(void);               // any API call counts as contact (failsafe)
// pass NAN to leave a value unchanged; degrees, push 0..1, motor 0..100 (%)
void launcher_set(float pan, float tilt, float push, float motor);
void launcher_fire(void);                    // spin up if needed, push one round, retract
// Aimed shot: aim + spin to `duty`, wait until both have settled (+ SETTLE_MS), push, retract,
// wheels off. false if busy (another shot, calibration or a wheel test).
bool launcher_shoot(float pan, float tilt, float duty);
bool launcher_busy(void);                    // a shot, calibration or wheel test is running

// Ammo: every push uses a round. Empty does not block the viewer or /cal/shoot (warning only);
// button presses check it first.
int launcher_ammo(void);
int launcher_rounds_free(void);              // ammo minus a shot that is running but has not pushed yet
void launcher_reload(int rounds);            // after refilling the magazine
void launcher_stop(void);                    // motors off, pusher home
void launcher_test(char ch, float pct, int ms);  // spin one flywheel ('a' or 'b') briefly
void launcher_all_stop(void);                // immediate: nothing moving (before OTA)

// pusher calibration (cad/pusher_calibrate.html). While a raw angle is active the wheels are
// forced off and /fire and /test are refused; /set?push=, /stop or release go back to normal.
void launcher_pusher_raw(float deg);         // drive the SG90 to an angle, 0..180
void launcher_pusher_release(void);
bool launcher_pusher_save(float rest, float fire);   // false if out of range or swing too small

// {"pan":..,"tilt":..,"push":..,"motor":..,"motorTarget":..,"firing":..,"rssi":..,
//  "pushDeg":..,"pushRaw":..,"pushRest":..,"pushFire":..,"ammo":..,"magazine":..,"queue":..}
int launcher_state_json(char *buf, size_t len, int rssi);
