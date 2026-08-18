#ifndef __LED_BSP_H__
#define __LED_BSP_H__

#ifdef __cplusplus
extern "C" {
#endif

#include <stdint.h>

/* 初始化LED: PA1推挽输出, 默认灭 (高电平) */
void Led_Init(void);

/* 点亮LED: PA1=0 */
void Led_On(void);

/* 熄灭LED: PA1=1 */
void Led_Off(void);

/* 翻转LED状态 */
void Led_Toggle(void);

/* 获取LED状态: 返回1=亮, 0=灭 */
uint8_t Led_GetState(void);

#ifdef __cplusplus
}
#endif

#endif /* __LED_BSP_H__ */
