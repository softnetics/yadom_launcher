#include "dshot_rmt.h"
#include <stdlib.h>
#include "driver/rmt_rx.h"
#include "driver/rmt_tx.h"
#include "esp_attr.h"
#include "esp_check.h"
#include "esp_heap_caps.h"
#include "hal/gpio_ll.h"

// DShot300 at 40 MHz: one bit is 133 ticks (3.33 us), low for 100 (1) or 50 (0).
#define RES_HZ      40000000
#define BIT_TICKS   133
#define ONE_TICKS   100
#define ZERO_TICKS  50
#define REPLY_BIT   (RES_HZ / 375000.0f)    // 300 kbit/s x 5/4
#define GAP_TICKS   480                     // 12 us: longer than any run in a frame or reply (8 us)
#define IDLE_NS     100000                  // quiet this long = nothing more is coming
#define SYMBOLS     48                      // one RMT memory block: our 16 + at most 11 of the reply

struct dshot_esc {
    gpio_num_t pin;
    rmt_channel_handle_t tx, rx;
    rmt_encoder_handle_t copy;
    rmt_symbol_word_t frame[16];
    rmt_symbol_word_t *in;
    volatile size_t in_n;
    volatile bool done, busy;
};

// Our frame is driven both ways for sharp edges. Once it has left, the pin turns open-drain: the idle
// level is high, so it lets go and the pull-up holds the line until the ESC answers.
static bool IRAM_ATTR on_sent(rmt_channel_handle_t ch, const rmt_tx_done_event_data_t *d, void *arg)
{
    dshot_esc_t e = arg;
    gpio_ll_od_enable(&GPIO, e->pin);
    return false;
}

static bool IRAM_ATTR on_received(rmt_channel_handle_t ch, const rmt_rx_done_event_data_t *d, void *arg)
{
    dshot_esc_t e = arg;
    e->in_n = d->num_symbols;
    e->busy = false;
    e->done = true;
    return false;
}

esp_err_t dshot_new(gpio_num_t pin, dshot_esc_t *out)
{
    static const char *TAG = "dshot";
    dshot_esc_t e = heap_caps_calloc(1, sizeof *e, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    ESP_RETURN_ON_FALSE(e, ESP_ERR_NO_MEM, TAG, "no memory");
    e->pin = pin;
    e->in = heap_caps_calloc(SYMBOLS, sizeof *e->in, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    ESP_RETURN_ON_FALSE(e->in, ESP_ERR_NO_MEM, TAG, "no memory");

    rmt_rx_channel_config_t rc = { .gpio_num = pin, .clk_src = RMT_CLK_SRC_DEFAULT, .resolution_hz = RES_HZ,
                                   .mem_block_symbols = SYMBOLS };
    ESP_RETURN_ON_ERROR(rmt_new_rx_channel(&rc, &e->rx), TAG, "rx");
    rmt_tx_channel_config_t tc = { .gpio_num = pin, .clk_src = RMT_CLK_SRC_DEFAULT, .resolution_hz = RES_HZ,
                                   .mem_block_symbols = SYMBOLS, .trans_queue_depth = 1, .flags.init_level = 1 };
    ESP_RETURN_ON_ERROR(rmt_new_tx_channel(&tc, &e->tx), TAG, "tx");
    ESP_RETURN_ON_ERROR(gpio_input_enable(pin), TAG, "input");      // both directions on one pin
    ESP_RETURN_ON_ERROR(gpio_pullup_en(pin), TAG, "pull-up");
    rmt_copy_encoder_config_t cc = {};
    ESP_RETURN_ON_ERROR(rmt_new_copy_encoder(&cc, &e->copy), TAG, "encoder");
    rmt_tx_event_callbacks_t tcb = { .on_trans_done = on_sent };
    ESP_RETURN_ON_ERROR(rmt_tx_register_event_callbacks(e->tx, &tcb, e), TAG, "tx callback");
    rmt_rx_event_callbacks_t rcb = { .on_recv_done = on_received };
    ESP_RETURN_ON_ERROR(rmt_rx_register_event_callbacks(e->rx, &rcb, e), TAG, "rx callback");
    ESP_RETURN_ON_ERROR(rmt_enable(e->rx), TAG, "rx on");
    ESP_RETURN_ON_ERROR(rmt_enable(e->tx), TAG, "tx on");
    *out = e;
    return ESP_OK;
}

esp_err_t dshot_send(dshot_esc_t e, uint16_t value, bool telemetry)
{
    if (e->busy) {                          // the receiver never saw the line go quiet: start it again
        rmt_disable(e->rx);
        rmt_enable(e->rx);
        e->busy = false;
    }
    e->done = false;
    uint16_t f = dshot_frame(value, telemetry);
    for (int b = 0; b < 16; b++) {
        uint16_t low = f >> (15 - b) & 1 ? ONE_TICKS : ZERO_TICKS;
        e->frame[b] = (rmt_symbol_word_t){ .level0 = 0, .duration0 = low, .level1 = 1, .duration1 = BIT_TICKS - low };
    }
    // listen from before our own frame: seeing it proves the pin works, and no switch-over can be late
    static const rmt_receive_config_t rx = { .signal_range_min_ns = 200, .signal_range_max_ns = IDLE_NS };
    static const rmt_transmit_config_t tx = { .flags.eot_level = 1 };
    e->busy = true;
    esp_err_t err = rmt_receive(e->rx, e->in, SYMBOLS * sizeof *e->in, &rx);
    if (err != ESP_OK) { e->busy = false; return err; }
    gpio_ll_od_disable(&GPIO, e->pin);
    return rmt_transmit(e->tx, e->copy, e->frame, sizeof e->frame, &tx);
}

dshot_reply_t dshot_reply(dshot_esc_t e, float *erpm)
{
    if (!e->done) return DSHOT_REPLY_NO_ECHO;
    dshot_run_t r[2 * SYMBOLS];
    size_t n = 0;
    for (size_t i = 0; i < e->in_n && i < SYMBOLS; i++) {
        r[n++] = (dshot_run_t){ e->in[i].level0, e->in[i].duration0 };
        if (e->in[i].duration0 == 0) break;
        r[n++] = (dshot_run_t){ e->in[i].level1, e->in[i].duration1 };
        if (e->in[i].duration1 == 0) break;
    }
    return dshot_decode(r, n, REPLY_BIT, GAP_TICKS, erpm);
}
