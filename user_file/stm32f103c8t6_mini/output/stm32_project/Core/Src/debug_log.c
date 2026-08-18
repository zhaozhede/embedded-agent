#include "debug_log.h"
#include "board_config.h"
#include "usart.h"

#ifdef BOARD_ENABLE_DEBUG_LOG
#if BOARD_ENABLE_DEBUG_LOG

static char log_buf[256];

void debug_log_init(void)
{
    /* USART1 由 CubeMX MX_USART1_UART_Init 初始化，此处仅做标记 */
    debug_log_puts("\r\n[BOOT] debug_log_init\r\n");
}

void debug_log_puts(const char *str)
{
    if (str == NULL) return;
    size_t len = strlen(str);
    if (len == 0) return;
    HAL_UART_Transmit(&DEBUG_UART, (uint8_t *)str, len, 1000);
}

void debug_log_printf(const char *fmt, ...)
{
    va_list args;
    va_start(args, fmt);
    int len = vsnprintf(log_buf, sizeof(log_buf), fmt, args);
    va_end(args);

    if (len > 0) {
        if ((size_t)len >= sizeof(log_buf)) len = sizeof(log_buf) - 1;
        HAL_UART_Transmit(&DEBUG_UART, (uint8_t *)log_buf, (size_t)len, 1000);
    }
}

#endif
#endif
