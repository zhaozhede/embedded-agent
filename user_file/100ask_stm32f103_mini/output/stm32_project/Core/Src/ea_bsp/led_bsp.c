#include "ea_bsp/led_bsp.h"
#include "board_config.h"

static uint8_t led_state = 0;  /* 0=灭, 1=亮 */

void Led_Init(void)
{
    /* PA1 已在 CubeMX MX_GPIO_Init() 中配置为推挽输出,
       默认输出低电平。这里置为高电平(灭)确保初始状态正确。 */
    HAL_GPIO_WritePin(LED_GPIO_PORT, LED_GPIO_PIN, LED_OFF_LEVEL);
    led_state = 0;
}

void Led_On(void)
{
    HAL_GPIO_WritePin(LED_GPIO_PORT, LED_GPIO_PIN, LED_ON_LEVEL);
    led_state = 1;
}

void Led_Off(void)
{
    HAL_GPIO_WritePin(LED_GPIO_PORT, LED_GPIO_PIN, LED_OFF_LEVEL);
    led_state = 0;
}

void Led_Toggle(void)
{
    if (led_state) {
        Led_Off();
    } else {
        Led_On();
    }
}

uint8_t Led_GetState(void)
{
    return led_state;
}
