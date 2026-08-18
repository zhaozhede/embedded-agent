#ifndef WIFI_MANAGER_H
#define WIFI_MANAGER_H

#include <stdint.h>
#include <stdbool.h>

/* WiFi 连接步骤（对应 OLED 页0 显示） */
typedef enum {
    WIFI_STEP_RESET = 0,
    WIFI_STEP_SET_MODE,
    WIFI_STEP_CONNECT_AP,
    WIFI_STEP_GET_IP,
    WIFI_STEP_TCP_CONNECT,
    WIFI_STEP_ENTER_TRANSPARENT,
    WIFI_STEP_RUNNING,
    WIFI_STEP_ERROR,
} WiFi_Step_t;

/* 初始化 WiFi 管理器 */
void WiFi_Init(void);

/* 每个 tick 调用，驱动 WiFi 连接状态机 */
void WiFi_Tick(void);

/* 获取当前连接步骤 */
WiFi_Step_t WiFi_GetStep(void);

/* 获取 WiFi IP 地址字符串 */
const char *WiFi_GetIP(void);

/* 获取 WiFi SSID */
const char *WiFi_GetSSID(void);

/* 重置 WiFi 连接状态机（断线重连） */
void WiFi_Reset(void);

/* 是否已连接并可透传 */
bool WiFi_IsConnected(void);

/* 设置是否需要重新连接 */
void WiFi_RequestReconnect(void);

#endif /* WIFI_MANAGER_H */
