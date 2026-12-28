# Print set v1 (2026-11-10): the whole enclosure

Built from the working tree (5 mm LED; `button_case.py` → CLEAN). eSUN PLA+ on a
Bambu A1 mini with a 0.4 nozzle.
These files are frozen: rebuilds overwrite `cad/button/out/*.stl`, never this folder. The next print set
goes in a new `cad/print/button_v2_<date>/`.

Every STL is already turned the way it goes on the bed and dropped to z 0. Import it and don't rotate it.

The switch plate and cap are for the 6 × 6 × 4.6 tact switch in hand (round plunger Ø3.5, legs 3.5 long).
Its leg pitch is drawn at the standard 6.5 × 4.5: check that with calipers before printing the plate. Base
and lid don't depend on the switch.

## Files
| File | Qty | On the bed | Size (mm) | Support |
|---|---|---|---|---|
| base.stl | 1 | floor down | 60 × 59 × 21 | off |
| lid.stl | 1 | top down | 60 × 59 × 21 | off |
| cap.stl | 1 | top down | 45.5 × 45.5 × 17.5 | off |
| switch_plate.stl | 1 | ribs down | 31 × 20 × 7.5 | **on**: tree, build plate only |

All four fit on one plate, but print base + lid first (see above).

## Bambu Studio settings
Start from the shooter's presets in `cad/print/bambu_presets/`:
- Process: **Yadom 0.12 PLA+ @A1M** (0.12 mm layers, 3 walls, 8 top / 7 bottom layers, 20 % gyroid).
- Filament: **Yadom eSUN PLA+ @A1M** (220 °C nozzle, 65 °C textured plate).

Then change these per part. Right-click the part → **Add settings** (or select it and use the Object
tab), so each part keeps its own settings on a shared plate.

### base, lid and cap
| Tab → section | Setting | Value | Why |
|---|---|---|---|
| Support → Support | Enable support | **off** | The preset has it on. It would fill the lock channels, the LED hole and the insert holes (base), the lug paths (lid) and the tube (cap). |
| Others → Bed adhesion | Brim type | **No-brim** | Base and lid stand on a full 60 mm disc, the cap on its top face: plenty of grip. A brim around the lid would have to be cut off its outer edge. |
| Quality → Seam | Seam position | **Back** | Keeps the seam off the front (LED side) and off the flats. |

Everything else stays as in the preset.

### switch plate
| Tab → section | Setting | Value | Why |
|---|---|---|---|
| Support → Support | Enable support | **on** | The 1.5 mm plate stands 4 mm up on its ribs. Between the ribs it bridges, but the screw end and the switch end hang in the air. |
| Support → Support | Type | **tree(auto)** | Easy to snap off a small part. |
| Support → Support | On build plate only | **on** | Nothing should grow on the ribs or into the leg holes. |
| Support → Support | Threshold angle | 30° (default) | |
| Support → Advanced | Top Z distance | 0.2 mm | Comes off clean. The underside sits over the board and can be rough. |
| Others → Bed adhesion | Brim type | **Auto** (or outer brim 3 mm) | The plate touches the bed only with its ribs and the stop (~70 mm²). |
| Quality → Seam | Seam position | Back | |

After printing, snap off the support and push a 1.2 mm drill bit (or the switch leg) through the four leg
holes to clear any stray strands.

## Check after printing
- **base**
  - Insert holes Ø3.5: an M3×3×4 heat-set insert presses in with the iron at about 200 °C and sits flush.
  - USB slot 9.5 wide: the XIAO's USB-C drops in without forcing.
  - LED hole Ø5.2: a 5 mm LED pushes out from inside and its rim stops on the wall.
  - Lock channels: clean ceilings with no strings across them (the lid's lugs need the 0.3 clearance).
- **lid**: set it on the base at the one angle where the flats match. Push it down, turn it right 15°, let
  it drop and turn it back left. It should run freely and then refuse a straight pull and a twist alone. If
  a lug rubs, file its top (that face is the 1.9 mm overhang and may sag).
- **cap**: drops into the lid's tube from below and slides without catching. The cone stop holds it in.
- **switch plate**: sits flat on the base posts. M3×6 screws seat in the counterbores, and the switch
  body fits between the fences.
