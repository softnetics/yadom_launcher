#include "console.h"
#include "config.h"
#include "launcher.h"
#include "net.h"
#include <math.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include "esp_log.h"
#include "esp_ota_ops.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "lwip/sockets.h"

#define LOG_SIZE 4096
#define LOG_LINE 200

static char ring[LOG_SIZE];
static size_t head, tail;   // keep counting up, the position in ring is modulo LOG_SIZE
static portMUX_TYPE ring_lock = portMUX_INITIALIZER_UNLOCKED;
static vprintf_like_t usb_vprintf;

// Runs in whichever task logs: never waits for the network
static int tee_vprintf(const char *fmt, va_list ap)
{
    char line[LOG_LINE];
    va_list copy;
    va_copy(copy, ap);
    int n = vsnprintf(line, sizeof line, fmt, copy);
    va_end(copy);
    if (n >= (int)sizeof line) n = sizeof line - 1;
    portENTER_CRITICAL(&ring_lock);
    for (int i = 0; i < n; i++) ring[head++ % LOG_SIZE] = line[i];
    if (head - tail > LOG_SIZE) tail = head - LOG_SIZE;
    portEXIT_CRITICAL(&ring_lock);
    return usb_vprintf(fmt, ap);
}

void console_init(void)
{
    usb_vprintf = esp_log_set_vprintf(tee_vprintf);
}

static void say(int fd, const char *fmt, ...)
{
    char buf[512];
    va_list ap;
    va_start(ap, fmt);
    int n = vsnprintf(buf, sizeof buf, fmt, ap);
    va_end(ap);
    if (n >= (int)sizeof buf) n = sizeof buf - 1;
    if (n > 0) send(fd, buf, n, 0);
}

static void say_state(int fd)
{
    char buf[400];
    launcher_state_json(buf, sizeof buf, net_rssi());
    say(fd, "%s\n", buf);
}

static const char HELP[] =
    "pan <deg>    + = left\n"
    "tilt <deg>   + = nose up\n"
    "r / f        pusher rest / fire (wheels stay as they are)\n"
    "push <deg>   pusher raw servo angle, wheels off; with the crank on keep it inside rest..fire\n"
    "stop         wheels off, pusher home, back from raw\n"
    "state        pan, tilt, pusher, wheels, rssi\n"
    "info         running OTA slot, uptime, free memory\n"
    "reboot\n";

static void run_line(int fd, char *line)
{
    char cmd[16];
    float v = NAN;
    int got = sscanf(line, "%15s %f", cmd, &v);
    if (got < 1) return;
    launcher_heartbeat();
    if (!strcmp(cmd, "help")) {
        say(fd, "%s", HELP);
    } else if (!strcmp(cmd, "pan") && got == 2) {
        launcher_set(v, NAN, NAN, NAN);
        say_state(fd);
    } else if (!strcmp(cmd, "tilt") && got == 2) {
        launcher_set(NAN, -v, NAN, NAN);   // internal tilt + = nose down, like the HTTP API flips it
        say_state(fd);
    } else if (!strcmp(cmd, "r")) {
        launcher_set(NAN, NAN, 0, NAN);
        say_state(fd);
    } else if (!strcmp(cmd, "f")) {
        launcher_set(NAN, NAN, 1, NAN);
        say_state(fd);
    } else if (!strcmp(cmd, "push") && got == 2) {
        launcher_pusher_raw(v);
        say_state(fd);
    } else if (!strcmp(cmd, "stop")) {
        launcher_stop();
        say_state(fd);
    } else if (!strcmp(cmd, "state")) {
        say_state(fd);
    } else if (!strcmp(cmd, "info")) {
        say(fd, "slot %s, up %lld s, free heap %lu\n", esp_ota_get_running_partition()->label,
            esp_timer_get_time() / 1000000, (unsigned long)esp_get_free_heap_size());
    } else if (!strcmp(cmd, "reboot")) {
        say(fd, "rebooting\n");
        vTaskDelay(pdMS_TO_TICKS(200));
        esp_restart();
    } else {
        say(fd, "? %s (help lists the commands)\n", line);
    }
}

static void flush_log(int fd)
{
    char buf[256];
    for (;;) {
        size_t n = 0;
        portENTER_CRITICAL(&ring_lock);
        while (tail != head && n < sizeof buf) buf[n++] = ring[tail++ % LOG_SIZE];
        portEXIT_CRITICAL(&ring_lock);
        if (!n) return;
        send(fd, buf, n, 0);
    }
}

static void console_task(void *arg)
{
    int server = socket(AF_INET, SOCK_STREAM, IPPROTO_IP);
    int on = 1;
    setsockopt(server, SOL_SOCKET, SO_REUSEADDR, &on, sizeof on);
    struct sockaddr_in addr = {.sin_family = AF_INET, .sin_port = htons(CONSOLE_PORT), .sin_addr.s_addr = htonl(INADDR_ANY)};
    if (bind(server, (struct sockaddr *)&addr, sizeof addr) || listen(server, 1)) {
        ESP_LOGE("console", "can't listen on port %d", CONSOLE_PORT);
        vTaskDelete(NULL);
    }

    int client = -1;
    char line[64];
    int len = 0;
    for (;;) {
        fd_set fds;
        FD_ZERO(&fds);
        FD_SET(server, &fds);
        if (client >= 0) FD_SET(client, &fds);
        struct timeval wait = {.tv_usec = 100000};
        select((client > server ? client : server) + 1, &fds, NULL, NULL, &wait);

        if (FD_ISSET(server, &fds)) {   // the newest client wins, an old one may be long dead
            if (client >= 0) close(client);
            client = accept(server, NULL, NULL);
            len = 0;
            if (client >= 0) {
                struct timeval timeout = {.tv_sec = 1};
                setsockopt(client, SOL_SOCKET, SO_SNDTIMEO, &timeout, sizeof timeout);
                say(client, "yadom terminal, help lists the commands\n");
            }
            continue;
        }
        if (client < 0) continue;
        if (FD_ISSET(client, &fds)) {
            char in[32];
            int n = recv(client, in, sizeof in, 0);
            if (n <= 0) {
                close(client);
                client = -1;
                continue;
            }
            for (int i = 0; i < n; i++) {
                if (in[i] == '\r' || in[i] == '\n') {
                    line[len] = 0;
                    len = 0;
                    run_line(client, line);
                } else if (len < (int)sizeof line - 1) {
                    line[len++] = in[i];
                }
            }
        }
        flush_log(client);
    }
}

void console_start(void)
{
    xTaskCreate(console_task, "console", 4096, NULL, 3, NULL);
}
