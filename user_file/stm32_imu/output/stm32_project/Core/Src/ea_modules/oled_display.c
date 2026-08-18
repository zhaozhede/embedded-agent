#include "oled_display.h"
#include "bsp_oled.h"
#include "board_config.h"
#include <string.h>
#include <stdio.h>

static OLED_Page_t current_page = OLED_PAGE0;
static uint32_t last_refresh_tick = 0;

/* 页0 缓存数据 */
static char pg0_ssid[32]   = "";
static char pg0_ip[32]     = "---";
static char pg0_server[64] = "---";
static uint8_t pg0_step = 0;

/* 页1 缓存数据 */
static float    pg1_fps = 0.0f;
static uint32_t pg1_total_frames = 0;
static uint16_t pg1_buf_usage   = 0;
static uint16_t pg1_buf_cap     = 0;

void OLEDDisplay_Init(void)
{
    current_page = OLED_PAGE0;
    last_refresh_tick = 0;
    memset(pg0_ssid, 0, sizeof(pg0_ssid));
    memset(pg0_ip, 0, sizeof(pg0_ip));
    memset(pg0_server, 0, sizeof(pg0_server));
    pg0_step = 0;
    pg1_fps = 0.0f;
    pg1_total_frames = 0;
    pg1_buf_usage = 0;
    pg1_buf_cap = 0;
}

void OLEDDisplay_SwitchPage(void)
{
    current_page = (current_page == OLED_PAGE0) ? OLED_PAGE1 : OLED_PAGE0;
    OLED_Clear();
    OLEDDisplay_Refresh();
}

OLED_Page_t OLEDDisplay_GetPage(void)
{
    return current_page;
}

void OLEDDisplay_UpdatePage0(const char *ssid, const char *ip,
                              const char *server, uint8_t step)
{
    if (ssid)    { strncpy(pg0_ssid, ssid, sizeof(pg0_ssid) - 1); }
    if (ip)      { strncpy(pg0_ip, ip, sizeof(pg0_ip) - 1); }
    if (server)  { strncpy(pg0_server, server, sizeof(pg0_server) - 1); }
    pg0_step = step;
}

void OLEDDisplay_UpdatePage1(float fps, uint32_t total_frames,
                              uint16_t buf_usage, uint16_t buf_capacity)
{
    pg1_fps          = fps;
    pg1_total_frames = total_frames;
    pg1_buf_usage    = buf_usage;
    pg1_buf_cap      = buf_capacity;
}

void OLEDDisplay_Refresh(void)
{
    OLED_Clear();

    if (current_page == OLED_PAGE0) {
        /* 页0: WiFi 连接状态 */
        char line[32];
        snprintf(line, sizeof(line), "WiFi:%s", pg0_ssid[0] ? pg0_ssid : "---");
        OLED_ShowString(0, 0, line);

        snprintf(line, sizeof(line), "IP:%s", pg0_ip);
        OLED_ShowString(1, 0, line);

        snprintf(line, sizeof(line), "SVR:%s", pg0_server);
        OLED_ShowString(2, 0, line);

        const char *step_names[] = {
            "RST", "MODE", "AP", "IP", "TCP", "TP", "RUN", "ERR"
        };
        snprintf(line, sizeof(line), "Step:%s", (pg0_step < 8) ? step_names[pg0_step] : "??");
        OLED_ShowString(3, 0, line);

    } else {
        /* 页1: IMU 传输统计 */
        char line[32];
        /* newlib-nano 不支持 %f，手动拆分浮点数为整数+小数 */
        int32_t fps_int = (int32_t)pg1_fps;
        uint8_t fps_frac = (uint8_t)((pg1_fps - (float)fps_int) * 10.0f + 0.5f);
        snprintf(line, sizeof(line), "FPS:%ld.%1u", (long)fps_int, fps_frac);
        OLED_ShowString(0, 0, line);

        snprintf(line, sizeof(line), "Frames:%lu", (unsigned long)pg1_total_frames);
        OLED_ShowString(1, 0, line);

        uint8_t pct = (pg1_buf_cap > 0) ? (uint8_t)((uint32_t)pg1_buf_usage * 100 / pg1_buf_cap) : 0;
        snprintf(line, sizeof(line), "Buf:%u/%u(%u%%)", pg1_buf_usage, pg1_buf_cap, pct);
        OLED_ShowString(2, 0, line);

        /* 进度条（简单的可视化） */
        uint8_t bar_len = (pg1_buf_cap > 0) ? (uint8_t)((uint32_t)pg1_buf_usage * 16 / pg1_buf_cap) : 0;
        char bar[20];
        memset(bar, '#', bar_len);
        memset(bar + bar_len, '.', 16 - bar_len);
        bar[16] = '\0';
        OLED_ShowString(3, 0, bar);
    }

    OLED_Refresh();
}

void OLEDDisplay_Tick(void)
{
    uint32_t now = HAL_GetTick();
    if (now - last_refresh_tick >= 500) {
        last_refresh_tick = now;
        OLEDDisplay_Refresh();
    }
}
