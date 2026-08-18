#ifndef BOARD_CONFIG_H
#define BOARD_CONFIG_H

#include "main.h"
#include <stdint.h>

/* 外设句柄引用（CubeMX 生成） */
extern UART_HandleTypeDef huart1;
extern UART_HandleTypeDef huart2;
extern UART_HandleTypeDef huart3;
extern I2C_HandleTypeDef hi2c1;

/* ====== 调试串口 ====== */
#define DEBUG_UART            (&huart1)
#define DEBUG_BAUDRATE        115200

/* ====== ESP8266 引脚 ====== */
#define ESP8266_UART          (&huart2)
#define ESP8266_BAUDRATE      115200
#define ESP8266_RST_PORT      GPIOB
#define ESP8266_RST_PIN       GPIO_PIN_1
#define ESP8266_RST_LEVEL_LOW 0
/* 复位低电平持续时间 >= 100ms */
#define ESP8266_RESET_MS      150

/* ====== IMU 串口 ====== */
#define IMU_UART              (&huart3)
#define IMU_BAUDRATE          115200

/* ====== OLED ====== */
#define OLED_I2C              (&hi2c1)
#define OLED_ADDR             0x3C
#define OLED_WIDTH            128
#define OLED_HEIGHT           32

/* ====== LED ====== */
#define LED_PORT              GPIOC
#define LED_PIN               GPIO_PIN_13
#define LED_ON()              HAL_GPIO_WritePin(LED_PORT, LED_PIN, GPIO_PIN_RESET)
#define LED_OFF()             HAL_GPIO_WritePin(LED_PORT, LED_PIN, GPIO_PIN_SET)
#define LED_TOGGLE()          HAL_GPIO_TogglePin(LED_PORT, LED_PIN)

/* ====== 按键 ====== */
#define BTN0_PORT             GPIOA
#define BTN0_PIN              GPIO_PIN_0
#define BTN1_PORT             GPIOA
#define BTN1_PIN              GPIO_PIN_1
#define BTN_DEBOUNCE_MS       20
#define BTN_LONG_PRESS_MS     3000

/* ====== WiFi 凭证 ====== */
#define WIFI_SSID             "nova12"
#define WIFI_PASSWORD         "123454321"
#define TCP_SERVER_IP         "192.168.43.58"
#define TCP_SERVER_PORT        8888

/* ====== 环形缓冲区 ====== */
#define RB_SIZE               2048

/* ====== 缓冲区帧最大长度（原始数据帧最长 0x17=23字节） ====== */
#define IMU_FRAME_MAX_LEN     64

/* ====== AT 命令超时（CWJAP 需较长时间，单独定义） ====== */
#define AT_CMD_TIMEOUT_MS     5000
#define AT_CWJAP_TIMEOUT_MS   15000
#define AT_CMD_RETRY_MAX      3

#endif /* BOARD_CONFIG_H */
