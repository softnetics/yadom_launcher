# Part dimensions for the rebuild CAD (updated 2026-12-21)

Every number the master layout (`cad/layout.py`) takes for a bought or on-hand part: **every row of
`hardware/BOM.md` has a row here**. `cad/v2/purchased.py` is the only place the CAD types these numbers.
Status says how far to trust each value:

- **std**: an ISO/standard size, exact
- **sheet**: from the maker's datasheet or drawing
- **listing**: from a reseller listing only; sizes vary between sellers
- **derived**: computed here from other rows (formula given)
- **measure**: not published anywhere found, or a part on hand. Measure with vernier calipers before the CAD
  depends on it

Every **sheet**/**listing** value is checked against the real part on arrival (task 3.x).

## Launcher and feed (on the cradle)

| Part | Dimensions | Status | Source |
|---|---|---|---|
| Round (yadom) | Ø15.7 narrowest to Ø17 widest, length 65, mass 8 g (design 8-12 g) | measured | measured by the user (memory `flywheel-widths`, 2026-12-18 weighing) |
| Flywheel motor iFlight XING-E Pro 2207 1800KV | **drawing:** bell Ø26.9 ±0.05; base face to bell top 19.6 ±0.2; bell (rotating part) 13.9 long; **prop shaft M5, 13.5 from the bell top to the tip, thread 9 long, Ø3.5 × 1 tip**; base 4 × M3 (drawing: on Ø16; spec text: "16×16 mm"); 4 mm steel hollow shaft, M3 shaft screw, 9×4×4 bearings; 33.8 g; leads 150 mm 20 AWG | sheet + drawing | drawing image in the [FPVTHAI page](https://www.fpvthai.com/products/xing-e-pro-2207-1800kv-fpv-motor) description |
| ↳ base holes | the drawing puts the 4 × M3 on a Ø16 circle (11.3 square), the spec text says 16×16 mm square. The two differ | measure | measure the hole pitch before the motor block is drawn |
| ↳ base Ø, screw depth | base Ø28.5 ("Motor Dimension 28.5x19.7mm"); leads 3 × 20 AWG leave the base side at its bottom, between two mounting holes (shop photo). Usable thread depth in the base holes not stated: the rig screws go in 3 mm | sheet + photo; depth: measure | FPVTHAI spec list and photo; `purchased.py` `MOTOR["base_d"]` |
| Flywheel hub + TPU 95A tyre | Ø45 over the tyre; hub bore centres on the bell Ø26.9; printed, so its sizes live in `cad/v2/wheel.py` | derived (CAD) | `cad/v2/wheel.py`, print set `cad/print/v30_2026-12-18/` |
| M5 flanged nylock + washer (prop nut) | ISO 7040 M5: AF 8, height 5.0; washer 1.0 thick | std | ships with the motor; `purchased.py` `M5` |
| ESC SpeedyBee 4-in-1 (on hand, rides the cradle) | mount 20×20 or 30.5×30.5 (M2/M3) by model | measure | read the model off the board; measure board size, hole pitch, height with the capacitor, lead exit side |
| Solenoid JF-0826B (10 mm) | maker 乐清市机法电气 (Yueqing Jifa), label: 12 VDC 2 A, stroke 10 mm, 20 N. Frame ≈ 26 × 25 × 22, coil 19 × 17, plunger Ø7.4 (one seller: Ø7), overall length ≈ 57 (one seller: 55), mounting holes Ø2.5; push end has a cross-hole, the rear end a nut | listing (sellers agree within ±1 mm) | [Arduitronics photo](https://www.arduitronics.com/product/4171), [ifuturetech](https://ifuturetech.org/product/jf-0826b-dc-12v-20n-10mm-stroke-push-pull-type-dc-solenoid-electromagnet), [Amazon CA](https://www.amazon.ca/JF-0826B-Stroke-Solenoid-Electromagnet-Magnet/dp/B0DGTH2HKN); measure hole positions |
| MG90S drum indexer (on hand) | body 22.8 × 12.2, case 22.7 tall, ear span 32.2, ears 2.5 thick at 12.26 from the bottom, horn hub end 35.0 from the bottom, spline 6.0 from one end | measured (old build) | `cad/pusher.py` (v1-final) |
| Spring-arm pivot bearing 624-2RS | 4 × 13 × 5 | std | ISO 15; [Zonemaker 624-2RS](https://www.zonemaker.com/product/3657); `purchased.py` `BEARING_624` |
| Squeeze spring (cut from a 400 mm coil) | wire Ø1.0, OD 8, cut to 25 free length; k ≈ 2.9 N/mm, 10-40 N over its travel | listing + derived | [Shopee coil](https://shopee.co.th/product/95927976/24613406924); k from the order list's calculation, check on arrival |

## Aiming

| Part | Dimensions | Status | Source |
|---|---|---|---|
| Teco DSH40EX24A2K51003 ×2 (on hand; pan and tilt) | measured 2026-12-22: block 40 × 40 × 25, round boss 2.5 thick (Ø22 per maker drawing), shaft Ø5 × 20.5 (from the block or the boss: CAD takes both) with a D-flat over the last 6 mm, no rear shaft; 4 leads out of the rear, at the connector white, red, blue, yellow; M3 holes on 31, 4.5 deep | measured + maker | maker datasheet DSH40: 1.8°, 1.0 A, 0.118 N·m holding, 5.0 Ω, 6.2 mH, 13 g·cm², 145 g; **coil pairs: measure (≈5 Ω per pair)** |
| Pan cycloidal bearing 6804-2RS (KMB) | 20 × 32 × 7 | std | ISO 15; [KMB listing](https://shopee.co.th/product/1025445189/24263232626) |
| Pan cycloidal bearing 6806-2RS (KMB) | 30 × 42 × 7 | std | ISO 15; same listing |
| Pan main bearing 6812-2RS (draft D10) | 60 × 78 × 10; inner-ring shoulder Ø64.5, outer-ring bore Ø73 (typical, used for the shoulders) | std (shoulders typical) | ISO 15; `purchased.py` `BEARING_6812` |
| Drum axle M5 × 80 hex bolt | Ø5 × 80 | std | ISO 4014; `purchased.py` `M5_AXLE` |
| Dowel pin M4×20 / M4×16 (LESTPRO) | Ø4 × 20, Ø4 × 16 | std (Ø tolerance not stated) | [LESTPRO](https://shopee.co.th/product/175793292/41405848362); measure Ø with a micrometer, design the bores for the measured Ø |
| Tilt hinge bearing 608-2RS (Zonemaker A275) | 8 × 22 × 7 | std | ISO 15; [Zonemaker](https://www.zonemaker.com/product/473/608-2rs-8x22x7mm-deep-groove-ball-bearing-rubber-sealed-2) (the page text also says "608zz": check the seals on arrival) |
| Tilt hinge shaft Ø8 × 100 (Zonemaker R009) | Ø8, length 100, hardened chrome-plated, roundness < 0.01; cut into two stub shafts | listing (tolerance class not stated) | [Zonemaker](https://www.zonemaker.com/product/2218/8-mm-linear-shaft-rod-shaft-%E0%B8%A2%E0%B8%B2%E0%B8%A7-100-mm); measure Ø before sizing the cradle bores |
| Capstan line SUMO SOBA PE 7.0 | Ø0.45, breaking load 36.2 kg (355 N), 100 m spool | listing | [Shopee (เชียงใหม่)](https://shopee.co.th/product/122439764/56118031755), seller's size table |
| ↳ capstan ratio | sleeve Ø8 + arc R60, taken at the line centre: (60 + 0.225) / (4 + 0.225) = **14.25:1**; 1.8° / 16 microsteps / 14.25 = **0.0079° per microstep**; 180°/s at the output = 428 rpm at the motor | derived | design D5b; the sleeve and arc are printed, their sizes live in `cad/layout.py` |
| ↳ line load | cradle ≈ 0.6 kg (guess, sum of the cradle rows ≈ 0.35 kg + printed parts), radius of gyration 50 mm (guess): I = 0.0015 kg·m². Accelerating to 180°/s in 0.1 s: 0.047 N·m; a 5 mm centre-of-mass offset: 0.029 N·m. Line force = 0.076 / 0.0602 = **1.3 N**. Preload 20 N keeps both sides taut; 355 / 20 = 18× safety | derived | assumptions marked "guess"; task 6.2 replaces them with CAD mass properties |
| ↳ recoil rule | the largest momentum under the 1.5 J cap is √(2 × 0.012 × 1.5) = 0.19 N·s. Each mm between the muzzle line and the hinge axis kicks the cradle by 0.19 × 0.001 / 0.0015 = 7.2°/s. **The layout puts the muzzle line through the hinge axis.** | derived | feeds `cad/layout.py` (task 5.1) |
| Line anchor + tension screw | M3 × 20 socket head + M3 nut (tension), M3 × 6 + M3 washer (anchor clamps), inserts M3×6×5 | std | rows "Fasteners" below |
| Homing micro switch, roller lever (Arduitronics AG00505) | sub-miniature roller lever (photo: Omron SS-5GL style, 3 tab terminals, 2 mounting holes). Omron SS family body 19.8 × 6.4 × 10.2 | std family (clone) | [photo](https://www.arduitronics.com/product/3649), [Omron SS family](https://www.tme.eu/html/EN/microswitch-snap-action-ss-omron-electronic-components/ramka_12679_EN_pelny.html); measure hole Ø/pitch and trip height |

## Power (fixed base and pan stage)

| Part | Dimensions | Status | Source |
|---|---|---|---|
| Mean Well LRS-150-12 | **case 159 × 97 × 30 (±1)**, 0.42 kg. **Bottom face:** 2 × M3, screw in ≤ 3.0 mm, at 24 and 102 from the terminal end, 32 from one long edge. **Long side face:** 3 × M3, screw in ≤ 5 mm, one at 22 from the terminal end (15 up from the base), two at 139 from the terminal end, 18 apart vertically. Terminal strip on the short end: 7 screw terminals at 9.5 pitch (1 AC/L, 2 AC/N, 3 FG, 4-5 −V, 6-7 +V), then the LED and the voltage trimmer SVR1. Input 1.7 A at 230 VAC, cold-start inrush 60 A, leakage < 0.75 mA | sheet | [LRS-150-SPEC.PDF](https://www.meanwell.com/Upload/PDF/LRS-150/LRS-150-SPEC.PDF) p. 2 and the mechanical drawing p. 4 (Case No. 241A); the side-hole heights are read off the drawing, check on arrival |
| AC inlet AC-01 (Zonemaker A422, Chenghui) | IEC 320 C14 with rocker switch and 5×20 fuse drawer, 10 A 250 V, 7 tab terminals, snap-in clips (photos), 23 g. Panel cut-out, body size and tab width not stated | measure | [Zonemaker](https://www.zonemaker.com/product/2982); measure cut-out W × H, panel thickness the clips take, depth behind the panel, tab width (4.8 or 6.3) |
| Fuse 5×20 ceramic 4 A 250 V | 5 × 20 | std | IEC 60127 size; [Shopee KABO (กรุงเทพฯ)](https://shopee.co.th/product/755103386/25838259523). Rating: ≥ 2 × 1.7 A input = 3.4 A, next value 4 A. The seller does not say fast or slow blow; if one blows on the 60 A cold-start pulse, use 5 A (same pack) |
| Mains cord IEC C13 | plug end only; length as needed | std | any PC/monitor cord on hand |
| Mains wiring inside the base | VSF/H05V-K 0.75-1 mm² (300/500 V), insulated female spade terminals sized to the AC-01 tabs | std | local electrical shop; tab width from the AC-01 measurement |
| 6 V buck MP1584EN (Arduitronics AG00192) | photo: 4R7 inductor, SS34 diode, 6 corner pads (IN+/-, OUT+/-), trimmer; typical board ≈ 22 × 17 × 4 | listing photo | [photo](https://www.arduitronics.com/product/1157); measure |
| 5 V buck SY8205 5 A (Cybertice P0299) | not stated | measure | Cybertice page gives no size |
| MOSFET module AA258 (XY-MOS type) | dual AOD4184 (photo), input 3.3-20 V, load DC 5-36 V; 2 screw terminal pairs (OUT, DC); 4 corner holes; typical XY-MOS board ≈ 34 × 17 | sheet (wiring diagram) + typical size | [O.R. photos](https://www.ortech-online.com/product/1590); measure board and holes |
| Diode SS34 | SMA / DO-214AC: 4.3 × 2.6 × 2.1 | std | JEDEC DO-214AC |

## Control and wiring

| Part | Dimensions | Status | Source |
|---|---|---|---|
| XIAO ESP32-S3 (on hand) | 21 × 17.8 PCB; castellated 2.54 mm pads; USB-C on one short side; JTAG pads (GPIO39-42) underneath | sheet | [Seeed wiki](https://wiki.seeedstudio.com/xiao_esp32s3_getting_started) |
| TMC2209 StepStick (BIGTREETECH) | 15.24 × 20.32 PCB (0.6 × 0.8 in); 2 × 8 pins at 2.54 pitch, rows 12.7 apart; heatsink on top (height measure) | std (StepStick format) | Pololu StepStick footprint; BTT page gave no drawing |
| Silicone wire 18 AWG (pan pair) | copper 0.82 mm²; outside Ø not stated | std (AWG) + measure | [Shopee (ระยอง)](https://shopee.co.th/product/2276019/9814623299); measure OD to size the hollow pan bore (2 conductors) |
| Silicone wire 20 AWG + 24 AWG (tilt hinge, 7 wires) | 20 AWG: 12 V, GND; 24 AWG: DShot ×2, solenoid low side, 6 V, indexer signal. Outside Ø not stated | std (AWG) + measure | same shop; measure OD to size the hinge clamps |

## Fasteners and inserts (shared feature set)

| Part | Dimensions | Status | Source |
|---|---|---|---|
| M3 socket head (ISO 4762) | head Ø5.5 × 3; clearance hole Ø3.4, counterbore Ø6.2 | std | `purchased.py` `M3` |
| M3 hex nut (ISO 4032) | AF 5.5 × 2.4 | std | `purchased.py` `M3` |
| M4 bolt + nut (ISO 4762 / 4032) | clearance Ø4.4; nut AF 7 × 3.2 | std | `purchased.py` `M4` |
| Heat-set insert M3 × 6 × 5 | hole Ø4.0 × 6.0 deep (Ø4.4 for OD 5 is still untried) | project standard | memory `cad-standard-parts`; `purchased.py` `INSERT_M3x6x5` |
| Heat-set insert M3 × 3 × 4 | hole Ø4.0 × 3.5 deep | project standard | `purchased.py` `INSERT_M3x3x4` |

## Dropped

| Part | Why |
|---|---|
| ~~Solenoid LY1264A (20 mm)~~ 2026-12-18 | 64 × 38 × 32 body, 10 N start force; JF-0826B chosen |
| ~~Second cycloidal pin/bearing set~~ 2026-12-21 | tilt is a capstan (design D5b) |

## Measure list (when the parts are in hand)

1. **NEMA17 pancakes (now):** body length, shaft length beyond the boss, D-flat depth, label model, current and holding torque
2. **SpeedyBee ESC (now):** model on the board, board size, hole pitch and size, height with capacitor
3. **XING-E Pro 2207:** base hole pitch (Ø16 circle or 16×16 square), thread depth in the base holes (rig uses 3 mm), check M5 × 9 thread and 13.5 shaft length
4. **Dowel pins and the Ø8 shaft:** Ø (micrometer) of 5 dowels of each length, and of the shaft
5. **Solenoid:** frame/body, plunger Ø and its rest/out positions, mounting holes, plunger end (thread?)
6. **Micro switch:** mounting holes Ø and pitch, lever length, trip height
7. **Buck/MOSFET modules:** board size, hole positions, tallest part
8. **AC-01 inlet:** panel cut-out, clip panel thickness, depth behind the panel, tab width
9. **Mean Well:** side-hole heights (drawing read ±1)
10. **Silicone wire:** outside Ø of 18, 20 and 24 AWG
