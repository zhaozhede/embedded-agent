#ifndef __BOARD_CONFIG_H
#define __BOARD_CONFIG_H

#ifdef __cplusplus
extern "C" {
#endif

#include "main.h"

/* 板载 LED (User LED D2, Blue) */
#define LED_PORT                     GPIOA
#define LED_PIN                      GPIO_PIN_1

/* 板载按键 (K2 User Key) */
#define KEY_PORT                     GPIOA
#define KEY_PIN                      GPIO_PIN_0

/* 调试日志串口 USART1 (CH340G USB转串口) */
#define DEBUG_UART                   huart1

/* ESP8266 通信串口 USART2 */
#define ESP_UART                     huart2

/* ESP8266 WiFi 热点参数 */
#define ESP_SSID                     "ESP8266_test_5.27"
#define ESP_PASSWORD                 "11111111"
#define ESP_CHANNEL                  1
#define ESP_ECN                      3 /* WPA2_PSK */

/* ESP8266 TCP Server 端口 */
#define ESP_TCP_PORT                 8080

/* AT 命令超时 (ms) */
#define ESP_AT_TIMEOUT_MS            2000

/* 按键消抖参数 (ms) */
#define KEY_SCAN_PERIOD_MS           10
#define KEY_DEBOUNCE_MS              30

/* ESP8266 环形缓冲区大小 */
#define ESP_RX_BUF_SIZE              512

#ifdef __cplusplus
}
#endif

#endif /* __BOARD_CONFIG_H */
