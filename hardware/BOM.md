# Rebuild BOM

> Working list in date order: later sections replace earlier ones. The drum, capstan, linear rods, bushings and slide springs
> are no longer used. The current parts are in `cad/v2/purchased.py`. "On hand" means we already had the part.

Parts for the rebuild. Most links are **search pages**: pick a seller
whose listing states the spec in the "Must state" column. Each named-model link is the product page the
spec was checked on. Buy the **spike** rows first. They are enough to run spikes 3.1-3.3.

## 2.1 Launcher

| Part | Choice | Qty | Must state | Link |
|---|---|---|---|---|
| Flywheel motor | **iFlight XING-E Pro 2207 1800KV** (bell Ø26.9, M5 prop shaft; drawing in `hardware/DIMENSIONS.md`) | 2 (+1 spare) | 1800 KV, 2-6S | [FPVTHAI](https://www.fpvthai.com/products/xing-e-pro-2207-1800kv-fpv-motor) |
| ESC | **SpeedyBee 4-in-1, on hand.** If it is a BLS (BLHeli_S), flash Bluejay at esc-configurator.com to get bidirectional DShot. A BL32 (BLHeli_32) has bidirectional DShot as shipped. Measure the real board for the CAD | 1 | - | on hand |
| Wheel | **Printed hub (PLA+/PETG, own printer) + TPU 95A tyre printed by Chalawan3D**, Ø45 over the tyre. The hub centres on the motor bell Ø26.9; the M5 prop nut only clamps axially; the tyre is keyed into the hub rim. Chosen 2026-12-18 over the Decathlon 80 mm skate wheel (cost, size) | 2 (+2 spare tyres) | TPU 95A | Chalawan3D (print service, as in water_level) |

ESC: the SpeedyBee 4-in-1 already on hand. It is one board with one power lead, and the shooter uses 2
of its 4 channels. With Bluejay (BLS board) the only speed feedback is eRPM over bidirectional DShot.
A BL32 board also sends serial telemetry. If bidirectional DShot receive on the ESP32-S3 RMT proves
hard on a BLS board, buy an AM32 4-in-1 such as the
[Flywoo GOKU G45M](https://www.getfpv.com/electronics/electronic-speed-controllers-esc/flywoo-goku-g45m-45a-3-6s-am32-4-in-1-esc-20x20.html),
which adds serial telemetry as a fallback.

**Check (task 2.1): wheel surface speed at 12 V**

| | Value |
|---|---|
| Wheel | Ø45 mm (printed hub + TPU 95A tyre) |
| Loaded speed, 1800 KV (XING-E Pro) × 12 V × 0.85 | 18,360 rpm |
| Surface speed | **43 m/s** |
| Needed: 25 m/s (22 m/s exit + slip) × 1.2 headroom | 30 m/s, at ≈ 12,700 rpm |

Result: passes with 40 % to spare. At 25 m/s the Ø45 wheel turns ≈ 10,600 rpm and stores ≈ 6 J. If spike 3.1
shows point-first flight, 11 m needs only ≈ 13.8 m/s at the surface (≈ 5,800 rpm). The tyre is printed, so
both tyres are the same CAD shape (no hand wrapping); tyre thickness is a layout parameter that the spike
tries in two values.

## 2.2 Feed, aiming, power, wiring

| Part | Choice | Qty | Must state | Link |
|---|---|---|---|---|
| Pusher solenoid | JF-0826B 12 V 2 A, 10 mm stroke, 20 N (Arduitronics AS00372). Chosen 2026-12-18 over the 20 mm LY1264A (5× the size, half the start force) and over the MG90S yoke (kept as fallback) | 1 | 12 V, 10 mm | [Arduitronics](https://www.arduitronics.com/product/4171) |
| Solenoid switch | logic-level N-MOSFET module (AO3400 or IRLZ44N), plus flyback diode SS34/1N5822 | 2 | Vgs(th) < 2.5 V | [Lazada: XY-GMOS MOSFET trigger module](https://www.lazada.co.th/products/xy-gmos-high-power-mos-trigger-switch-drive-mosfet-mos-fet-trigger-switch-drive-module-pwm-arduino-i4501625233.html) (dual AOD4184, logic-level; add the diode) |
| Drum indexer | MG90S (on hand) swinging a ratchet pawl; a spring detent holds the drum. Absolute servo, so no homing | 1 | metal gear | on hand |
| Pan/tilt motor | **NEMA17 pancake × 2, on hand** (pan on the cycloidal, tilt on the capstan, design D5). Check the label: 42 × 42 flange, ≤ 1.5 A per phase, 4 wires (6 also works, with the centre taps left unconnected). Measure the body and shaft length for the layout | 2 | - | on hand |
| Stepper driver | BIGTREETECH TMC2209 V1.3 (UART, StallGuard4) | 2 (+1 spare) | UART pin broken out | [Lazada: TMC2209 V1.2 ×2](https://www.lazada.co.th/products/tmc2209-v12-silent-stepstick-stepper-motor-driver-controller-upgrade-tmc2208-uart-for-skr-v13-mks-gen-l-3d-printer-2pcs-i1423922382.html) (check the PDN_UART pin is broken out) |
| Cycloidal ring pins (spike) | steel dowel pin Ø4 × 20, h6 | 1 pack (≥ 40) | h6 / m6 tolerance | [Shopee: dowel pin 4x20](https://shopee.co.th/search?keyword=dowel%20pin%204x20) |
| Cycloidal output pins (spike) | steel dowel pin Ø4 × 16 | 1 pack | h6 / m6 | [Shopee: dowel pin 4x16](https://shopee.co.th/search?keyword=dowel%20pin%204x16) |
| Eccentric + output bearings (spike, then pan) | thin-section 6806 (30 × 42 × 7, hollow bore), 6804 (20 × 32 × 7). Sizes are confirmed by the spike 3.2 coupon. Pan axis only since 2026-12-21 (tilt is a capstan) | 2 + 2 | 2RS | [Lazada: 6806 2RS](https://www.lazada.co.th/products/6806-rs-30-x-42-x-7-mm-6806-2rs-ball-bearing-2-1-i460780106.html), [Lazada: 6800-6812 2RS (pick 6804)](https://www.lazada.co.th/products/608-2rs-8-22-7-8x22x7-mm-l2280-2rs-i564290441.html) |
| Spike rig: arm pivot bearings | 624-2RS (4 × 13 × 5) | 2 | 2RS | [Zonemaker 624-2RS](https://www.zonemaker.com/product/3657) |
| Spike rig: squeeze spring | compression spring, OD ≤ 9, free length ≈ 25, k ≈ 2-4 N/mm (10-40 N in its travel); an assorted kit is fine | 1 kit | OD, k | find a Thai shop |
| Spike rig: fasteners | M4 × 20 bolt + nut (pivot), M4 × 30 + nut (spring screw), M3 × 10 + nut (stop), M3 × 12 (wedges, guide, rails), M3 × 6 button (wheel cap), M5 flanged nylock + washer (prop nut, usually with the motor), inserts M3×6×5 and M3×3×4 | per `cad/v2/` | ISO | shop stock |
| Homing switch | roller-lever microswitch (KW12-3 / V-156-1C25 class) | 2 (+2 spare) | roller lever | [Shopee: KW12-3 roller ×5](https://shopee.co.th/amp/SP-5Pcs-Set-Micro-Roller-Lever-Arm-Open-Close-Limit-Switch-KW12-3-PCB-Microswitch-SV-i.131625479.6602318914) |
| 12 V supply | **Mean Well LRS-150-12** 12 V 12.5 A, open frame 159 × 97 × 30 (AC terminals need a cover) | 1 | genuine Mean Well | [Shopee (Khon Kaen)](https://shopee.co.th/product/1680913954/51807462654) |
| 6 V buck (indexer) | MP1584 adjustable, 3 A, set to 6.0 V | 1 | 3 A | [Lazada: MP1584EN 3A adjustable](https://www.lazada.co.th/products/mp1584en-dc-dc-3a-adjustable-step-down-module-i1447868221.html) |
| 5 V buck (XIAO) | Mini560 fixed 5 V, 5 A | 1 | fixed 5 V | [Shopee: Mini560 5V](https://shopee.co.th/search?keyword=Mini560%205V) |
| Pan joint pair | silicone wire 18 AWG, red + black | 1 m each | silicone, fine strand | [Shopee: silicone wire 18AWG](https://shopee.co.th/search?keyword=silicone%20wire%2018awg) |
| Tilt hinge bundle (7 wires, ESC on the cradle) | 2 × 20 AWG (12 V, GND) + 5 × 24 AWG (DShot ×2, solenoid low side, 6 V, indexer signal) silicone | 1 m each | silicone | [Shopee: silicone wire 26AWG](https://shopee.co.th/search?keyword=silicone%20wire%2026awg) |

Why the indexer is a servo: an MG90S has its own position feedback, so the pawl always knows where it
is with no homing switch. The ratchet and detent hold the drum on the chamber. This closes design open
question "Indexer drive" (servo + ratchet, not Geneva, not a third stepper).

Why 12.5 A: see the peak current below (a 10 A minimum; no branded 12 V ≥ 10 A brick ships from Thailand, so the open-frame LRS-150-12).

## 2.3 Turret additions (2026-12-21, design D3/D5b/D6)

Sizes and the capstan calculations are in `hardware/DIMENSIONS.md`.

| Part | Choice | Qty | Must state | Link |
|---|---|---|---|---|
| Tilt capstan line | SUMO SOBA braided PE 7.0, Ø0.45, 36.2 kg (355 N) breaking load, 100 m. Line force ≈ 1.3 N in use, 20 N preload, 18× margin | 1 spool | Ø and breaking load per size | [Shopee (เชียงใหม่)](https://shopee.co.th/product/122439764/56118031755) |
| Capstan tension screw + anchors | M3 × 20 socket head + nut (tension), M3 × 6 + washer (anchor clamps), inserts M3×6×5 | 1 + 2 | ISO | shop stock |
| Tilt hinge bearings | 608-2RS (8 × 22 × 7), one each side of the cradle | 2 (+1 spare) | 2RS | [Zonemaker A275](https://www.zonemaker.com/product/473/608-2rs-8x22x7mm-deep-groove-ball-bearing-rubber-sealed-2) |
| Tilt hinge shaft | Ø8 × 100 hardened linear shaft, cut into two stubs | 1 | Ø8 hardened | [Zonemaker R009](https://www.zonemaker.com/product/2218/8-mm-linear-shaft-rod-shaft-%E0%B8%A2%E0%B8%B2%E0%B8%A7-100-mm) |
| AC inlet | AC-01: IEC C14 + rocker switch + 5×20 fuse drawer, 10 A 250 V, snap-in | 1 | C14, switch, fuse | [Zonemaker A422](https://www.zonemaker.com/product/2982) |
| Mains fuse | 5×20 ceramic 4 A 250 V (≥ 2 × the 1.7 A input at 230 VAC; LRS-150 datasheet) | 1 pack of 10 | 5×20, 250 V | [Shopee KABO (กรุงเทพฯ)](https://shopee.co.th/product/755103386/25838259523) |
| Mains cord | IEC C13 cord | 1 | C13 | on hand (any PC cord) |
| Mains wiring in the base | VSF 0.75-1 mm² 300/500 V, about 0.5 m; insulated female spades for the AC-01 tabs (4.8 or 6.3: measure); ring/fork for the Mean Well screw terminals | as needed | 300/500 V | local electrical shop |
| Mean Well terminal cover | printed, part of the base (D6); no purchase | - | - | CAD |

## Full CAD draft additions (2026-12-21, design D10)

| Part | Choice | Qty | Must state | Link |
|---|---|---|---|---|
| Pan main bearing | 6812-2RS, 60 × 78 × 10 | 1 | 2RS | [Lazada: 6800-6812 2RS (pick 6812)](https://www.lazada.co.th/products/608-2rs-8-22-7-8x22x7-mm-l2280-2rs-i564290441.html) |
| Dowel pins | Ø4 × 16 for both ring (16) and output (8) pins: 24 pcs; the Ø4 × 20 pack is no longer needed | 1 pack (≥ 30) | h6 / m6 | [Shopee: dowel pin 4x16](https://shopee.co.th/search?keyword=dowel%20pin%204x16) |
| Drum axle | M5 × 80 hex bolt + nylock | 1 | ISO 4014 | shop stock |
| Spare 6806 | now the right hinge bearing (hollow stub): order 3 × 6806 if a spare is wanted | +1 | 2RS | same listing as 6806 |

## Rev D2 cannon changes (2026-12-21, design D11)

Sizes in `cad/v2/purchased.py`. EST = pick the exact part at the shop, then update purchased.py.

| Part | Choice | Qty | Must state | Link |
|---|---|---|---|---|
| Linear rod | Ø6 hardened rod, cut to 60 mm | 2 | Ø6 h6 | [Shopee: linear shaft 6mm](https://shopee.co.th/search?keyword=linear%20shaft%206mm) |
| Linear bushing | LM6UU (6 × 12 × 19) | 2 | LM6UU | [Shopee: LM6UU](https://shopee.co.th/search?keyword=LM6UU) |
| Slide springs | compression, ID ≥ 6.5, OD ≤ 9.5, about 0.5 N/mm, free length about 42 (EST) | 2 (+spares) | k and free length | [Shopee: compression spring assortment](https://shopee.co.th/search?keyword=%E0%B8%AA%E0%B8%9B%E0%B8%A3%E0%B8%B4%E0%B8%87%E0%B8%94%E0%B8%B1%E0%B8%99) |
| Tilt reducer bearing set | same as pan: 6812 + 6806 + 2 × 6804 (ruling: one reducer size) | 1 set | 2RS | same listings as the pan set |
| Dowel pins | Ø4 × 16: 24 more for the tilt reducer (48 total) | 1 more pack | h6 / m6 | as above |
| Counterweight | steel round bar Ø30, cut 35 mm (0.19 kg), in the cascabel | 1 | — | Thai metal shop (เหล็กเพลาขาว Ø30) |
| Trunnion stub | Ø8 × 21 cut from the Ø8 × 100 shaft (already ordered) + 608 (on hand) | 1 | — | — |

No longer needed (drum and capstan gone): PE line + tension screw, MG90S indexer, M5 × 80 drum axle, 6 V buck (MP1584),
spare 6806.

## Peak current at the jack (task 4.3)

Conservative inputs. The steppers are taken at 1.5 A per phase, since their labels are not read yet. Each
wheel stores 5.9 J at 25 m/s (Ø45 printed wheel; the chosen 80 mm wheel stores ≈ 16 J, see the note below the table). The drive is 70 % efficient. Each wheel draws 1.0 A when running at speed.
The solenoid pulse is 2 A. Logic (XIAO + WiFi, ESC logic, MG90S stall through the 6 V buck) is 0.7 A.

| Case | 12 V current |
|---|---|
| A: wheels spin up in 1.0 s while both axes slew | 8.5 A |
| **B: wheels spin up in 1.5 s while both axes slew** | **7.6 A** |
| **C: firing: wheels at speed + recovery after the dip (0.1 s) + solenoid + axes holding at 50 %** | **8.0 A** |
| D: everything at once (spin-up + slew + solenoid) | 10.5 A, never allowed by firmware |

Rules the firmware keeps (tasks 8.1, 8.2 and the launcher's release gate): the wheels ramp up over at
least 1.5 s, the steppers hold at 50 % of run current, and the solenoid fires only when the wheels are at
speed and the axes have stopped. With those rules the worst real case is C at 8.0 A, so a 10 A adapter
keeps 20 % margin. An 8 A brick would run at its limit. Keep the bulk capacitor that ships with the 4-in-1
ESC on its power pads. The 5 V and 6 V bucks hold their outputs while the 12 V input stays above about
7 V, so a sag at the jack does not reach the logic rail.

## Spike shopping list (buy first)

2 × 2207 motors (ESC on hand), 1 × JF-0826B solenoid, 2 × MOSFET module + diodes, 1 × TMC2209 (steppers on hand), dowel pins, 2 × 6806 + 2 × 6804, 1 × Mean Well LRS-150-12; TPU tyres from Chalawan3D.
