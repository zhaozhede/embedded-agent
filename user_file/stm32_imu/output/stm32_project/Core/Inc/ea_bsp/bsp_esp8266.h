#ifndef BSP_ESP8266_H
#define BSP_ESP8266_H

#include <stdint.h>
#include <stdbool.h>

/* ESP8266 AT 命令执行结果 */
typedef enum {
    ESP_RESULT_OK = 0,
    ESP_RESULT_BUSY,
    ESP_RESULT_TIMEOUT,
    ESP_RESULT_ERROR,
    ESP_RESULT_READY,      /* 收到 "ready"（上电就绪） */
    ESP_RESULT_CONNECT,    /* TCP 连接成功 */
    ESP_RESULT_IPD,        /* 收到 +IPD 数据 */
} ESP_Result_t;

/* ESP8266 工作状态 */
typedef enum {
    ESP_STATE_RESETTING = 0,
    ESP_STATE_WAIT_READY,
    ESP_STATE_IDLE,
    ESP_STATE_CMD_SENDING,
    ESP_STATE_CMD_WAITING,
    ESP_STATE_TRANSPARENT,
} ESP_State_t;

/* 初始化 ESP8266（UART2 IDLE 中断接收已由 CubeMX 配置） */
void ESP8266_Init(void);

/* 每个 tick 调用一次，驱动 AT 命令状态机和接收解析 */
void ESP8266_Tick(void);

/* 硬件复位：PB1 拉低 >=100ms 再拉高 */
void ESP8266_HardReset(void);

/* 发送 AT 命令（非阻塞），返回 ESP_RESULT_OK 表示命令已排队发送 */
ESP_Result_t ESP8266_SendCmd(const char *cmd);

/* 发送 AT 命令并指定超时（毫秒），CWJAP 等长耗时命令使用 */
ESP_Result_t ESP8266_SendCmdTimeout(const char *cmd, uint32_t timeout_ms);

/* 在发送新命令前等待 ESP8266 空闲（清理残留响应） */
void ESP8266_WaitIdle(void);

/* 获取当前 AT 命令执行状态 */
ESP_Result_t ESP8266_GetCmdResult(void);

/* 获取 AT 命令响应文本（不含 \r\n），需在 GetCmdResult 返回 OK/ERROR 后调用 */
const char *ESP8266_GetResponse(void);

/* 进入透传模式（内部状态切换，用于标记当前在透传状态） */
void ESP8266_SetTransparentMode(void);

/* 退出透传模式 */
void ESP8266_ExitTransparentMode(void);

/* 检查是否在透传模式 */
bool ESP8266_IsTransparent(void);

/* 透传模式下发送数据到服务器（非阻塞，使用 DMA TX） */
/* 返回 0 成功排队，-1 忙 */
int ESP8266_SendTransparent(const uint8_t *data, uint16_t len);

/* 获取透传模式下接收到的数据 */
/* 返回读取到的字节数，0 表示无数据 */
uint16_t ESP8266_ReadTransparent(uint8_t *buf, uint16_t max_len);

/* 获取当前 ESP8266 状态 */
ESP_State_t ESP8266_GetState(void);

#endif /* BSP_ESP8266_H */
