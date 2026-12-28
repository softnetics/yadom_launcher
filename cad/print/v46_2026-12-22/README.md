# Print set v46 (2026-12-22): base designed from a load simulation

**Changed in place on 2026-12-23 (user's request, before anything was printed):** only deck and stands.
- Deck: one rounded rectangle 174 x 129 (no arms or notches), free rib ends cut at 45°, no plastic printed in the air any more. Same ribs, same holes.
- Stands: now a left and a right one (`_L`, `_R`), with a 30 x 22 x 6 mm flange outside the front foot. **Clamp both flanges to the table**, front of the rig
  at the table's edge: the recoil pushes back and lifts the front.
- Simulated again (2.0 mm bricks, skew 20°, 15° stand): gap opens 0.53 mm, lowest natural frequency 167 Hz. Sliced: 14.05 h, 343 g (plate 2 +26 min, plate 3 +18 min).
- The table and `stress_v45_v46.png` below show the shape before this change.

Replaces v45, which must not be printed: its flat 6 mm deck bends like a hinge between the saddles. New: **deck, stands, rail, cradle**; the
**feed deck is gone** (deck reaches back under the solenoid). Saddle and carrier: same shape, 4 walls / 20 % instead of 5 / 40 %.
Strap, hub, cap, bell coupon, insert coupon and tyres are the same shapes as v45. Do not mix v45 and v46 decks, stands, rails or cradles.
Source `cad/v2/rig_v46.py`, project `make_3mf.py`, simulation `tools/rig_fea.py`.

| Simulated, skew 20°, 15° stand | v45 | v46 |
|---|---|---|
| Gap opens at the full 41 N squeeze | 1.59 mm | 0.62-0.67 mm |
| Solenoid mount moves at 40 N | 8.2 mm | 0.43-0.46 mm |
| Lowest natural frequency (wheels reach 112 Hz, shots 83-112) | 35 Hz | 141-142 Hz |
| Highest stress in the deck | 23 MPa | 7 MPa |
| Highest stress anywhere (one brick, carrier, skew 25°) | - | 7.6 MPa |
| Print, 5 plates | 15.2 h, 359 g | **13.3 h, 320 g** |

Map: `stress_v45_v46.png`. Model limits: linear, 1.5 mm bricks, PLA+ E 1973 MPa from the eSUN data sheet, solenoid mass estimated at 100 g, cross ribs
modelled 1.5 and 2.0 mm (really 1.7; the ranges above). Skew 0 and 25° give a gap within 0.02 mm of 20°. It has not been compared with a printed part. Beam test of the solver: 5-8 % too stiff.

- Deck: 3 mm plate, **top face down on the bed**, ribs up: cross ribs 1.7 mm, two long ribs 3 mm, 22 high.
- Rig parts print the outer wall at 120 mm/s instead of 60 (looks do not matter); hub and bell coupon stay at 40. The insert coupon also runs at 120, so it
  tests the same holes.
- `bambu_A1mini/rig_v46.3mf` slices without errors in the Bambu Studio CLI; insert holes measured in the 3mf, no support inside them. **Not printed yet.**
- CAD audit CLEAN at 0/15/20/25° (15° stand) and 20° (30° stand). `rig_viewer.html`: open in a browser (needs internet).

## Order
1. Plate 1. `bell_fit_coupon`: pick the bore for the motor bell. `rig46_insert_coupon`: press in the inserts, then run a screw through.
   Holes: 1 notch Ø4.2, 2 notches Ø4.4, 3 notches Ø4.6 (M3×6×5); no notch Ø3.5 (M3×3×4); 8 and 4 deep like the parts. The parts use **Ø4.4** and **Ø3.5**. If another
   hole wins, change it in `rig_v46.py` and rebuild before plates 2-5.
2. Plates 2-5.

`pla_rig/rig46_stand_30_L.stl` and `_R.stl` are the optional 30° stands (flat side on the bed, flange up), not in the 3mf.

## Fasteners (whole rig)

| Joint | Screw | Qty | Goes into |
|---|---|---|---|
| Saddle to deck, from below | M3×8 | 8 | insert M3×6×5 in the saddle foot |
| Breech rail to deck, from below | M3×8 | 2 | insert M3×6×5 |
| Solenoid cradle to deck, from below | M3×8 | 4 | insert M3×6×5 |
| Deck to stands, from the top | M3×8 | 4 | insert M3×6×5, square to the slope |
| Motor to carrier | M3×8 | 8 | motor thread, 3 mm: do not use longer |
| Solenoid strap | M3×10 | 4 | insert M3×6×5 in the cradle |
| Skew clamp, inner cheek | M3×10 | 4 | M3 nut held in the cheek's channel |
| Skew clamp, outer cheek | M3×10 + washer | 4 | insert M3×6×5 in the carrier |
| Hub cap | M3×6 | 6 | insert M3×3×4 in the hub |

Totals: M3×8 26, M3×10 12, M3×6 6, M3 nut 4, M3 washer 4, insert M3×6×5 26 (+3 for the coupon), insert M3×3×4 6 (+1),
dowel Ø4×16 2, the motors' own M5 nuts.

## Assembly notes
- Solenoid: **nut end toward the yadom, spring end to the back, the face the leads come out of UP**; leads up through the strap's
  opening, then back over the strap.
- All inserts go in first. Clean the dowel holes with a Ø4 drill.
- Skew clamp, per wheel: put the 2 inner M3×10 into the carrier **before** the carrier goes into the saddle, and 2 nuts in the cheek's
  channel. Set the dowel, tighten the inner screws from outside through the small slot (long 2.5 mm hex key, about 60 mm reach),
  then the 2 outer screws with washers.
- To change the skew: loosen the 4 screws one turn, move the dowel, tighten. Nothing comes off.
- Tyre DR on wheel B, DL on wheel A, keyed face up. Check the gap with a Ø13.5 drill shank.
