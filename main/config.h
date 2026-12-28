// Yadom launcher -- calibration and wiring. Everything you tune lives here.
#pragma once

#include "driver/gpio.h"
#include "esp_wifi_types.h"

// ---------------------------------------------------------------- wiring
// Seeed XIAO ESP32-S3 (no camera) pad -> GPIO
//   D2  GPIO3   pan servo     (RDS3225, base). GPIO3 is a strap pin only if the JTAG eFuse is set.
//   D3  GPIO4   tilt servo    (RDS3225, neck)
//   D4  GPIO5   pusher servo  (MG90S, Scotch yoke)
//   D10 GPIO9   IN1  held low (motor driver ch A -> flywheel +)
//   D9  GPIO8   IN2  PWM, ch A (shares the pad with LCD MOSI)
//   D8  GPIO7   IN3  held low (motor driver ch B -> flywheel -)
//   D7  GPIO44  IN4  PWM, ch B (shares the pad with LCD RST)
//                    PWM on IN2 / IN4 is what launches the round with the motor leads as wired
//                    (measured). The wheels only spin one way.
//   Eye displays, 2x GC9A01 240x240 on one SPI bus. D9 and D7 stay with IN2 / IN4 until the
//   motor leads are swapped, PWM moves back to IN1 / IN3 and IN2 / IN4 go to GND:
//   D5  GPIO6   SCK
//   D9  GPIO8   MOSI
//   D6  GPIO43  DC   (UART0 TX: the boot ROM wiggles it with both CS high, harmless)
//   D0  GPIO1   CS left eye
//   D1  GPIO2   CS right eye
//   D7  GPIO44  RST  both displays (UART0 RX, so the console stays on USB-Serial-JTAG)
#define PIN_PAN   GPIO_NUM_3
#define PIN_TILT  GPIO_NUM_4
#define PIN_PUSH  GPIO_NUM_5
#define PIN_IN1   GPIO_NUM_9
#define PIN_IN2   GPIO_NUM_8
#define PIN_IN3   GPIO_NUM_7
#define PIN_IN4   GPIO_NUM_44
#define PIN_LCD_SCK   GPIO_NUM_6
#define PIN_LCD_MOSI  GPIO_NUM_8
#define PIN_LCD_DC    GPIO_NUM_43
#define PIN_LCD_CS_L  GPIO_NUM_1
#define PIN_LCD_CS_R  GPIO_NUM_2
#define PIN_LCD_RST   GPIO_NUM_44

// Flywheel tach: one SS49E (linear hall, 3V3, OUT -> an ADC1 pad) per wheel over its magnets
// (SOUTH pole toward the sensor). GPIO_NUM_NC leaves that wheel off. D5 GPIO6 (ADC1) stays free
// for the 5 V sense.
#define TACH_ON       0             // 1 starts the tach on the pins below; 0 leaves it off (sensors not fitted yet)
#define PIN_TACH_A    GPIO_NUM_1    // D0, flywheel + (motor ch A)
#define PIN_TACH_B    GPIO_NUM_2    // D1, flywheel - (motor ch B)

// ---------------------------------------------------------------- network
#define HOSTNAME "yadom"
#define CONSOLE_PORT 23           // terminal over WiFi (console.c, tools/net_term.py)
// XIAO boards drop packets at full TX power (supply ripple); lower is usually more reliable.
// Units of 0.25 dBm: 60 = 15 dBm.
#define WIFI_TX_POWER_QDBM 60
#define WIFI_TRIES_PER_NETWORK 3  // failed connects before moving to the next network in secrets.h

// ---------------------------------------------------------------- pan / tilt
// RDS3225: 500..2500 us spans RDS_SPAN_DEG (270 for the 270-deg version, 180 for the 180-deg one)
#define RDS_SPAN_DEG    270.0f
#define PAN_CENTER_US   1500      // trim so 0 deg = straight / level
#define TILT_CENTER_US  1500
#define PAN_DIR         1         // flip to -1 if it turns the wrong way
#define TILT_DIR        -1        // measured on the assembled head
#define PAN_MIN         -90.0f
#define PAN_MAX          90.0f
#define TILT_MIN        -45.0f    // SPEC: tilt range +-45 (CAD clears -52 / +50)
#define TILT_MAX         45.0f
#define PAN_RATE        150.0f    // deg/s slew, keeps the heavy head gentle
#define TILT_RATE       120.0f

