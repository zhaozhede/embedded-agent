#ifndef BOARD_CONFIG_H
#define BOARD_CONFIG_H

#include "{{HAL_HEADER}}"

#define BOARD_TARGET_CHIP "{{TARGET_CHIP}}"
#define BOARD_TARGET_PACKAGE "{{TARGET_PACKAGE}}"

/* 默认模板不假设任何板载 LED；原理图确认后再把该开关置为 1。 */
#define BOARD_HAS_STATUS_LED 0
#define BOARD_STATUS_LED_GPIO_PORT GPIOC
#define BOARD_STATUS_LED_PIN GPIO_PIN_13
#define BOARD_STATUS_LED_ACTIVE_LOW 1

/* 调试串口默认关闭，避免模板把未知开发板的串口引脚写死。 */
#define BOARD_HAS_DEBUG_UART 0
#define BOARD_DEBUG_UART_INSTANCE USART1
#define BOARD_DEBUG_UART_BAUDRATE 115200U

/* 主循环调度周期使用 SysTick 定时器 tick，不使用 HAL_Delay 阻塞等待。 */
#define BOARD_DRIVER_TICK_PERIOD_MS 10U

/* DEBUG=0 时，调试日志和状态日志都应在编译期被裁剪。 */
#ifndef DEBUG
#define DEBUG 1
#endif
#ifndef BOARD_ENABLE_DEBUG_LOG
#define BOARD_ENABLE_DEBUG_LOG DEBUG
#endif
#ifndef BOARD_ENABLE_STATE_LOG
#define BOARD_ENABLE_STATE_LOG BOARD_ENABLE_DEBUG_LOG
#endif

#endif
