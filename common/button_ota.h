// Table button maintenance mode: new firmware over WiFi (both button/ and button_s3/ use this).
//
// Held 10 s, the button joins the office WiFi (the shooter's main/secrets.h list) for 5 minutes and
// takes an image on  POST /ota  with header  X-Tag: <SipHash-2-4 of the image, 16 hex>, made with
// the link key. Nothing without that tag is written. tools/button_ota.py does all of it.
// The bootloader rolls a new image back unless it reaches button_ota_confirm() once.
#pragma once

#include <stdint.h>

// Runs until 5 minutes pass with no request (then returns: go back to sleep) or a good image is
// in (then reboots into it). led(1)/led(0) shows the state: 2 Hz blink while joining WiFi, a blip
// every 2 s when ready, steady while an image comes in.
void button_ota_run(const uint8_t key[16], void (*led)(int on));

// Call once per boot, as soon as the firmware is known to start: keeps a fresh OTA image.
void button_ota_confirm(void);
