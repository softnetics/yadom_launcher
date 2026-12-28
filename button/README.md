# Yadom table button (XIAO ESP32-C3 + LiPo)

One button per table. Press it and the shooter sends a yadom to that table.

## Wiring

| XIAO pin | GPIO | Goes to |
|---|---|---|
| D2 | 4 | push button to GND (also add a 100k pull-up to 3V3) |
| D10 | 10 | LED + 330 Ω to GND |
| BAT+ / BAT− | | small LiPo (charges over the XIAO's USB-C) |

The board sleeps between presses (about 44 µA). No battery sense: the 750 mAh cell (603040) lasts over a year per charge, so it is left out.

## XIAO ESP32-S3 stand-in (`button_s3/`)

Same firmware for a XIAO ESP32-S3 (no camera), until the C3 arrives. Same XIAO pads (D2 button, D10 LED), so the wiring is identical. Only the GPIO numbers and the deep-sleep wake differ. Build it from `button_s3/` (target esp32s3). **Any change to the button firmware goes into both `button/` and `button_s3/`.**

## Build / flash

The button must be built with the **same** `common/link_secrets.h` as the shooter. That file holds the key both sides sign messages with. It's git-ignored; copy it from the machine that built the shooter.

```bash
cd button
```

```bash
idf.py set-target esp32c3
```

```bash
idf.py -p COM7 flash
```

## Pairing

1. Open the shooter's pairing window for 2 minutes: `http://yadom.local/pair?on=1`
2. Hold the button. At 3 s the LED flashes once: let go. It flickers while it searches every WiFi channel.
3. A long 1.5 s light means paired. The button now shows up in `http://yadom.local/targets`.
4. Give it its table position: `http://yadom.local/target?mac=34:85:18:01:02:03&name=table3&x=2.1&y=0.4&z=-0.6`
   (metres in the world frame: from the bottom centre of the robot base, x ahead, y + left, z up;
   the shooter sits above the monitors, so a desk's z is negative).

## New firmware over WiFi (OTA)

Flash over USB once to get the OTA partition table (`partitions.csv`: two 1.75 MB app slots). After that:

1. Hold the button 10 s (past the 3 s pairing flash): a 1 s light, then 2 Hz blinking while it joins the
   office WiFi (the shooter's `main/secrets.h` list), then a short blip every 2 s: ready. It stays in OTA
   mode for 5 minutes after the last request, then goes back to sleep.
2. Build, then send it from the shooter repo:

```bash
python tools/button_ota.py button_s3
```

The tool finds the button by its MAC (`--mac`, or give `--ip`), shows its version, and uploads
`build/yadom_button.bin` tagged with the link key. The button writes nothing without the right tag,
checks the image is for its chip, reboots into it, blinks twice and sleeps. If the new firmware
doesn't start, the bootloader goes back to the old one.

## What the LED means

| LED | Meaning |
|---|---|
| dim light from the moment you press | sending: waiting for the shooter's answer |
| one long light | on its way (queued) |
| 3 quick | magazine empty: reload, then tap "reload" in the viewer |
| 2 quick | shooter not set up for this table (no position, or not calibrated) |
| 2 long | table out of range |
| 4 quick | queue full |
| short + long | button not paired: hold 3 s to pair |
| 6 very fast | no answer from the shooter (off, or out of radio range) |
| flash at 3 s while held | let go now to pair |
| 1 s light at 10 s, then 2 Hz blinking | OTA mode, joining WiFi |
| short blip every 2 s | OTA mode, ready for `tools/button_ota.py` |

## How it stays safe

- **Signed messages:** each message carries a SipHash-2-4 tag made with the shared key, so other devices can't fake a press.
- **No replays:** each press has a counter that only goes up, and the shooter acts only on a higher one. A retry repeats the same counter, so it gets the same answer without firing twice.
- **OTA:** only after someone holds the button 10 s, and only images tagged with the link key.
- **Channel changes:** if the router moves to a new channel, the button searches all channels and remembers where it found the shooter.
