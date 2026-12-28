#include "outputs.h"
#include "config.h"
#include "driver/ledc.h"
#include "esp_check.h"

#define SERVO_BITS LEDC_TIMER_14_BIT
#define MOTOR_BITS LEDC_TIMER_8_BIT

enum { CH_PAN, CH_TILT, CH_PUSH, CH_MOTOR_A, CH_MOTOR_B };

static void attach(ledc_channel_t ch, gpio_num_t pin, ledc_timer_t timer)
{
    ledc_channel_config_t c = {
        .gpio_num = pin,
        .speed_mode = LEDC_LOW_SPEED_MODE,
        .channel = ch,
        .timer_sel = timer,
        .duty = 0,
    };
    ESP_ERROR_CHECK(ledc_channel_config(&c));
}

static void set_duty(ledc_channel_t ch, uint32_t duty)
{
    ledc_set_duty(LEDC_LOW_SPEED_MODE, ch, duty);
    ledc_update_duty(LEDC_LOW_SPEED_MODE, ch);
}

static void servo_us(ledc_channel_t ch, float us)
{
    set_duty(ch, (uint32_t)(us * ((1 << SERVO_BITS) - 1) / 20000.0f));
}

void outputs_init(void)
{
    // Low = the wheels spin one way, the direction that launches the round
    gpio_set_level(PIN_IN1, 0);
    gpio_set_level(PIN_IN3, 0);
    gpio_config_t low = {.pin_bit_mask = BIT64(PIN_IN1) | BIT64(PIN_IN3), .mode = GPIO_MODE_OUTPUT};
    ESP_ERROR_CHECK(gpio_config(&low));

    ledc_timer_config_t servo = {
        .speed_mode = LEDC_LOW_SPEED_MODE,
        .duty_resolution = SERVO_BITS,
        .timer_num = LEDC_TIMER_0,
        .freq_hz = 50,
        .clk_cfg = LEDC_AUTO_CLK,
    };
    ESP_ERROR_CHECK(ledc_timer_config(&servo));
    ledc_timer_config_t motor = servo;
    motor.duty_resolution = MOTOR_BITS;
    motor.timer_num = LEDC_TIMER_1;
    motor.freq_hz = MOTOR_PWM_HZ;
    ESP_ERROR_CHECK(ledc_timer_config(&motor));

    attach(CH_PAN, PIN_PAN, LEDC_TIMER_0);
    attach(CH_TILT, PIN_TILT, LEDC_TIMER_0);
    attach(CH_PUSH, PIN_PUSH, LEDC_TIMER_0);

    // PWM on IN2 / IN4; the other input of each channel is held low above
    attach(CH_MOTOR_A, PIN_IN2, LEDC_TIMER_1);
    attach(CH_MOTOR_B, PIN_IN4, LEDC_TIMER_1);

    outputs_pan(0);
    outputs_tilt(0);
    outputs_motors(0, 0);   // pusher: launcher_init() writes it once the calibration is loaded
}

void outputs_pan(float deg)  { servo_us(CH_PAN,  PAN_CENTER_US  + PAN_DIR  * deg * 2000 / RDS_SPAN_DEG); }
void outputs_tilt(float deg) { servo_us(CH_TILT, TILT_CENTER_US + TILT_DIR * deg * 2000 / RDS_SPAN_DEG); }

void outputs_push_deg(float deg)
{
    if (deg < 0) deg = 0;
    if (deg > 180) deg = 180;
    servo_us(CH_PUSH, 500 + deg * 2000 / 180);
}

void outputs_motors(float a_pct, float b_pct)
{
    set_duty(CH_MOTOR_A, (uint32_t)(a_pct * 255 / 100));
    set_duty(CH_MOTOR_B, (uint32_t)(b_pct * 255 / 100));
}
