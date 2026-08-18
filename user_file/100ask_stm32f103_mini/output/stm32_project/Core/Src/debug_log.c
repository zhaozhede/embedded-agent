#include "debug_log.h"
#include "board_config.h"

/* 重定向printf的底层输出函数 */
int _write(int file, char *ptr, int len)
{
    (void)file;
    for (int i = 0; i < len; i++) {
        if (ptr[i] == '\n') {
            /* 换行前补回车 */
            char cr = '\r';
            HAL_UART_Transmit(&LOG_UART, (uint8_t *)&cr, 1, 10);
        }
        HAL_UART_Transmit(&LOG_UART, (uint8_t *)&ptr[i], 1, 10);
    }
    return len;
}

void DebugLog_Init(void)
{
    /* USART1 已由 CubeMX MX_USART1_UART_Init() 初始化 */
    DEBUG_PRINTF("调试日志初始化完成, USART1 %d-8N1\r\n", LOG_UART_BAUD);
}
