#ifndef DEBUG_LOG_H
#define DEBUG_LOG_H

#include "board_config.h"

#ifdef __cplusplus
extern "C" {
#endif

#if BOARD_ENABLE_DEBUG_LOG
/* 初始化调试输出通道；具体 UART 引脚由后续板级配置补齐。 */
void debug_print_init(void);
/* 输出一行短日志，tag 建议使用 BOOT/INIT/STATE/WARN/ERROR。 */
void debug_log(const char *tag, const char *fmt, ...) __attribute__((format(printf, 2, 3)));
#else
/* 关闭调试时使用宏空操作，确保日志字符串参数不会进入最终固件。 */
#define debug_print_init() ((void)0)
#define debug_log(...) ((void)0)
#endif

#ifdef __cplusplus
}
#endif

#endif