// ---------------------------------------------------------------- pusher
// MG90S: 500..2500 us = 180 deg.
// 96 deg swing centred on the servo's middle. The crank goes on at rest (cad/SPEC.md assembly 9).
// Move both together to trim the crank's spline tooth: 1 deg = 0.126 mm at the rod near rest.
// A pair saved from cad/pusher_calibrate.html in flash overrides these.
#define PUSH_REST_DEG   44.0f     // carriage fully back (measured on the 180-deg MG90S: rest -> fire turns CCW from the shaft end)
#define PUSH_FIRE_DEG  140.0f     // carriage fully forward
#define PUSH_MIN_SWING_DEG 5.0f   // refuse to save a rest/fire pair closer than this
#define MAG_SIZE        5         // rounds in a full magazine

// ---------------------------------------------------------------- flywheels
// PWM on IN2 / IN4; IN1 / IN3 are held low
#define MOTOR_PWM_HZ    5000
#define MOTOR_RAMP      250.0f    // %/s soft start (100 didn't stop the 80 % brown-out: that one is the steady load)
#define FIRE_SPEED      100.0f    // % used by /fire when the wheels are off
#define SPINUP_MS       300       // /fire: wait after the ramp reaches the target, for the wheels to catch up
#define PUSH_SLEW_MS    10        // rest -> fire travel time; 10 = one tick, the servo runs at full speed (600 didn't stop the brown-outs)
#define PUSH_TRAVEL_MS  (PUSH_SLEW_MS > 160 ? PUSH_SLEW_MS : 160)   // MG90S needs ~160 ms for the 96 deg stroke
#define PUSH_MS         (PUSH_TRAVEL_MS + 100)   // travel + 100 ms held at full stroke

// ---------------------------------------------------------------- flywheel tach (tach.c)
// ADC1 continuous, 12 dB (0..~3.1 V). The rate is shared by the wheels in use: 80 kHz = 40 kHz
// each with two. A magnet pass at r 14 mm lasts ~6 % of a turn: 25 000 rpm -> ~0.14 ms, ~6 samples.
#define TACH_SAMPLE_HZ    80000
#define TACH_MAGNETS      2         // per wheel, 180 deg apart
#define TACH_MV_PER_COUNT 0.76f     // 12 dB, 12 bit (approximate: thresholds only)
#define TACH_HI_MV        300       // above the resting level: a magnet arrives (bench peak ~+880 at contact)
#define TACH_LO_MV        150       // back below: it has passed
#define TACH_TIMEOUT_MS   250       // no pulse this long -> 0 rpm (lowest reading ~120 rpm)
#define RETRACT_MS      (PUSH_TRAVEL_MS + 150)   // travel + time for the next round to settle
#define SETTLE_MS       1500      // aimed shot: extra wait once the ramp is done, for the wheels to reach speed
#define FAILSAFE_MS     3000      // wheels stop if no page has talked to us for this long

#define CONTROL_PERIOD_MS 20      // 50 Hz control tick

// ---------------------------------------------------------------- kinematic chain (aim.c)
// Frames: see aim.h. {0} = bottom centre of the robot base, x front, y left, z up. Metres.
// Values from the CAD (cad/pan_stage.py, cad/launcher_frame.py); measure the real robot and correct.
// Pan joint {1}: pan axis, turntable top. The base ring is centred on the pan spline (the servo
// body sits off-centre in its cradle), so x/y are 0. Turntable bolted to the horn, shimmed at
// assembly to float mid-gap between the base bumps: 60.5 mm from the base bottom.
#define AIM_PAN_X       0.0f
#define AIM_PAN_Y       0.0f
#define AIM_PAN_Z       0.0605f
// Tilt joint {2} from {1}: tilt servo on the turntable plinth (5 mm), spline 10 mm from the top of
// its 40 mm body -> 35 mm up. The spline is centred in the 20 mm body width, so no x/y offset.
#define AIM_TILT_X      0.0f
#define AIM_TILT_Y      0.0f
#define AIM_TILT_Z      0.035f
// Muzzle {E} from {2} at home: the line through the two wheel centres (most contact with the
// yadom), launcher_frame.py tilt_x = -33.5, tilt_z = -44.0 -> 33.5 mm ahead, 44 mm up.
#define AIM_MUZZLE_X    0.0335f
#define AIM_MUZZLE_Y    -0.0015f  // launcher 1.5 mm toward the spline side: measured arm spread, idler foot holes moved in
#define AIM_MUZZLE_Z    0.044f
#define AIM_BASE_H      0.0f      // m, robot base above the floor (benchmark landing). Set over HTTP
