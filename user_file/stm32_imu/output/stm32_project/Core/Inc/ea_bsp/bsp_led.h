#ifndef BSP_LED_H
#define BSP_LED_H

#include <stdint.h>

/* LED 闪烁模式 */
typedef enum {
    LED_PATTERN_OFF      = 0,  /* 熄灭 */
    LED_PATTERN_SLOW     = 1,  /* 慢闪 500ms（就绪/待连接） */
    LED_PATTERN_FAST     = 2,  /* 快闪 200ms（WiFi连接中） */
    LED_PATTERN_SOLID    = 3,  /* 常亮（透传运行中） */
    LED_PATTERN_URGENT   = 4,  /* 极快闪 100ms（异常/溢出） */
} LED_Pattern_t;

void LED_Init(void);
void LED_SetPattern(LED_Pattern_t pattern);
LED_Pattern_t LED_GetPattern(void);
void LED_Tick(void);

#endif /* BSP_LED_H */
