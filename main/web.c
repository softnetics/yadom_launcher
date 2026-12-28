#include "web.h"
#include "ballistic.h"
#include "link.h"
#include "shotq.h"
#include "targets.h"
#include "presslog.h"
#include "config.h"
#include "launcher.h"
#include "tach.h"
#include "net.h"
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include "esp_http_server.h"
#include "esp_log.h"
#include "esp_ota_ops.h"
#include "esp_system.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "web";

static void cors(httpd_req_t *req)
{
    launcher_heartbeat();   // every API call counts as a heartbeat (the viewer polls /state)
    httpd_resp_set_hdr(req, "Access-Control-Allow-Origin", "*");
    httpd_resp_set_hdr(req, "Access-Control-Allow-Private-Network", "true");
    httpd_resp_set_hdr(req, "Cache-Control", "no-store");
}

static esp_err_t send_state(httpd_req_t *req)
{
    char buf[600];
    int n = launcher_state_json(buf, sizeof buf - 200, net_rssi());
    if (n > 0 && buf[n - 1] == '}') {   // add the tach object inside the state object
        buf[n - 1] = ',';
        n += tach_json(buf + n, sizeof buf - n);
        if (n < (int)sizeof buf - 1) { buf[n++] = '}'; buf[n] = 0; }
    }
    cors(req);
    httpd_resp_set_type(req, "application/json");
    return httpd_resp_send(req, buf, n);
}

// query value as float, NAN if absent
static float arg_f(const char *query, const char *key)
{
    char v[16];
    return query && httpd_query_key_value(query, key, v, sizeof v) == ESP_OK ? strtof(v, NULL) : NAN;
}

// Tilt shown to people: nose up = +. Inside the firmware tilt follows the right-hand rule about the
// left-pointing tilt axis (aim.h), where nose up is negative. Every tilt crossing the API is flipped.
static float shown_tilt(float t) { return isnan(t) ? t : -t; }

static char *get_query(httpd_req_t *req)
{
    size_t len = httpd_req_get_url_query_len(req);
    if (!len) return NULL;
    char *q = malloc(len + 1);
    if (q && httpd_req_get_url_query_str(req, q, len + 1) != ESP_OK) { free(q); q = NULL; }
    return q;
}

// ---------------------------------------------------------------- API
static esp_err_t handle_set(httpd_req_t *req)
{
    char *q = get_query(req);
    launcher_set(arg_f(q, "pan"), shown_tilt(arg_f(q, "tilt")), arg_f(q, "push"), arg_f(q, "motor"));
    free(q);
    return send_state(req);
}

static esp_err_t handle_fire(httpd_req_t *req)
{
    launcher_fire();
    return send_state(req);
}

static esp_err_t handle_stop(httpd_req_t *req)
{
    shotq_clear();   // a stop also drops the button shots still waiting
    launcher_stop();
    return send_state(req);
}

static esp_err_t handle_test(httpd_req_t *req)   // /test?ch=a|b&pct=60&ms=2000
{
    char *q = get_query(req);
    char ch[4] = "a";
    if (q) httpd_query_key_value(q, "ch", ch, sizeof ch);
    float pct = arg_f(q, "pct"), ms = arg_f(q, "ms");
    launcher_test(ch[0], isnan(pct) ? 60 : pct, isnan(ms) ? 2000 : (int)ms);
    free(q);
    return send_state(req);
}

// /pusher?deg=N            drive the SG90 to N deg (wheels forced off)
// /pusher?release=1        back to normal (pusher home)
// /pusher?rest=A&fire=B    save the calibration to flash; 400 if out of range
static esp_err_t handle_pusher(httpd_req_t *req)
{
    char *q = get_query(req);
    float deg = arg_f(q, "deg"), rest = arg_f(q, "rest"), fire = arg_f(q, "fire");
    bool release = !isnan(arg_f(q, "release"));
    free(q);
    if (!isnan(rest) || !isnan(fire)) {
        if (!launcher_pusher_save(rest, fire)) {
            cors(req);
            return httpd_resp_send_err(req, HTTPD_400_BAD_REQUEST, "rest/fire must be 0..180 and differ by 5+ deg");
        }
    }
    if (!isnan(deg)) launcher_pusher_raw(deg);
    if (release) launcher_pusher_release();
    return send_state(req);
}

