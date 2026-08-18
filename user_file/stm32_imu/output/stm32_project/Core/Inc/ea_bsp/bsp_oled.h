#ifndef BSP_OLED_H
#define BSP_OLED_H

#include <stdint.h>

/* SSD1306 128x32 I2C 底层驱动 */

void OLED_Init(void);
void OLED_Clear(void);
void OLED_Refresh(void);

/* 在指定位置显示字符串（row: 0-3, col: 0-127） */
void OLED_ShowString(uint8_t row, uint8_t col, const char *str);

/* 在指定位置显示整数 */
/* row: 0-3, col: 0-127, num: 要显示的整数 */
void OLED_ShowNum(uint8_t row, uint8_t col, uint32_t num, uint8_t digits);

/* 显示浮点数（仅支持整数部分） */
void OLED_ShowFloat(uint8_t row, uint8_t col, float val, uint8_t int_digits, uint8_t frac_digits);

#endif /* BSP_OLED_H */
