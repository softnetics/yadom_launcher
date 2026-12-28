#include "safety.h"
#include <math.h>

float safety_mass(float configured_kg)
{
    if (!(configured_kg > 0.0f)) return SAFETY_DEFAULT_MASS_KG;     // unset or NaN
    return configured_kg < SAFETY_MIN_MASS_KG ? SAFETY_MIN_MASS_KG : configured_kg;
}

float safety_max_speed(float configured_kg)
{
    return sqrtf(2.0f * SAFETY_MAX_ENERGY_J / safety_mass(configured_kg));
}

safety_result_t safety_check(float configured_kg, float exit_speed, float apex_floor_m, float range_m)
{
    if (isnan(exit_speed) || isnan(apex_floor_m) || isnan(range_m) || exit_speed < 0.0f || range_m < 0.0f)
        return SAFETY_BAD_INPUT;
    if (range_m > SAFETY_MAX_RANGE_M) return SAFETY_TOO_FAR;
    if (apex_floor_m > SAFETY_MAX_APEX_M) return SAFETY_TOO_HIGH;
    float m = safety_mass(configured_kg);
    if (0.5f * m * exit_speed * exit_speed > SAFETY_MAX_ENERGY_J) return SAFETY_TOO_HARD;
    return SAFETY_OK;
}

const char *safety_reason(safety_result_t r)
{
    switch (r) {
    case SAFETY_OK:        return "ok";
    case SAFETY_TOO_FAR:   return "beyond the range cap";
    case SAFETY_TOO_HIGH:  return "apex above the ceiling cap";
    case SAFETY_TOO_HARD:  return "above the energy cap";
    case SAFETY_BAD_INPUT: return "bad input";
    }
    return "?";
}