// ---------------------------------------------------------------- ballistic calibration + aiming
static esp_err_t send_cal(httpd_req_t *req)
{
    const size_t len = 8192;
    char *buf = malloc(len);
    if (!buf) return httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "no memory");
    int n = ballistic_json(buf, len);
    cors(req);
    httpd_resp_set_type(req, "application/json");
    esp_err_t r = httpd_resp_send(req, buf, n < (int)len ? n : (int)len - 1);
    free(buf);
    return r;
}

static esp_err_t bad(httpd_req_t *req, const char *msg)
{
    cors(req);
    return httpd_resp_send_err(req, HTTPD_400_BAD_REQUEST, msg);
}

// /config?height=0.80   robot base above the floor where benchmark shots land (m); refit after
static esp_err_t handle_config(httpd_req_t *req)
{
    char *q = get_query(req);
    float h = arg_f(q, "height");
    free(q);
    if (!isnan(h) && !ballistic_set_height(h)) return bad(req, "height must be 0..5 m");
    return send_cal(req);
}

// /cal/shoot?duty=70&tilt=20[&pan=0]   one benchmark shot (aim, spin, settle, push, wheels off)
static esp_err_t handle_cal_shoot(httpd_req_t *req)
{
    char *q = get_query(req);
    bool ok = ballistic_bench_shot(arg_f(q, "duty"), shown_tilt(arg_f(q, "tilt")), arg_f(q, "pan"));
    free(q);
    if (!ok) {
        cors(req);
        httpd_resp_set_status(req, "409 Conflict");
        return httpd_resp_sendstr(req, "busy or missing duty/tilt");
    }
    return send_state(req);
}

// /cal/shot?dist=2.31[&duty=70&tilt=20]   record where a shot landed (m from the pan axis);
// duty and tilt default to the last /cal/shoot
static esp_err_t handle_cal_shot(httpd_req_t *req)
{
    char *q = get_query(req);
    int n = ballistic_add_shot(arg_f(q, "duty"), shown_tilt(arg_f(q, "tilt")), arg_f(q, "dist"));
    free(q);
    if (n < 0) return bad(req, "need dist (and duty/tilt if no /cal/shoot before), max 120 shots");
    return send_cal(req);
}

static esp_err_t handle_cal_undo(httpd_req_t *req)  { ballistic_undo();  return send_cal(req); }
static esp_err_t handle_cal_clear(httpd_req_t *req) { ballistic_clear(); return send_cal(req); }

static esp_err_t handle_cal_fit(httpd_req_t *req)
{
    aim_fit_report_t rep;
    int rc = ballistic_fit(&rep);
    if (rc == AIM_FIT_TOO_FEW) return bad(req, "need 6+ shots over 2+ duties and 2+ tilts");
    if (rc == AIM_FIT_BAD_DATA) return bad(req, "shots at higher duty landed shorter: check the data");
    return send_cal(req);
}

// /aim?x=2&y=0.5&z=0.75[&fire=1]   solve a target (m, world frame: y + = left); fire=1 shoots it
static esp_err_t handle_aim(httpd_req_t *req)
{
    char *q = get_query(req);
    aim_target_t t = {arg_f(q, "x"), arg_f(q, "y"), arg_f(q, "z")};
    bool fire = !isnan(arg_f(q, "fire"));
    free(q);
    if (isnan(t.x) || isnan(t.y) || isnan(t.z)) return bad(req, "need x, y, z");
    aim_solution_t s;
    const char *status = "notFitted";
    bool fired = false;
    if (ballistic_solve(t, &s)) {
        static const char *names[] = {"ok", "outsidePan", "tooClose", "tooFar"};
        status = names[s.status];
        if (s.status == AIM_OK && fire) fired = launcher_shoot(s.pan, s.tilt, s.duty);
    } else {
        s = (aim_solution_t){.pan = NAN, .tilt = NAN, .speed = NAN, .duty = NAN, .flight_s = NAN};
    }
    char buf[200];
    float v[] = {s.pan, shown_tilt(s.tilt), s.speed, s.duty, s.flight_s};
    char f[5][16];
    for (int i = 0; i < 5; i++) {   // JSON has no NaN
        if (isnan(v[i])) snprintf(f[i], sizeof f[i], "null"); else snprintf(f[i], sizeof f[i], "%.3f", v[i]);
    }
    int n = snprintf(buf, sizeof buf,
                     "{\"status\":\"%s\",\"pan\":%s,\"tilt\":%s,\"speed\":%s,\"duty\":%s,\"flight\":%s,\"fired\":%s}",
                     status, f[0], f[1], f[2], f[3], f[4], fired ? "true" : "false");
    cors(req);
    httpd_resp_set_type(req, "application/json");
    return httpd_resp_send(req, buf, n);
}

