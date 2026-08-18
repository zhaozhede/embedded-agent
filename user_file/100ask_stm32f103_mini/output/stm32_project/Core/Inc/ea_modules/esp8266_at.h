#ifndef __ESP8266_AT_H__
#define __ESP8266_AT_H__

#ifdef __cplusplus
extern "C" {
#endif

#include <stdint.h>
#include "board_config.h"

/* ESP8266 连接状态 */
typedef enum {
    ESP8266_CONN_NONE = 0,     /* 无连接 */
    ESP8266_CONN_CONNECT,      /* 客户端已连接 */
    ESP8266_CONN_CLOSED        /* 客户端已断开 */
} Esp8266_ConnState_t;

/* ESP8266 接收数据回调类型 */
typedef void (*Esp8266_DataCallback_t)(uint8_t link_id, const uint8_t *data, uint16_t len);

/* ESP8266 连接状态回调类型 */
typedef void (*Esp8266_ConnCallback_t)(uint8_t link_id, Esp8266_ConnState_t state);

/* 初始化 ESP8266: 发送AT初始化序列 (SoftAP + TCP Server) */
void Esp8266_Init(void);

/* 周期调用: 处理AT响应、超时、状态机
   应在主循环中以 ~10ms 周期调用 */
void Esp8266_Tick(void);

/* 发送数据到指定客户端 */
uint8_t Esp8266_Send(uint8_t link_id, const uint8_t *data, uint16_t len);

/* 注册数据接收回调 */
void Esp8266_RegisterDataCallback(Esp8266_DataCallback_t cb);

/* 注册连接状态回调 */
void Esp8266_RegisterConnCallback(Esp8266_ConnCallback_t cb);

/* 获取ESP8266是否就绪 (初始化完成) */
uint8_t Esp8266_IsReady(void);

/* USART2 中断接收回调: 由 HAL_UART_RxCpltCallback 调用 */
void Esp8266_UartRxCallback(uint8_t byte);

#ifdef __cplusplus
}
#endif

#endif /* __ESP8266_AT_H__ */
