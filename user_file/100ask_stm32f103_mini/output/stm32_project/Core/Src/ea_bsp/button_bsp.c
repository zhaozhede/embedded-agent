#include "ea_bsp/button_bsp.h"
#include "board_config.h"

static uint8_t last_state = 1;  /* 初始为释放状态 (上拉高) */

void Button_Init(void)
{
    /* PA0 已在 CubeMX MX_GPIO_Init() 中配置为输入模式 */
    last_state = 1;  /* 默认释放 */
}

uint8_t Button_Read(void)
{
    return (HAL_GPIO_ReadPin(BUTTON_GPIO_PORT, BUTTON_GPIO_PIN) == BUTTON_PRESSED_LEVEL) ? 0 : 1;
}

uint8_t Button_DetectPress(void)
{
    uint8_t current = (HAL_GPIO_ReadPin(BUTTON_GPIO_PORT, BUTTON_GPIO_PIN) == BUTTON_PRESSED_LEVEL) ? 0 : 1;

    if (last_state == 1 && current == 0) {
        /* 下降沿: 释放→按下 */
        last_state = 0;
        return 1;
    }

    last_state = current;
    return 0;
}