// ---------------------------------------------------------------- table buttons
// /targets -> {"pairing":<s left>,"targets":[{"mac","name","x","y","z","seq"},..]}
static esp_err_t send_targets(httpd_req_t *req)
{
    const size_t len = 4096;
    char *buf = malloc(len);
    if (!buf) return httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "no memory");
    int n = snprintf(buf, len, "{\"pairing\":%d,\"targets\":", link_pair_remaining());
    n += targets_json(buf + n, len - n);
    if (n < (int)len) n += snprintf(buf + n, len - n, "}");
    cors(req);
    httpd_resp_set_type(req, "application/json");
    esp_err_t r = httpd_resp_send(req, buf, n < (int)len ? n : (int)len - 1);
    free(buf);
    return r;
}

// /target?mac=34:85:18:01:02:03[&name=table 3][&x=2.1&y=0.4&z=0.75]   any subset of name/x/y/z
// (world frame: from the bottom centre of the robot base, x front, y + = left, z up)
static esp_err_t handle_target(httpd_req_t *req)
{
    char *q = get_query(req);
    char mac_s[24] = "", name[20] = "";
    uint8_t mac[6];
    if (q) {
        httpd_query_key_value(q, "mac", mac_s, sizeof mac_s);
        httpd_query_key_value(q, "name", name, sizeof name);
    }
    float x = arg_f(q, "x"), y = arg_f(q, "y"), z = arg_f(q, "z");
    free(q);
    if (!targets_parse_mac(mac_s, mac)) return bad(req, "need mac=aa:bb:cc:dd:ee:ff");
    for (char *c = name; *c; c++) if (*c == '+') *c = ' ';   // form encoding
    if (!targets_set(mac, name, x, y, z)) return bad(req, "no paired button with that mac");
    return send_targets(req);
}

static esp_err_t handle_target_delete(httpd_req_t *req)
{
    char *q = get_query(req);
    char mac_s[24] = "";
    uint8_t mac[6];
    if (q) httpd_query_key_value(q, "mac", mac_s, sizeof mac_s);
    free(q);
    if (!targets_parse_mac(mac_s, mac) || !targets_delete(mac)) return bad(req, "no paired button with that mac");
    return send_targets(req);
}

// /pair?on=1[&secs=120]  accept new buttons (hold a button 3 s to pair it);  /pair?on=0 closes
static esp_err_t handle_pair(httpd_req_t *req)
{
    char *q = get_query(req);
    float on = arg_f(q, "on"), secs = arg_f(q, "secs");
    free(q);
    if (!isnan(on)) link_pair_window(on > 0 ? (isnan(secs) ? 120 : (int)secs) : 0);
    return send_targets(req);
}

// /ammo?reload=1[&n=5]   magazine refilled (n rounds, default full)
static esp_err_t handle_ammo(httpd_req_t *req)
{
    char *q = get_query(req);
    float reload = arg_f(q, "reload"), n = arg_f(q, "n");
    free(q);
    if (!isnan(reload)) launcher_reload(isnan(n) ? MAG_SIZE : (int)n);
    return send_state(req);
}

// /presses?since=N   button presses after id N (dashboard). "boot" changes when ids restart.
static esp_err_t send_presses(httpd_req_t *req)
{
    char *q = get_query(req);
    float since = arg_f(q, "since");
    free(q);
    static char buf[PRESSLOG_MAX * 120 + 64];
    int n = presslog_json(isnan(since) || since < 0 ? 0 : (uint32_t)since, buf, sizeof buf);
    cors(req);
    httpd_resp_set_type(req, "application/json");
    return httpd_resp_send(req, buf, n);
}

