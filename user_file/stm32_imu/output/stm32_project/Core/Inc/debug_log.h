#ifndef DEBUG_LOG_H
#define DEBUG_LOG_H

#include <stdint.h>
#include <stddef.h>

/* 调试输出宏开关，由 embedded_agent.mk 中的 DEBUG 控制 */
#ifndef BOARD_ENABLE_DEBUG_LOG
#define BOARD_ENABLE_DEBUG_LOG 1
#endif

void DebugLog_Init(void);

#if BOARD_ENABLE_DEBUG_LOG
void DebugLog_Printf(const char *fmt, ...);
void DebugLog_HexDump(const uint8_t *buf, uint16_t len);
#define LOG_INFO(fmt, ...)    DebugLog_Printf("[INFO] " fmt "\r\n", ##__VA_ARGS__)
#define LOG_ERROR(fmt, ...)   DebugLog_Printf("[ERROR] " fmt "\r\n", ##__VA_ARGS__)
#define LOG_WARN(fmt, ...)    DebugLog_Printf("[WARN] " fmt "\r\n", ##__VA_ARGS__)
#define LOG_HEX(buf, len)     DebugLog_HexDump(buf, len)
#else
#define LOG_INFO(fmt, ...)
#define LOG_ERROR(fmt, ...)
#define LOG_WARN(fmt, ...)
#define LOG_HEX(buf, len)
#endif

#endif /* DEBUG_LOG_H */
