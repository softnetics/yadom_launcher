// Bidirectional DShot300 on one pin per ESC (RMT TX + RX). Decoding: dshot_core.h.
#pragma once

#include "dshot_core.h"
#include "driver/gpio.h"
#include "esp_err.h"

typedef struct dshot_esc *dshot_esc_t;

esp_err_t dshot_new(gpio_num_t pin, dshot_esc_t *out);
// Send one frame. Call at most once per ms; the reply is ready well before the next call.
esp_err_t dshot_send(dshot_esc_t e, uint16_t value, bool telemetry);
// Reply to the last frame sent.
dshot_reply_t dshot_reply(dshot_esc_t e, float *erpm);