// /target/fire?mac=..   test shot for one button, as if it was pressed (dashboard)
static esp_err_t handle_target_fire(httpd_req_t *req)
{
    char *q = get_query(req);
    char mac_s[24] = "";
    uint8_t mac[6];
    if (q) httpd_query_key_value(q, "mac", mac_s, sizeof mac_s);
    free(q);
    if (!targets_parse_mac(mac_s, mac)) return bad(req, "need mac=aa:bb:cc:dd:ee:ff");
    uint8_t pos, result = link_fire(mac, &pos);
    char buf[48];
    int n = snprintf(buf, sizeof buf, "{\"result\":%u,\"pos\":%u}", result, pos);
    cors(req);
    httpd_resp_set_type(req, "application/json");
    return httpd_resp_send(req, buf, n);
}

static esp_err_t handle_options(httpd_req_t *req)   // CORS / private-network preflight
{
    cors(req);
    httpd_resp_set_hdr(req, "Access-Control-Allow-Methods", "GET, POST, OPTIONS");
    httpd_resp_set_hdr(req, "Access-Control-Allow-Headers", "*");
    httpd_resp_set_status(req, "204 No Content");
    return httpd_resp_send(req, NULL, 0);
}

static esp_err_t handle_not_found(httpd_req_t *req, httpd_err_code_t err)
{
    cors(req);
    httpd_resp_set_status(req, "404 Not Found");
    return httpd_resp_sendstr(req, "not found");
}

// ---------------------------------------------------------------- OTA
#define CHUNK 1024

static char *find(char *hay, size_t n, const char *needle, size_t m)
{
    for (size_t i = 0; i + m <= n; i++)
        if (!memcmp(hay + i, needle, m)) return hay + i;
    return NULL;
}

// Streams the firmware into the next OTA slot. Accepts multipart/form-data (curl -F firmware=@...)
// or the raw .bin as the body. For multipart, the tail of the stream is held back until the end so
// the closing boundary never reaches flash.
static esp_err_t handle_update(httpd_req_t *req)
{
    char ct[160], boundary[96] = "";
    if (httpd_req_get_hdr_value_str(req, "Content-Type", ct, sizeof ct) == ESP_OK &&
        strstr(ct, "multipart/form-data")) {
        char *b = strstr(ct, "boundary=");
        if (!b) return httpd_resp_send_err(req, HTTPD_400_BAD_REQUEST, "no boundary");
        b += 9;
        if (*b == '"') b++;
        snprintf(boundary, sizeof boundary, "\r\n--%s", b);
        char *quote = strchr(boundary, '"');
        if (quote) *quote = 0;
    }
    bool multipart = boundary[0];
    size_t blen = strlen(boundary), keep = multipart ? blen + 64 : 0;

    launcher_all_stop();   // nothing should be moving while the flash is rewritten
    const esp_partition_t *part = esp_ota_get_next_update_partition(NULL);
    esp_ota_handle_t ota;
    char *buf = malloc(2 * CHUNK);
    if (!part || !buf || esp_ota_begin(part, OTA_WITH_SEQUENTIAL_WRITES, &ota) != ESP_OK) {
        free(buf);
        return httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "FAIL\n");
    }
    ESP_LOGI(TAG, "OTA -> %s, %d bytes", part->label, req->content_len);

    bool ok = true, in_body = !multipart;
    size_t hold = 0;
    int remaining = req->content_len;
    while (ok && remaining > 0) {
        int r = httpd_req_recv(req, buf + hold, CHUNK);
        if (r == HTTPD_SOCK_ERR_TIMEOUT) continue;
        if (r <= 0) { ok = false; break; }
        remaining -= r;
        hold += r;
        if (!in_body) {   // skip the part headers
            char *end = find(buf, hold, "\r\n\r\n", 4);
            if (!end) { ok = hold < CHUNK; continue; }
            size_t skip = end + 4 - buf;
            memmove(buf, buf + skip, hold - skip);
            hold -= skip;
            in_body = true;
        }
        if (hold > keep) {
            ok = esp_ota_write(ota, buf, hold - keep) == ESP_OK;
            memmove(buf, buf + hold - keep, keep);
            hold = keep;
        }
    }
    if (ok && multipart) {
        char *end = find(buf, hold, boundary, blen);
        ok = end != NULL;
        if (ok) hold = end - buf;
    }
    if (ok && hold) ok = esp_ota_write(ota, buf, hold) == ESP_OK;
    free(buf);
    if (ok) ok = esp_ota_end(ota) == ESP_OK && esp_ota_set_boot_partition(part) == ESP_OK;
    else esp_ota_abort(ota);

    cors(req);
    if (!ok) {
        ESP_LOGE(TAG, "OTA failed");
        httpd_resp_set_status(req, "500 Internal Server Error");
        return httpd_resp_sendstr(req, "FAIL\n");
    }
    ESP_LOGI(TAG, "OTA ok, rebooting");
    httpd_resp_sendstr(req, "OK, rebooting\n");
    vTaskDelay(pdMS_TO_TICKS(300));
    esp_restart();
    return ESP_OK;
}

