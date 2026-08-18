#ifndef __BUTTON_BSP_H__
#define __BUTTON_BSP_H__

#ifdef __cplusplus
extern "C" {
#endif

#include <stdint.h>

/* 初始化按键: PA0浮空输入 (CubeMX已配置上拉) */
void Button_Init(void);

/* 读取当前按键电平: 返回0=按下, 1=释放 */
uint8_t Button_Read(void);

/* 检测下降沿按键事件: 返回1表示检测到一次按下事件, 0=无事件 */
uint8_t Button_DetectPress(void);

#ifdef __cplusplus
}
#endif

#endif /* __BUTTON_BSP_H__ */
