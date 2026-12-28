// Ballistic calibration + aiming on top of aim.c: shooter height, benchmark shots, the fitted
// model (all kept in flash), and target -> shot.
// Called from the web server task only, so no locking.
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include "aim.h"

void ballistic_init(void);                       // after settings_init()

bool ballistic_set_height(float base_h);         // m, robot base above the floor; un-fits the model
int ballistic_add_shot(float duty, float tilt, float dist);   // returns the shot count, -1 if full/bad
int ballistic_undo(void);                        // drops the last shot, returns the count
void ballistic_clear(void);

// Benchmark shot at a fixed duty and tilt. Remembered, so ballistic_add_shot() can take NAN for
// duty / tilt right after it and only needs the measured distance.
bool ballistic_bench_shot(float duty, float tilt, float pan);

int ballistic_fit(aim_fit_report_t *rep);        // AIM_FIT_* (aim.h); saves the model when OK

// false when the model is not fitted yet
bool ballistic_solve(aim_target_t t, aim_solution_t *out);

// tilt values in the JSON are shown nose-up +
// {"height":..,"fitted":..,"a":..,"b":..,"k":..,"tilt0":..,"dutyMin":..,"dutyMax":..,
//  "rms":..,"maxErr":..,"shots":[[duty,tilt,dist,err],..]}  err = model miss in m (null if unfitted)
int ballistic_json(char *buf, size_t len);
