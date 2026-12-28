// Yadom launcher -- Seeed XIAO ESP32-C3, ESP-IDF
//
// config.h    wiring + calibration constants
// settings.c  values kept in flash (pusher angles, height, model, shots)
// outputs.c   servo / flywheel PWM (LEDC)
// launcher.c  state, slew, fire sequence, failsafe, pusher calibration
// aim.c       ballistic model: target -> pan / tilt / duty, and its fit (pure math)
// ballistic.c shooter height, benchmark shots, fitted model (flash) on top of aim.c
// net.c       WiFi station + mDNS (yadom.local)
// targets.c   paired table buttons and their table positions (flash)
// link.c      table buttons over ESP-NOW
// shotq.c     button shots waiting their turn
// web.c       HTTP API for cad/viewer.html + OTA upload
// console.c   terminal over WiFi (tools/net_term.py)
//
// See README.md in this folder for build / flash / OTA.

#include "config.h"
#include "ballistic.h"
#include "console.h"
#include "launcher.h"
#include "tach.h"
#include "link.h"
#include "net.h"
#include "presslog.h"
#include "settings.h"
#include "shotq.h"
#include "targets.h"
#include "web.h"
#include "esp_random.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

void app_main(void)
{
    console_init();
    settings_init();
    ballistic_init();
    targets_init();
    tach_init();
    launcher_init();   // outputs first, so the servos hold home while WiFi connects
    net_start();
    web_start();
    console_start();
    presslog_init(esp_random());   // random per boot: the dashboard sees ids restart
    link_start();

    TickType_t wake = xTaskGetTickCount();
    int64_t last = esp_timer_get_time(), last_log = last;
    for (;;) {
        vTaskDelayUntil(&wake, pdMS_TO_TICKS(CONTROL_PERIOD_MS));
        int64_t now = esp_timer_get_time();
        launcher_tick((now - last) / 1e6f);
        shotq_tick();
        last = now;
        if (now - last_log > 60000000) {
            last_log = now;
            net_log_status();
        }
    }
}