// ---------------------------------------------------------------- server
void web_start(void)
{
    httpd_handle_t server;
    httpd_config_t cfg = HTTPD_DEFAULT_CONFIG();
    cfg.max_uri_handlers = 28;
    cfg.stack_size = 8192;   // the model fit and solver run in this task
    cfg.uri_match_fn = httpd_uri_match_wildcard;
    ESP_ERROR_CHECK(httpd_start(&server, &cfg));

    const httpd_uri_t uris[] = {
        {.uri = "/",       .method = HTTP_GET,     .handler = send_state},
        {.uri = "/state",  .method = HTTP_GET,     .handler = send_state},
        {.uri = "/set",    .method = HTTP_GET,     .handler = handle_set},
        {.uri = "/fire",   .method = HTTP_GET,     .handler = handle_fire},
        {.uri = "/stop",   .method = HTTP_GET,     .handler = handle_stop},
        {.uri = "/test",   .method = HTTP_GET,     .handler = handle_test},
        {.uri = "/pusher", .method = HTTP_GET,     .handler = handle_pusher},
        {.uri = "/config", .method = HTTP_GET,     .handler = handle_config},
        {.uri = "/cal",    .method = HTTP_GET,     .handler = send_cal},
        {.uri = "/cal/shoot", .method = HTTP_GET,  .handler = handle_cal_shoot},
        {.uri = "/cal/shot",  .method = HTTP_GET,  .handler = handle_cal_shot},
        {.uri = "/cal/undo",  .method = HTTP_GET,  .handler = handle_cal_undo},
        {.uri = "/cal/clear", .method = HTTP_GET,  .handler = handle_cal_clear},
        {.uri = "/cal/fit",   .method = HTTP_GET,  .handler = handle_cal_fit},
        {.uri = "/aim",    .method = HTTP_GET,     .handler = handle_aim},
        {.uri = "/targets", .method = HTTP_GET,    .handler = send_targets},
        {.uri = "/target",  .method = HTTP_GET,    .handler = handle_target},
        {.uri = "/target/delete", .method = HTTP_GET, .handler = handle_target_delete},
        {.uri = "/target/fire", .method = HTTP_GET, .handler = handle_target_fire},
        {.uri = "/presses", .method = HTTP_GET,   .handler = send_presses},
        {.uri = "/pair",    .method = HTTP_GET,    .handler = handle_pair},
        {.uri = "/ammo",    .method = HTTP_GET,    .handler = handle_ammo},
        {.uri = "/update", .method = HTTP_POST,    .handler = handle_update},
        {.uri = "/*",      .method = HTTP_OPTIONS, .handler = handle_options},
    };
    for (size_t i = 0; i < sizeof uris / sizeof uris[0]; i++)
        ESP_ERROR_CHECK(httpd_register_uri_handler(server, &uris[i]));
    httpd_register_err_handler(server, HTTPD_404_NOT_FOUND, handle_not_found);
}
