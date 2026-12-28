// Shot safety envelope. Pure C: tested by test/safety_test.c.
// Spec: openspec/changes/rebuild-bldc-shooter/specs/safety-envelope.
//
// Every shot, whatever its source, passes safety_check() before the feed is asked to fire. The caps
// are compile-time constants: nothing here can be changed over the network.
//
// Mass: the configured round mass, or SAFETY_DEFAULT_MASS_KG when unset (<= 0). A configured mass
// below SAFETY_MIN_MASS_KG is raised to it, so a too-low setting cannot unlock a higher speed.
#pragma once

#define SAFETY_MAX_ENERGY_J     1.5f
#define SAFETY_MAX_APEX_M       2.5f    // trajectory apex above the floor
#define SAFETY_MAX_RANGE_M      12.0f   // horizontal distance shooter -> target
#define SAFETY_DEFAULT_MASS_KG  0.012f  // heaviest design round
#define SAFETY_MIN_MASS_KG      0.008f  // lightest design round

typedef enum {
    SAFETY_OK = 0,
    SAFETY_TOO_FAR,     // range cap
    SAFETY_TOO_HIGH,    // apex cap
    SAFETY_TOO_HARD,    // energy cap
    SAFETY_BAD_INPUT,   // NaN, negative speed or range
} safety_result_t;

// The mass the energy cap uses for a configured mass (kg; <= 0 = unset).
float safety_mass(float configured_kg);
// Fastest exit speed (m/s) the energy cap allows for a configured mass.
float safety_max_speed(float configured_kg);
// exit_speed m/s, apex_floor_m = predicted apex height above the floor, range_m = horizontal range.
safety_result_t safety_check(float configured_kg, float exit_speed, float apex_floor_m, float range_m);
const char *safety_reason(safety_result_t r);
