#ifndef __DEBUG_LOG_H__
#define __DEBUG_LOG_H__

#ifdef __cplusplus
extern "C" {
#endif

#include "board_config.h"
#include <stdio.h>

/* 初始化调试日志 (printf重定向到USART1) */
void DebugLog_Init(void);

/* 输出字符串 (用于printf重定向) */
void DebugLog_PutChar(char ch);

#ifdef __cplusplus
}
#endif

#endif /* __DEBUG_LOG_H__ */
