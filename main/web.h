// HTTP API (the UI is cad/viewer.html on the computer) + OTA upload
//   GET / or /state                    -> {"pan":..,"tilt":..,"push":..,"motor":..,"firing":..}
//   GET /set?pan=&tilt=&push=&motor=   any subset; degrees, push 0..1, motor 0..100 (%)
//   GET /fire                          spin up if needed, push one round, retract
//   GET /stop                          motors off, pusher home
//   GET /test?ch=a|b&pct=60&ms=2000    spin one flywheel briefly (wiring check)
//   GET /pusher?deg=|release=1|rest=&fire=   pusher calibration (see web.c)
//   GET /config?height=                robot base above the floor (m)
//   GET /cal                           model + benchmark shots (JSON)
//   GET /cal/shoot?duty=&tilt=[&pan=]  one benchmark shot
//   GET /cal/shot?dist=[&duty=&tilt=]  record where it landed (m from the pan axis)
//   GET /cal/undo | /cal/clear | /cal/fit
//   GET /aim?x=&y=&z=[&fire=1]         solve a target (world frame, m, y + = left), optionally shoot it
//   GET /targets                       paired buttons + table positions, pairing window
//   GET /target?mac=&name=&x=&y=&z=    set a button's table (world frame, m, y + = left)
//   Angles in and out: pan + = left, tilt + = nose up (flipped from the internal right-hand sign)
//   GET /target/delete?mac=
//   GET /pair?on=1[&secs=120] | on=0   pairing window for new buttons
//   GET /ammo?reload=1[&n=5]           magazine refilled
//   POST /update                       OTA: curl -F firmware=@build/yadom_shooter.bin http://yadom.local/update
//                                      (multipart, or the raw .bin as the request body)
#pragma once

void web_start(void);
