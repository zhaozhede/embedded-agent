#include "debug_log.h"
#include "board_config.h"
#include <stdarg.h>
#include <string.h>
#include <stdio.h>

static char dbg_buf[256];

void DebugLog_Init(void)
{
    /* USART1 由 CubeMX 初始化，无需额外配置 */
}

#if BOARD_ENABLE_DEBUG_LOG

static void dbg_putc(char c)
{
    HAL_UART_Transmit(DEBUG_UART, (uint8_t *)&c, 1, 100);
}

static void dbg_puts(const char *s)
{
    while (*s) {
        dbg_putc(*s++);
    }
}

void DebugLog_Printf(const char *fmt, ...)
{
    va_list args;
    va_start(args, fmt);
    int len = vsnprintf(dbg_buf, sizeof(dbg_buf), fmt, args);
    va_end(args);

    if (len > 0) {
        if ((size_t)len >= sizeof(dbg_buf)) {
            len = sizeof(dbg_buf) - 1;
        }
        dbg_buf[len] = '\0';
        dbg_puts(dbg_buf);
    }
}

void DebugLog_HexDump(const uint8_t *buf, uint16_t len)
{
    for (uint16_t i = 0; i < len; i++) {
        char hex[4];
        snprintf(hex, sizeof(hex), "%02X ", buf[i]);
        dbg_puts(hex);
    }
    dbg_puts("\r\n");
}

/* 为 printf/puts 系列函数提供底层 USART1 输出 */
int __io_putchar(int ch)
{
    HAL_UART_Transmit(DEBUG_UART, (uint8_t *)&ch, 1, 100);
    return ch;
}

#endif /* BOARD_ENABLE_DEBUG_LOG */
