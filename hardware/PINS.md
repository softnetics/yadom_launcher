# Rebuild pin map: XIAO ESP32-S3

> Partly out of date. The drum indexer (D2) and its 6 V supply are gone: rounds now drop from a gravity hopper, so D2 is
> free. The boards sit in the fixed base, not on the pan stage; `HARNESS.md` has the current wire runs.

13 signals. The XIAO has 11 edge pins plus 4 JTAG pads on the underside (GPIO39-42), which work as plain
GPIO because the S3 debugs over its built-in USB-Serial/JTAG. All 13 fit, with 2 spare.

| Pin | GPIO | Signal | Peripheral | Notes |
|---|---|---|---|---|
| D0 | 1 | DShot wheel + | RMT TX + RX on one pin | 10 k pull-up to 3V3 (bidirectional DShot); push-pull for our frame, open-drain while the ESC answers (`main/dshot_rmt.c`) |
| D1 | 2 | DShot wheel - | RMT TX + RX on one pin | as D0 |
| D2 | 3 | Drum indexer servo (MG90S) | LEDC | GPIO3 is a strap pin only if the JTAG-select eFuse is burnt (it is not). The first build used it for a servo too |
| D3 | 4 | Solenoid MOSFET gate | GPIO | 10 k pull-down on the gate: off through boot and reset |
| D4 | 5 | Pan STEP | GPTimer ISR (or RMT TX) | |
| D5 | 6 | Pan DIR | GPIO | |
| D8 | 7 | Tilt STEP | GPTimer ISR (or RMT TX) | |
| D9 | 8 | Tilt DIR | GPIO | |
| D6 | 43 | TMC2209 UART TX | UART1 | 1 k series resistor into the shared PDN_UART line. The ROM boot log on U0TXD is CRC-rejected by the drivers |
| D7 | 44 | TMC2209 UART RX | UART1 | on the shared PDN_UART line; pan driver address 0, tilt address 1 (MS1/MS2 straps) |
| D10 | 9 | 12 V sense | ADC1_CH8 | 100 k / 10 k divider (12 V -> 1.09 V); logs sag for the power spec |
| pad MTCK | 39 | Pan home switch | GPIO in, pull-up | switch to GND (NO), outside the working range |
| pad MTDO | 40 | Tilt home switch | GPIO in, pull-up | as above |
| pad MTDI | 41 | TMC2209 EN (both) | GPIO out | active low, 10 k pull-up: drivers off until firmware enables them |
| pad MTMS | 42 | spare | | |

**Strap check:** the ESP32-S3 strap pins are GPIO0, 3, 45 and 46. Only GPIO3 is used. It is an output
to a servo, and with the JTAG-select eFuse not burnt it does not affect boot. GPIO33-37 (octal PSRAM)
and GPIO19/20 (USB) are not used.

**Peripheral budget:** the RMT has 4 TX + 4 RX channels. Bidirectional DShot takes 2 TX + 2 RX. STEP
runs from a GPTimer ISR, or from the 2 spare RMT TX channels if the ISR jitters. LEDC drives the
servo, and UART1 drives the TMC bus.

**Where it sits:** everything is on the pan stage (design D6). Pins D0, D1, D2 and D3 leave through the
tilt joint (DShot ×2, indexer, solenoid gate). With 12 V, GND and 6 V that makes 7 conductors at the
tilt joint (spec limit 8). Only 12 V and GND cross the pan joint.
