# Office dashboard

A small local web page for the office. Its first section is the yadom shooter: the office floor
plan, the shooter on it, every table button as an icon you drag into place, and the presses as
they come in.

**This will grow into the company dashboard** (more sections beside the yadom one) and move out
of this repo when it does. Sections live in `sections/` (one module each) with their pages in
`static/`.

## Run it

Python 3.11, standard library only: nothing to install.

```bash
python dashboard/server.py --shooter http://<shooter IP>
```

Open `http://localhost:8080/` here, or `http://<this PC's IP>:8080/` from anyone on the same WiFi
(Windows may ask once to let Python through the firewall). The shooter's address is kept, so
later runs need no flag. `--shooter-mac aa:bb:..` finds the shooter by its WiFi MAC instead
(mDNS doesn't get through the office WiFi).

Without a shooter:

```bash
python dashboard/server.py --demo
```

runs against a built-in fake shooter (one unplaced button, a press every 20 s), with its data in
`dashboard/data-demo/`.

## Set up (ตั้งค่า page)

1. Upload the office plan (PNG, JPEG or WebP).
2. Scale: click two points a known distance apart, type the metres.
3. Pick the origin (0, 0). Re-picking it later keeps everything where it is on the plan.
4. Place the shooter: click where it stands, click the way it faces, type its base height above
   the floor.
5. The shooter's address (URL, or find it by MAC).

Then on the yadom page: "เปิดรับปุ่มใหม่" opens the shooter's pairing window for 2 minutes; hold the
new button 3 s and let go at the flash; it shows up under the map; drag it onto its desk and type
the desk height above the floor (0.75 m is filled in).

"เล็งตาม" (track): pick a button and start it; the shooter turns toward that button whenever it is
dragged or its x / y / height is typed, without pressing anything. Before the shooter is calibrated
it points along the line of sight (nose-down capped at 15°) and "ยิง" stays off; once it is
calibrated it holds the ballistic aim (`/aim`) and "ยิง" shoots at the button's current spot.

"กดปุ่มจริงแล้วเครื่องหันไปหาโต๊ะนั้น (ไม่ยิง)" (setting `press_point`, on by default): when the
shooter gets a real press it won't fire on (not calibrated, magazine empty, out of range), the
dashboard turns it toward that button's desk. Needs the dashboard running; about 1 s behind the
press. A press the shooter queues it fires itself, as before. To do later: bring firing back in
the dashboard once the shooter is calibrated.

## How it works

- The dashboard holds the truth (`data/dashboard.db`, SQLite; the plan image beside it) in office
  coordinates: metres from the origin, x to the right of the plan, y up it.
- Once a second it polls the shooter (`/targets`, `/presses`), and writes every change to the
  shooter in the shooter's own frame (x ahead, y left, z = desk - base). The shooter keeps that copy
  in flash and fires from it, so it works with the dashboard off.
- Track mode goes through `POST /api/yadom/aim {x, y, desk_h, fire}`: the server asks the shooter
  `/aim` (no fire) and turns the head with `/set?pan=&tilt=`; `notFitted` falls back to the line of
  sight (`geometry.sight_aim`).
- Buttons never talk to the dashboard: they press over ESP-NOW to the shooter, as before.
- The shooter needs firmware with `/presses` and `/target/fire` (2026-11-11 on); send it by OTA
  (`/update`) once the shooter runs.

## Tests

```bash
python -m unittest discover -s dashboard/tests
```

