# Yadom Launcher

An office desk toy. Press a wireless button at your desk and it tosses a *yadom* (ยาดม, a Thai menthol inhaler in a small
plastic tube, about Ø17 × 65 mm) onto your desk.

ของเล่นตั้งโต๊ะในออฟฟิศ: กดปุ่มไร้สายที่โต๊ะ แล้วเครื่องจะโยนยาดมมาลงบนโต๊ะให้

**Status: work in progress.** The machine is being rebuilt with brushless motors. The new parts have not been printed or
run on hardware yet; see [Status](#status).

![Wiring of the test rig](hardware/rig_wiring.svg)

## How it works

1. A desk button sends a signed message over ESP-NOW.
2. The launcher checks the signature, finds that desk's position and works out the pan, tilt and speed.
3. Two flywheels spin up. When both hold their speed, a solenoid pushes one yadom between them.
4. The dip in wheel speed confirms that it left.

Steps 1-2 run in the current firmware. Steps 3-4 run in the test rig firmware and are still to be merged into the main one.

## Status

| Part | State |
|---|---|
| `main/` launcher firmware | Aiming, button queue, HTTP API and OTA. **Still drives the first build** (PWM motors, servos) |
| `main/*_core.c`, `main/safety.c` | New control logic for the rebuild; host tests pass; not yet used by `main/` |
| `main/dshot_rmt.c` | Bidirectional DShot300 driver; not yet tried with a real ESC |
| `rig_fw/` test rig firmware | Builds and has an emulator; not yet run on hardware |
| `cad/v2/` CAD, rev D4 | Modelled and checked for collisions; not printed. The hopper is still too tall |
| `cad/print/v46_2026-12-22/` test rig | Ready to print; not printed yet |
| `button/`, `button_s3/`, `dashboard/` | From the first build, still current |
| `cad/button/` button enclosure | Modelled and checked; not printed yet |

Known gaps:

- `main/feed_core.c` still has the index step of an earlier drum feed. The CAD now uses a gravity hopper.
- `hardware/PINS.md` and parts of `hardware/BOM.md` still describe that drum.
- Insert holes in `cad/v2/` are Ø4.0 for the M3×6×5 inserts and need Ø4.4. Do not print the full machine from it yet.
- The speed loop has only been tuned against a motor model.
- Nothing in `main/` calls `main/safety.c` yet, so the limits below are not enforced by the main firmware.

## Repository layout

| Path | Contents |
|---|---|
| `main/` | Launcher firmware (XIAO ESP32-S3, ESP-IDF) |
| `rig_fw/` | Bench test rig firmware, controlled over USB |
| `button/`, `button_s3/` | Desk button firmware for the XIAO ESP32-C3 and S3 |
| `button_s3_ledtest/` | Small LED test for the S3 button |
| `common/` | Radio protocol shared by the launcher and the buttons |
| `dashboard/` | Local web dashboard: floor plan, buttons, press log (Python standard library) |
| `cad/v2/` | Parametric CAD in Python (build123d) |
| `cad/button/` | Enclosure of the desk button |
| `cad/print/` | Print files of the test rig and the button, Bambu Studio presets |
| `hardware/` | Parts list, dimensions, pin map, harness and wiring |
| `tools/` | Emulator, calibration and simulation scripts |
| `test/` | Tests that run on a PC |
| `docs/spikes/` | Simulation results |
| `.claude/skills/cad-bench/` | CAD helper library the models import (MIT, own licence file) |

## Getting started

Try the dashboard with no hardware (Python 3.11), then open <http://localhost:8080>:

```bash
python dashboard/server.py --demo
```

Build the launcher firmware (ESP-IDF v6.0). First create the two private files, which git ignores, and fill them in:

```bash
cp main/secrets.example.h main/secrets.h
cp common/link_secrets.example.h common/link_secrets.h
idf.py set-target esp32s3
idf.py build
```

The launcher and every button need the same `link_secrets.h`.

Read [`rig_fw/README.md`](rig_fw/README.md) before powering the test rig: it has the wiring and the first-run steps.

The CAD needs Python with `build123d`:

```bash
python cad/v2/assembly.py
```

## Tests

```bash
mkdir -p build
gcc -std=c11 -O2 -I main test/aim_test.c main/aim.c -lm -o build/aim_test && build/aim_test
gcc -std=c11 -I common test/link_test.c common/yadom_link.c -o build/link_test && build/link_test
gcc -std=c11 -I main test/feed_test.c main/feed_core.c -o build/feed_test && build/feed_test
gcc -std=c11 -I main test/safety_test.c main/safety.c -lm -o build/safety_test && build/safety_test
gcc -std=c11 -I main test/dshot_test.c main/dshot_core.c -lm -o build/dshot_test && build/dshot_test
gcc -std=c11 -D_USE_MATH_DEFINES -I main test/flywheel_test.c main/flywheel_core.c -lm -o build/flywheel_test && build/flywheel_test
python -m unittest discover -s dashboard/tests
```

## Safety

- It tosses onto a desk surface. Never point it at people or animals, and keep the landing area clear.
- Design limits: 1.5 J, 2.5 m peak height and 12 m range.
- The HTTP API, the wireless update and the dashboard have **no login**. Use them only on a network you trust, never open to
  the internet.
- The power supply runs on mains voltage. Cover its terminals and unplug it before touching the wiring.

## More documentation

Codes such as "design D11" or "task 6.11" in comments point to our internal design log. The text around them stands on its own.

- [Launcher firmware](main/README.md)
- [Desk button](button/README.md)
- [Desk button enclosure](cad/button/README.md)
- [Dashboard](dashboard/README.md)
- [Test rig firmware](rig_fw/README.md)
- [CAD specification](cad/v2/SPEC.md)
- [Test rig print set](cad/print/v46_2026-12-22/README.md)
- [Parts list](hardware/BOM.md)

## Rights

All rights reserved. This repository is public for viewing only: no licence is given to copy, modify, build or redistribute
it. `.claude/skills/cad-bench/` is third-party code under its own MIT licence.
