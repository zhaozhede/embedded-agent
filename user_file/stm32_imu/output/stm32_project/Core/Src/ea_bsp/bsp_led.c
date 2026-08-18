#include "bsp_led.h"
#include "board_config.h"

static volatile LED_Pattern_t current_pattern = LED_PATTERN_SLOW;
static uint32_t last_toggle_tick = 0;
static uint8_t led_state = 0;  /* 0=OFF, 1=ON */

void LED_Init(void)
{
    LED_OFF();
    current_pattern  = LED_PATTERN_SLOW;
    last_toggle_tick = 0;
    led_state        = 0;
}

void LED_SetPattern(LED_Pattern_t pattern)
{
    if (pattern > LED_PATTERN_URGENT) return;

    if (pattern != current_pattern) {
        current_pattern  = pattern;
        last_toggle_tick = HAL_GetTick();
        led_state        = 0;
        LED_OFF();
    }
}

LED_Pattern_t LED_GetPattern(void)
{
    return current_pattern;
}

void LED_Tick(void)
{
    uint32_t now    = HAL_GetTick();
    uint32_t period = 500; /* 默认慢闪周期 */

    switch (current_pattern) {
    case LED_PATTERN_OFF:
        LED_OFF();
        return;

    case LED_PATTERN_SLOW:
        period = 500;
        break;

    case LED_PATTERN_FAST:
        period = 200;
        break;

    case LED_PATTERN_SOLID:
        LED_ON();
        return;

    case LED_PATTERN_URGENT:
        period = 100;
        break;

    default:
        return;
    }

    uint32_t elapsed = now - last_toggle_tick;
    if (elapsed >= period) {
        last_toggle_tick = now;
        led_state = !led_state;
        if (led_state) {
            LED_ON();
        } else {
            LED_OFF();
        }
    }
}
