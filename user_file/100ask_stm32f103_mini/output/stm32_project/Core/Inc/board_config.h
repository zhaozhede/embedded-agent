#ifndef __BOARD_CONFIG_H__
#define __BOARD_CONFIG_H__

#ifdef __cplusplus
extern "C" {
#endif

#include "stm32f1xx_hal.h"

/* CubeMX 初始化的串口句柄 (定义在 usart.c) */
extern UART_HandleTypeDef huart1;
extern UART_HandleTypeDef huart2;

/* ==================== LED 配置 ==================== */
/* PA1, 低电平点亮 (灌电流: 3V3→D2→R22(10K)→PA1) */
#define LED_GPIO_PORT           GPIOA
#define LED_GPIO_PIN            GPIO_PIN_1
#define LED_ON_LEVEL            GPIO_PIN_RESET   /* 低电平亮 */
#define LED_OFF_LEVEL           GPIO_PIN_SET     /* 高电平灭 */

/* ==================== 按键配置 ==================== */
/* PA0, 按下低电平, R20(10K)上拉到3V3, 硬件已消抖 */
#define BUTTON_GPIO_PORT        GPIOA
#define BUTTON_GPIO_PIN         GPIO_PIN_0
#define BUTTON_PRESSED_LEVEL    GPIO_PIN_RESET   /* 按下为低电平 */

/* ==================== ESP8266 串口配置 ==================== */
/* USART2: PA2=TX→ESP8266_RXD, PA3=RX→ESP8266_TXD, 115200-8N1 */
#define ESP8266_UART            huart2
#define ESP8266_UART_BAUD       115200

/* AT指令超时 (ms) */
#define ESP8266_AT_TIMEOUT_MS   2000u
#define ESP8266_CIPSEND_TIMEOUT_MS  5000u

/* 环形缓冲区大小 */
#define ESP8266_RX_BUF_SIZE     1024u

/* AT指令发送缓冲区 */
#define ESP8266_TX_BUF_SIZE     256u

/* TCP服务器端口 */
#define ESP8266_TCP_PORT        8080u

/* WiFi AP 参数 */
#define ESP8266_AP_SSID         "ESP8266_test_5.19"
#define ESP8266_AP_PASSWORD     "11111111"
#define ESP8266_AP_CHANNEL      5
#define ESP8266_AP_ENC          3  /* WPA2_PSK */

/* ==================== 调试日志串口配置 ==================== */
/* USART1: PA9=TX, PA10=RX, 115200-8N1, 直连CH340G */
#define LOG_UART                huart1
#define LOG_UART_BAUD           115200

/* ==================== 调试日志开关 ==================== */
/* 1=开启, 0=关闭 */
#define DEBUG_LOG_ENABLE        1

#if DEBUG_LOG_ENABLE
#define DEBUG_PRINTF(fmt, ...)  printf("[DEBUG] " fmt, ##__VA_ARGS__)
#else
#define DEBUG_PRINTF(fmt, ...)  ((void)0)
#endif

#ifdef __cplusplus
}
#endif

#endif /* __BOARD_CONFIG_H__ */
