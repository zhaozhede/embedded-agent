#include "driver_api.h"
#include "board_config.h"
#include "debug_log.h"
#include "bsp_led.h"
#include "bsp_button.h"
#include "bsp_oled.h"
#include "bsp_esp8266.h"
#include "wifi_manager.h"
#include "imu_receiver.h"
#include "oled_display.h"
#include <string.h>
#include <stdio.h>

static SystemState_t sys_state = SYS_STATE_INIT;
static uint32_t last_status_tick = 0;
static uint32_t last_send_tick = 0;
static uint32_t imu_send_counter = 0;

void Driver_Init(void)
{
    LOG_INFO("[BOOT] 系统启动");
    LOG_INFO("[BOOT] STM32F103C8T6 IMU Wi-Fi 透传中继");

    /* 初始化调试日志 */
    DebugLog_Init();

    /* PA0/PA1 外部无上拉电阻，使能 GPIO 内部上拉（按键接地，按下为低电平） */
    GPIO_InitTypeDef btn_pull;
    btn_pull.Pin  = GPIO_PIN_0 | GPIO_PIN_1;
    btn_pull.Mode = GPIO_MODE_INPUT;
    btn_pull.Pull = GPIO_PULLUP;
    HAL_GPIO_Init(GPIOA, &btn_pull);

    /* 初始化 LED */
    LED_Init();
    LED_SetPattern(LED_PATTERN_SLOW);
    LOG_INFO("[INIT] LED 初始化完成");

    /* 初始化按键 */
    Button_Init();
    LOG_INFO("[INIT] 按键初始化完成");

    /* 初始化 OLED */
    OLED_Init();
    OLEDDisplay_Init();
    OLED_ShowString(0, 0, "STM32 IMU Bridge");
    OLED_ShowString(2, 0, "Starting...");
    OLED_Refresh();
    LOG_INFO("[INIT] OLED 初始化完成");

    /* 初始化 ESP8266 */
    ESP8266_Init();
    LOG_INFO("[INIT] ESP8266 初始化完成");

    /* 初始化 IMU 接收 */
    IMU_Init();
    IMU_Start();
    LOG_INFO("[INIT] IMU 接收初始化完成");

    /* 初始化 WiFi 管理器 */
    WiFi_Init();
    LOG_INFO("[INIT] WiFi 管理器初始化完成");

    /* 更新 OLED */
    OLEDDisplay_UpdatePage0("---", "---", "---", 0);
    OLEDDisplay_Refresh();

    sys_state = SYS_STATE_READY;
    LED_SetPattern(LED_PATTERN_SLOW);

    LOG_INFO("[INIT] 全部初始化完成");
    LOG_INFO("[STATE] SystemState=%d", sys_state);
}

