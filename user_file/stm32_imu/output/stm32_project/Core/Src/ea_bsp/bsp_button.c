#include "bsp_button.h"
#include "board_config.h"
#include "debug_log.h"

/* 按键状态机状态 */
typedef enum {
    BTN_ST_IDLE = 0,
    BTN_ST_DEBOUNCE,
    BTN_ST_PRESSED,
} BtnState_t;

typedef struct {
    Button_ID_t    id;
    GPIO_TypeDef  *port;
    uint16_t       pin;

    BtnState_t     state;
    uint32_t       press_start_tick;
    uint8_t        stable_level;
    Button_Event_t pending_event;
} Button_t;

static Button_t buttons[2];
static Button_Result_t pending_results[4];
static volatile uint8_t result_head = 0;
static volatile uint8_t result_tail = 0;
static uint32_t last_scan_tick = 0;

void Button_Init(void)
{
    for (int i = 0; i < 2; i++) {
        buttons[i].state         = BTN_ST_IDLE;
        buttons[i].press_start_tick = 0;
        buttons[i].stable_level  = 1; /* 未按下为高 */
        buttons[i].pending_event = BUTTON_EVENT_NONE;
    }
    buttons[0].id   = BUTTON_PA0;
    buttons[0].port = BTN0_PORT;
    buttons[0].pin  = BTN0_PIN;

    buttons[1].id   = BUTTON_PA1;
    buttons[1].port = BTN1_PORT;
    buttons[1].pin  = BTN1_PIN;

    last_scan_tick = HAL_GetTick();
    result_head = 0;
    result_tail = 0;
}

static void push_event(Button_ID_t id, Button_Event_t event)
{
    uint8_t next = (result_head + 1) % 4;
    if (next != result_tail) {
        pending_results[result_head].id    = id;
        pending_results[result_head].event = event;
        result_head = next;
    }
}

Button_Result_t Button_GetEvent(void)
{
    Button_Result_t r = { .id = BUTTON_PA0, .event = BUTTON_EVENT_NONE };
    if (result_head != result_tail) {
        r = pending_results[result_tail];
        result_tail = (result_tail + 1) % 4;
    }
    return r;
}

static uint8_t read_button(uint8_t idx)
{
    GPIO_PinState raw = HAL_GPIO_ReadPin(buttons[idx].port, buttons[idx].pin);
    return (raw == GPIO_PIN_SET) ? 1 : 0;
}

void Button_Tick(void)
{
    uint32_t now = HAL_GetTick();
    if (now - last_scan_tick < BTN_DEBOUNCE_MS) {
        return;
    }
    last_scan_tick = now;

    for (int i = 0; i < 2; i++) {
        uint8_t raw = read_button(i);
        Button_t *b = &buttons[i];

        switch (b->state) {
        case BTN_ST_IDLE:
            if (raw == 0) { /* 按下（低电平） */
                b->state           = BTN_ST_DEBOUNCE;
                b->stable_level    = 0;
                b->press_start_tick = now;
            }
            break;

        case BTN_ST_DEBOUNCE:
            if (raw != b->stable_level) {
                b->stable_level = raw;
            }
            if ((now - b->press_start_tick) >= BTN_DEBOUNCE_MS) {
                if (b->stable_level == 0) {
                    b->state = BTN_ST_PRESSED;
                } else {
                    b->state = BTN_ST_IDLE;
                }
            }
            break;

        case BTN_ST_PRESSED:
            if (raw == 1) { /* 释放 */
                uint32_t held = now - b->press_start_tick;
                if (held >= BTN_LONG_PRESS_MS) {
                    b->pending_event = BUTTON_EVENT_LONG;
                } else {
                    b->pending_event = BUTTON_EVENT_SHORT;
                }
                push_event(b->id, b->pending_event);
                LOG_INFO("[BUTTON] name=PA%d event=%s",
                    (b->id == BUTTON_PA0) ? 0 : 1,
                    (b->pending_event == BUTTON_EVENT_SHORT) ? "short" : "long");
                b->state         = BTN_ST_IDLE;
                b->pending_event = BUTTON_EVENT_NONE;
            } else {
                /* 仍在按住 */
                uint32_t held = now - b->press_start_tick;
                if (held >= BTN_LONG_PRESS_MS && b->pending_event != BUTTON_EVENT_LONG) {
                    b->pending_event = BUTTON_EVENT_LONG;
                    push_event(b->id, BUTTON_EVENT_LONG);
                    LOG_INFO("[BUTTON] name=PA%d event=long", (b->id == BUTTON_PA0) ? 0 : 1);
                    /* 长按触发后保持状态直到释放 */
                }
            }
            break;
        }
    }
}
