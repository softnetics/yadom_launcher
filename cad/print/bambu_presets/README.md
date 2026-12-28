# Bambu Studio presets (A1 mini 0.4, eSUN PLA+)

Import both: File → Import → Import Configs…, then pick them in the Process and Filament lists.

- `Yadom 0.12 PLA+ @A1M` (from 0.12mm Fine): 3 walls Arachne, top/bottom 8/7 (~1 mm),
  gyroid 20 %, X-Y hole comp 0.1, elephant foot 0.15, arc fitting, avoid crossing walls,
  outer brim 5 mm, tree(auto) supports 2 mm off the walls, slow walls (outer 60, inner 150)
- `Yadom eSUN PLA+ @A1M` (from eSUN PLA+ @BBL A1M): 220 °C, bed 65 °C, fan 30-70 % off for
  the first 3 layers, max flow 12 mm³/s (stops the corner blobs). Retraction comes from the
  machine (0.8 mm @ 30, z-hop 0.4, wipe)

Per object: pusher_rod and pusher_crank at 100 % infill, launcher_frame 30 %, servo_mount 40 %.
