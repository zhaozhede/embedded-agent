#ifndef __DEBUG_LOG_H
#define __DEBUG_LOG_H

#ifdef __cplusplus
extern "C" {
#endif

#include <stdio.h>
#include <string.h>
#include <stdarg.h>

/* 调试日志编译开关：通过 embedded_agent.mk 的 BOARD_ENABLE_DEBUG_LOG 宏控制 */
#ifdef BOARD_ENABLE_DEBUG_LOG
#if BOARD_ENABLE_DEBUG_LOG

void debug_log_init(void);
void debug_log_puts(const char *str);
void debug_log_printf(const char *fmt, ...);

#else

static inline void debug_log_init(void) {}
static inline void debug_log_puts(const char *str) { (void)str; }
static inline void debug_log_printf(const char *fmt, ...) { (void)fmt; }

#endif
#else

static inline void debug_log_init(void) {}
static inline void debug_log_puts(const char *str) { (void)str; }
static inline void debug_log_printf(const char *fmt, ...) { (void)fmt; }

#endif

#ifdef __cplusplus
}
#endif

#endif /* __DEBUG_LOG_H */
