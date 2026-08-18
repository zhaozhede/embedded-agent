#include "led.h"
#include "board_config.h"
#include "debug_log.h"

static volatile bool led_state = false; /* true = 点亮, false = 熄灭 */

void led_init(void)
{
    /* GPIO 初始化由 CubeMX MX_GPIO_Init 完成 */
    led_off();
    debug_log_puts("[INIT] led_init: PA1=HIGH (灭)\r\n");
}

void led_on(void)
{
    HAL_GPIO_WritePin(LED_PORT, LED_PIN, GPIO_PIN_RESET); /* active_low: 0 点亮 */
    led_state = true;
}

void led_off(void)
{
    HAL_GPIO_WritePin(LED_PORT, LED_PIN, GPIO_PIN_SET); /* active_low: 1 熄灭 */
    led_state = false;
}

void led_toggle(void)
{
    if (led_state) {
        led_off();
    } else {
        led_on();
    }
}

bool led_is_on(void)
{
    return led_state;
}
