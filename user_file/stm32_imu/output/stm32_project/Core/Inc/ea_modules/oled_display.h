#ifndef OLED_DISPLAY_H
#define OLED_DISPLAY_H

#include <stdint.h>
#include <stdbool.h>

/* OLED 页面索引 */
typedef enum {
    OLED_PAGE0 = 0,  /* WiFi 连接状态 */
    OLED_PAGE1 = 1,  /* IMU 传输统计 */
} OLED_Page_t;

void OLEDDisplay_Init(void);
void OLEDDisplay_Tick(void);

/* 切换页面（PA1 短按触发） */
void OLEDDisplay_SwitchPage(void);

/* 刷新当前页面显示 */
void OLEDDisplay_Refresh(void);

/* 更新页0数据 */
void OLEDDisplay_UpdatePage0(const char *ssid, const char *ip,
                              const char *server, uint8_t step);

/* 更新页1数据 */
void OLEDDisplay_UpdatePage1(float fps, uint32_t total_frames,
                              uint16_t buf_usage, uint16_t buf_capacity);

/* 获取当前页面 */
OLED_Page_t OLEDDisplay_GetPage(void);

#endif /* OLED_DISPLAY_H */
