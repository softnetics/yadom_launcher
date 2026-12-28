// Servo and flywheel PWM (LEDC)
#pragma once

void outputs_init(void);
void outputs_pan(float deg);
void outputs_tilt(float deg);
void outputs_push_deg(float deg);           // SG90 angle, 0..180
void outputs_motors(float a_pct, float b_pct);
