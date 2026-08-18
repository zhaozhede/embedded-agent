#ifndef BSP_BUTTON_H
#define BSP_BUTTON_H

#include <stdint.h>

/* 按键事件类型 */
typedef enum {
    BUTTON_EVENT_NONE       = 0,
    BUTTON_EVENT_SHORT      = 1,  /* 短按 <1s */
    BUTTON_EVENT_LONG       = 2,  /* 长按 >3s */
} Button_Event_t;

/* 按键标识 */
typedef enum {
    BUTTON_PA0 = 0,
    BUTTON_PA1 = 1,
} Button_ID_t;

/* 返回的按键事件结构 */
typedef struct {
    Button_ID_t   id;
    Button_Event_t event;
} Button_Result_t;

void Button_Init(void);
void Button_Tick(void);

/* 获取最近一次按键事件（读取后清空），无事件返回 NONE */
Button_Result_t Button_GetEvent(void);

#endif /* BSP_BUTTON_H */
