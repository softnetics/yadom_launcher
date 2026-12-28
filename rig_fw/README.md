# Test rig firmware (print set v46, spikes 3.1 and 3.3)

XIAO ESP32-S3, controlled over USB serial. **Builds and passes the host tests; not run on hardware yet (2026-12-23).**

## Wiring

| From | To | Note |
|---|---|---|
| XIAO D0 (GPIO1) | ESC signal, motor of wheel A | no resistor: the chip's own pull-up is on |
| XIAO D1 (GPIO2) | ESC signal, motor of wheel B | no resistor: the chip's own pull-up is on |
| XIAO D3 (GPIO4) | MOSFET module input | no resistor: plug in USB before the 24 V, so the pin is driven first |
| XIAO GND | ESC signal GND and MOSFET module GND | common ground; keep the signal wires short |
| 24 V supply | ESC power pads, MOSFET module power in | ESC label must say 3-6S; trim the supply to 24.0 V, never above 25.2; fit the capacitor that ships with the ESC on its pads |
| MOSFET module out | solenoid, **24 V version** (AS00373) | our rig has no flyback diode; **fit one across the solenoid if you build this**. If the module fails it stays on and the solenoid heats, so switch the 24 V off after a session |
| XIAO USB | PC | power and console; do not connect the ESC's 5 V; never 24 V to the XIAO |

The ESC must answer bidirectional DShot: a BLHeli_S ("BLS") board needs Bluejay (esc-configurator.com, through a flight
controller), "brake on stop" left off; a BLHeli_32 or AM32 board has it. `status` shows whether it answers.

**Supply voltage:** `SUPPLY_V` in `main/main.c` (24). The speed loop scales with it and never gives a motor more than 12 V worth of throttle
(50 % on 24 V), so torque and peak power stay as designed. Change it if another supply is used.

## Build and flash

From `rig_fw/` in the ESP-IDF shell: `idf.py build`, then `idf.py -p COMx flash monitor` with the port of the rig's own XIAO.

## Try it without hardware

`python tools/rig_sim.py` runs the compiled `rig_fw.bin`, unchanged, on an emulated ESP32-S3 (Espressif QEMU) on this PC, with simulated ESCs,
motors and solenoid. Type the commands below as in the monitor; `!power on` switches the 24 V on, `!load` puts a round in, `!mute a` and `!stuck a` make faults.
`--build` compiles (ESP-IDF shell), `--test` checks every command and fault (about 10 min; it runs about 12 times slower than real time).
Not covered: the RMT driver, signal quality, wiring and the real motor, so the first run below still applies in full.

## First run (no yadom, tyres off)

0. Mains off and unplugged: set the supply's 115/230 V switch, if it has one, to **230**. Wire L, N and earth, close the terminal cover. Then,
   with nothing on the output, measure 24.0 V and the polarity before connecting the ESC.
1. USB only: `status`. "NO ANSWER" is right without 24 V; "PIN FAULT" means a short on the signal wire.
2. 24 V on: `status` must say `ESC ok` on both, good replies above 95 %.
3. `kick`: the nut end moves out and returns. Change the pulse with `pulse N`.
4. `rpm 2000`, `spin a`, then `spin b`. If D0 turns wheel B, swap the two signal wires.
5. The tyre surfaces must both move toward the front at the nip. Turn a wheel round with `dir a 1` (or `b`, `0`) and start again
   after it has stopped. It is not kept after a reset: put the right pair into `.dir` in `main.c`.
6. Fit the hubs and tyres, stand to the side, `spin` at 2000, then in steps up to the shot speed.

`Enter` on an empty line stops everything.

## Shots

`rpm N`, load one round on the rail, hands away, `fire`. It spins up (1.5 s), waits until both wheels are within ±2 % for 0.1 s,
pushes once, and reports the dip of each wheel. `trace` prints the last shot at 1 ms steps. Wheels stop after 10 s without a shot.
Under 3 % dip on either wheel is reported as NO SHOT.

The tyre surface speed is capped at 15.8 m/s (6710 rpm), so a 12 g round stays under the 1.5 J cap. Apex and range are **not**
checked here: the firmware does not know the rig's angle. Keep the landing area clear.

## Code

`main/dshot_core.c` (frames, eRPM), `main/dshot_rmt.c` (pin driver), `main/flywheel_core.c` (speed loop, ready gate, dip, faults) are in the
repo's `main/` for the turret to reuse. Host tests: `test/dshot_test.c`, `test/flywheel_test.c`.
