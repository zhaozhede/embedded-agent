#include "key.h"
#include "board_config.h"
#include "debug_log.h"

/* 消抖状态机 */
typedef enum {
    KEY_ST_IDLE = 0,     /* 空闲，等待按下 */
    KEY_ST_PRESS,        /* 检测到低电平，计数消抖 */
    KEY_ST_HOLD,         /* 按下保持 */
    KEY_ST_RELEASE       /* 释放消抖 */
} key_state_t;

static key_state_t key_state = KEY_ST_IDLE;
static uint32_t    key_debounce_start = 0;

/*
 * key_scan() 调用频率由上层 app_tick 以 10ms 周期保证。
 * 返回值: true = 本次扫描检测到一个有效的下降沿按下事件
 */
bool key_scan(void)
{
    uint32_t now = HAL_GetTick();
    bool pressed = false;

    switch (key_state) {
    case KEY_ST_IDLE:
        if (HAL_GPIO_ReadPin(KEY_PORT, KEY_PIN) == GPIO_PIN_RESET) {
            /* 检测到低电平，进入消抖 */
            key_state = KEY_ST_PRESS;
            key_debounce_start = now;
        }
        break;

    case KEY_ST_PRESS:
        if (HAL_GPIO_ReadPin(KEY_PORT, KEY_PIN) == GPIO_PIN_SET) {
            /* 电平回升，噪声，回到空闲 */
            key_state = KEY_ST_IDLE;
        } else if ((now - key_debounce_start) >= KEY_DEBOUNCE_MS) {
            /* 消抖通过，确认按下 */
            key_state = KEY_ST_HOLD;
            pressed = true;
            debug_log_puts("[BUTTON] name=K2 event=press\r\n");
        }
        break;

    case KEY_ST_HOLD:
        if (HAL_GPIO_ReadPin(KEY_PORT, KEY_PIN) == GPIO_PIN_SET) {
            /* 按键释放，进入释放消抖 */
            key_state = KEY_ST_RELEASE;
            key_debounce_start = now;
        }
        break;

    case KEY_ST_RELEASE:
        if (HAL_GPIO_ReadPin(KEY_PORT, KEY_PIN) == GPIO_PIN_RESET) {
            /* 又按下，回到保持态 */
            key_state = KEY_ST_HOLD;
        } else if ((now - key_debounce_start) >= KEY_DEBOUNCE_MS) {
            /* 释放消抖通过，回到空闲 */
            key_state = KEY_ST_IDLE;
            debug_log_puts("[BUTTON] name=K2 event=release\r\n");
        }
        break;
    }

    return pressed;
}

void key_init(void)
{
    key_state = KEY_ST_IDLE;
    debug_log_puts("[INIT] key_init: PA0 上拉输入, active_low\r\n");
}