void Driver_Tick(void)
{
    /* 驱动各模块 tick */
    ESP8266_Tick();
    WiFi_Tick();
    IMU_Tick();
    LED_Tick();
    Button_Tick();

    /* 处理按键事件 */
    Button_Result_t btn = Button_GetEvent();
    if (btn.event != BUTTON_EVENT_NONE) {
        if (btn.id == BUTTON_PA0) {
            if (btn.event == BUTTON_EVENT_SHORT) {
                /* 短按：启停 IMU 传输 */
                if (IMU_IsTransmitEnabled()) {
                    IMU_SetTransmitEnable(false);
                    if (sys_state == SYS_STATE_TRANSMIT_ACTIVE) {
                        sys_state = SYS_STATE_TRANSPARENT_RUNNING;
                    }
                } else {
                    IMU_SetTransmitEnable(true);
                    if (sys_state == SYS_STATE_TRANSPARENT_RUNNING) {
                        sys_state = SYS_STATE_TRANSMIT_ACTIVE;
                    }
                }
            } else if (btn.event == BUTTON_EVENT_LONG) {
                /* 长按：复位 ESP8266 */
                LED_SetPattern(LED_PATTERN_FAST);
                ESP8266_HardReset();
                WiFi_Reset();
                sys_state = SYS_STATE_WIFI_CONNECTING;
            }
        } else if (btn.id == BUTTON_PA1) {
            if (btn.event == BUTTON_EVENT_SHORT) {
                OLEDDisplay_SwitchPage();
            }
        }
    }

    /* 更新系统状态和 LED */
    WiFi_Step_t wifi_step = WiFi_GetStep();
    switch (wifi_step) {
    case WIFI_STEP_RESET:
    case WIFI_STEP_SET_MODE:
    case WIFI_STEP_CONNECT_AP:
    case WIFI_STEP_GET_IP:
    case WIFI_STEP_TCP_CONNECT:
    case WIFI_STEP_ENTER_TRANSPARENT:
        if (sys_state != SYS_STATE_WIFI_CONNECTING &&
            sys_state != SYS_STATE_ERROR) {
            sys_state = SYS_STATE_WIFI_CONNECTING;
            LED_SetPattern(LED_PATTERN_FAST);
        }
        break;

    case WIFI_STEP_RUNNING:
        if (IMU_IsTransmitEnabled()) {
            if (sys_state != SYS_STATE_TRANSMIT_ACTIVE) {
                sys_state = SYS_STATE_TRANSMIT_ACTIVE;
                LED_SetPattern(LED_PATTERN_SOLID);
            }
        } else {
            if (sys_state != SYS_STATE_TRANSPARENT_RUNNING) {
                sys_state = SYS_STATE_TRANSPARENT_RUNNING;
                LED_SetPattern(LED_PATTERN_SOLID);
            }
        }
        break;

    case WIFI_STEP_ERROR:
        if (sys_state != SYS_STATE_ERROR) {
            sys_state = SYS_STATE_ERROR;
            LED_SetPattern(LED_PATTERN_URGENT);
        }
        break;
    }

    /* IMU 数据转发：透传运行且传输开启时，从缓冲区读取帧并发送 */
    if (sys_state == SYS_STATE_TRANSMIT_ACTIVE && WiFi_IsConnected()) {
        uint32_t now = HAL_GetTick();
        /* 限制发送速率，避免过快堆积 */
        if (now - last_send_tick >= 10) {
            last_send_tick = now;
            uint8_t frame_data[IMU_FRAME_MAX_LEN];
            uint16_t len = IMU_GetFrame(frame_data, IMU_FRAME_MAX_LEN);
            if (len > 0) {
                ESP8266_SendTransparent(frame_data, len);
                imu_send_counter++;
            }
        }
    }

    /* 每秒输出状态日志 */
    uint32_t now = HAL_GetTick();
    if (now - last_status_tick >= 1000) {
        last_status_tick = now;
        IMU_Stats_t imu_stats;
        IMU_GetStats(&imu_stats);

        LOG_INFO("[STATE] Sys=%d WiFiStep=%d FPS=%.1f Rx=%lu Valid=%lu Err=%lu Send=%lu",
            sys_state, wifi_step,
            (double)imu_stats.fps,
            (unsigned long)imu_stats.total_rx_frames,
            (unsigned long)imu_stats.valid_frames,
            (unsigned long)imu_stats.error_frames,
            (unsigned long)imu_send_counter);

        /* 更新 OLED */
        char server_str[32];
        snprintf(server_str, sizeof(server_str), "%s:%d", TCP_SERVER_IP, TCP_SERVER_PORT);
        OLEDDisplay_UpdatePage0(
            WiFi_GetSSID(),
            WiFi_GetIP(),
            server_str,
            wifi_step
        );

        OLEDDisplay_UpdatePage1(
            imu_stats.fps,
            imu_stats.valid_frames,
            imu_stats.overflow_drops,
            IMU_FRAME_MAX_LEN
        );
    }

    /* 更新 OLED 显示 */
    OLEDDisplay_Tick();
}

SystemState_t Driver_GetState(void)
{
    return sys_state;
}
