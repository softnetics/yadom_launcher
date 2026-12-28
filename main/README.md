# Yadom firmware (XIAO ESP32-S3, ESP-IDF)

> This firmware still drives the first hardware build (DC motors with PWM, hobby servos). The CAD pages it mentions
> (`cad/viewer.html`, `cad/pusher_calibrate.html`) belong to that build and are not in this repository.

| Pin | GPIO | Goes to |
|---|---|---|
| D2 | 3 | pan servo (RDS3225) |
| D3 | 4 | tilt servo (RDS3225) |
| D4 | 5 | pusher servo (MG90S) |
| D10 / D9 | 9 / 8 | motor driver IN1 low / IN2 PWM: flywheel + |
| D8 / D7 | 7 / 44 | motor driver IN3 low / IN4 PWM: flywheel − |
| D5 / D9 | 6 / 8 | eye displays SCK / MOSI (2x GC9A01, planned) |
| D6 / D7 | 43 / 44 | eye displays DC / RST |
| D0 / D1 | 1 / 2 | eye displays CS left / right |

Calibration constants are in `config.h` (servo trim and direction, pusher angles, TX power).

| File | What |
|---|---|
| `config.h` | wiring + calibration |
| `outputs.c` | servo / flywheel PWM (LEDC) |
| `launcher.c` | state, slew, fire sequence, failsafe |
| `net.c` | WiFi station + mDNS (`yadom.local`) |
| `web.c` | HTTP API + OTA upload |
| `main.c` | startup + 50 Hz control loop |

## Build / flash

Needs ESP-IDF v6.0 (tested with v6.0.2). `sdkconfig.defaults` sets the target (esp32s3), 8 MB flash, the octal PSRAM, the OTA partition table (`partitions.csv`) and the USB console.

WiFi credentials live in `main/secrets.h` (git-ignored). First time: `cp main/secrets.example.h main/secrets.h` and fill it in. List every 2.4 GHz network the shooter should use: after 3 failed connects it moves to the next one, round and round.

```bash
idf.py set-target esp32s3
```

```bash
idf.py build
```

USB (needed the first time, because it writes the OTA partition table):

```bash
idf.py -p COM5 flash monitor
```

OTA over WiFi:

```bash
curl -F firmware=@build/yadom_shooter.bin http://yadom.local/update
```

Terminal over WiFi (log + commands, `help` lists them):

```bash
python tools/net_term.py
```

## Viewer / API
- The ESP serves only the API (`/state`, `/set`, `/fire`, `/stop`, `/test`, `POST /update`). The UI is `cad/viewer.html` on the computer:

```bash
python3 -m http.server 8765 --directory cad
```

  Open http://localhost:8765/viewer.html. It connects to the last address automatically (default `yadom.local`); `yadom.local` works if mDNS resolves.
- After editing `cad/viewer_template.html`, run `cad/make_viewer.py`.

Safety: if no page talks to the ESP for 3 s, the flywheels stop on their own.

## Pusher calibration
Open `cad/pusher_calibrate.html` from the same server (http://localhost:8765/pusher_calibrate.html). It drives the SG90 directly through `GET /pusher?deg=N` (flywheels forced off, `/fire` refused), and **Save** stores the rest/fire angles in flash with `GET /pusher?rest=A&fire=B`. **Finish** (or `/stop`) hands the pusher back to normal control.

## Ballistic model
`aim.c` holds a 4-number model fitted to test shots (steady supply voltage assumed):

| Number | Meaning |
|---|---|
| `a`, `b` | exit speed `v = a · duty − b` |
| `k` | air drag, `dv/dt = −k·|v|·v` |
| `tilt0` | launch angle = servo tilt + `tilt0` |

For a target it picks the lowest exit speed that reaches it inside the tilt range (easiest to catch), then `duty = (v + b) / a`. It never goes outside the duty range that was benchmarked.

Calibration over HTTP (positions in metres in the world frame of `aim.h`: base bottom centre, y + = left; tilt shown nose up +):

1. `/config?height=0.70`: robot base height above the floor.
2. For each duty × tilt in the grid: `/cal/shoot?duty=70&tilt=20`, measure where it lands, then `/cal/shot?dist=2.31`.
3. `/cal/fit`: fits `a, b, k, tilt0`. `/cal` shows the model and each shot's miss.
4. `/aim?x=2&y=0.5&z=0.05` shows the solution; add `&fire=1` to shoot it.

The easy way to run the grid is `tools/benchmark.py`. It shows the duty and tilt of each shot, fires it, asks where it landed, and fits at the end:

```bash
python tools/benchmark.py --host yadom.local --height 0.70
```

## Table buttons
The button firmware is in `button/` (see `button/README.md`). Both sides need the same `common/link_secrets.h` (git-ignored; start from `common/link_secrets.example.h`).

When a button is pressed, the shooter checks, in order:
1. Signature valid.
2. Press counter is new (a repeat of the last one is answered again without firing).
3. Button is paired.
4. Table position is set.
5. Magazine has a round left.
6. The model can reach the table.
7. The shot is queued.

It then answers the button. Queued shots run one at a time: aim + spin up → settle → push → retract → wheels off.

| Endpoint | What it does |
|---|---|
| `/pair?on=1` | accept new buttons for 120 s (`on=0` closes) |
| `/targets` | paired buttons, table positions |
| `/target?mac=..&name=..&x=..&y=..&z=..` | set a button's table |
| `/target/delete?mac=..` | forget a button |
| `/ammo?reload=1` | magazine refilled (also the reload button in the viewer) |

Every push uses a round. When the magazine is empty, button presses are refused and the viewer shows a warning; the viewer's own fire still works. `/stop` also clears the button queue.

## Tests on the computer
`aim.c` and `common/yadom_link.c` have no ESP-IDF calls:

```bash
gcc -std=c11 -O2 -Wall -Wextra -I main test/aim_test.c main/aim.c -lm -o build/aim_test && build/aim_test
```

```bash
gcc -std=c11 -Wall -Wextra -I common test/link_test.c common/yadom_link.c -o build/link_test && build/link_test
```

## S3 notes
- D6 / D7 are GPIO43 / 44 = UART0 TX / RX (eye DC / RST), so the log console has to stay on USB-Serial-JTAG (`sdkconfig.defaults`).
- D2 = GPIO3 is a strap pin only when the JTAG-select eFuse is burnt; a servo input on it is fine.
- IN1 / IN3 of the motor driver are held low: the flywheels only ever spin one way.
- Use the external IPEX antenna.
- The Arduino version also had ArduinoOTA (network port in the Arduino IDE). There is no ESP-IDF equivalent; use `POST /update`.
