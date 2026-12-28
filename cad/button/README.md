# Desk button enclosure

The printed case of the wireless desk button. The firmware is in `button/` (XIAO ESP32-C3) and `button_s3/` (S3 stand-in).

**Status:** concept, not printed. USB-C overhang, antenna, battery and switch measured (switch leg pitch still to confirm).

## What's inside

A 60 mm × 36.4 mm cylinder. The presser sees USB-C on the right wall and the LED on the front wall.

| Part | Printed | Notes |
|---|---|---|
| base | yes | cup: battery on the floor, XIAO upside down (pins up), USB-C flush in a U slot open at the top, LED hole, 2 posts with M3×3×4 heat-set inserts, 2 mm lip with the three twist-lock paths |
| switch plate | yes | 1.5 mm plate, thick only where the screw heads sink in, 2 ribs underneath, a stop for the board's back edge, fences either side of the switch |
| lid | yes | skirt, top plate, guide tube for the cap; the antenna sits on its inner wall; 3 twist-lock lugs inside the skirt |
| cap | yes | slides in the guide tube; a plunger presses the switch |

Bought parts:

| Part | Spec |
|---|---|
| Board | Seeed XIAO ESP32-S3 with headers soldered (stand-in), later XIAO ESP32-C3 |
| Battery | LiPo 1 cell 603040, 750 mAh, with protection board (42 mm long overall) |
| Switch | 6 × 6 mm tact switch, 4.6 mm tall, round plunger Ø3.5, legs 3.5 long on 6.5 × 4.5 ("ES 50" under it) |
| Antenna | the XIAO's flexible 2.4 GHz antenna, 38 × 18 mm (S3 kit, measured), U.FL |
| LED | 5 mm (8 mm tall with its rim), with a 330 Ω resistor; its dome stands 4.4 mm out of the front wall |
| Screws | 2× M3×6 ISO 7380 button head |
| Inserts | 2× M3×3×4 heat-set |
| Tape | double-sided foam tape, ~2 mm, under the board's shield can |

## Assembly

1. Press the M3×3×4 inserts into the two posts. Push the LED out through its hole from inside (rim against the wall) before the battery goes in.
2. Put the battery on the floor. Flip the XIAO upside down (pins up) and lower it in so the USB-C drops into the U slot onto its cradle; the shield can rests on the foam tape on the battery.
3. Solder the wires onto the pin tips and cover them with heat-shrink: switch to D2 and GND, LED through 330 Ω to D10 and GND. Don't trim the pins.
4. Put the switch on the plate (legs through the holes, bent flat underneath), then put the plate on the posts and drive the two M3×6 screws in.
5. Stick the antenna to the lid's inner wall on the left, where the base lip has a gap, and plug it into the U.FL under the board.
6. Drop the cap into the lid from below. Unplug the USB cable, then close the lid: set it on lined up with the base (the flats match; it only goes down at that one angle), push it down, turn it right (clockwise from above) 15°, let it drop, turn it back left 15°. It is locked: a pull or a twist alone won't open it.
7. To open: turn right, lift, turn left, lift off.

## Printing

| Part | On the bed | Support |
|---|---|---|
| base | floor down | none (the lock channels are 13 mm bridges, the lip's underside is a 45° chamfer) |
| lid | top down | none (the lug tops are a 1.9 mm overhang, inside the 0.3 mm channel clearance) |
| cap | top down | none (its stop is a 45° cone) |
| switch plate | ribs down | tree, build plate only: the plate's two ends hang beyond the ribs (no flat side either way up) |

Ready-to-print STLs (already oriented) and Bambu Studio settings per part are in `cad/print/button_v1_2026-11-10/`. Check on the first print that the lid runs its lock path freely.

## Build the CAD

```bash
python cad/button/button_case.py
```

It runs the wall checks, writes the STLs to `cad/button/out/` and checks that no two parts overlap (it must print `button: CLEAN`).
