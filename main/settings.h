// Values tuned at runtime and kept in flash (NVS)
#pragma once

#include <stdbool.h>
#include "aim.h"

typedef struct {
    float push_rest_deg;   // SG90 angle with the carriage fully back
    float push_fire_deg;   // SG90 angle with the carriage fully forward
    float base_h;          // m, robot base (world origin) above the floor where benchmark shots land
    bool model_valid;      // a, b, k, tilt0 fitted for this base_h
    aim_params_t model;
    float duty_min, duty_max;   // % range the model was fitted on
    float fit_rms, fit_max;     // m, landing error of that fit
    int ammo;                   // rounds left in the magazine
} settings_t;

#define SETTINGS_MAX_SHOTS 120

// One copy in RAM, owned here. Several tasks change different fields, so a change is a locked
// edit:  settings_t *s = settings_edit(); s->ammo = 3; settings_commit();
void settings_init(void);                  // NVS init + load (defaults from config.h); call first
settings_t settings_get(void);             // a copy
settings_t *settings_edit(void);           // locks; change fields, then settings_commit()
bool settings_commit(void);                // writes flash and unlocks

int settings_load_shots(aim_shot_t *shots, int max);   // benchmark shots; returns the count
bool settings_save_shots(const aim_shot_t *shots, int n);
