#include "debug_log.h"

#if BOARD_ENABLE_DEBUG_LOG

void debug_print_init(void)
{
    /*
     * 模板阶段不假设调试串口引脚。
     * 代码生成智能体根据 board_profile.json、pin_map.json 和原理图确认后，
     * 再在这里接入 UART/printf 输出。
     */
}

void debug_log(const char *tag, const char *fmt, ...)
{
    /* 未接入真实串口前保持无害空实现；后续生成代码必须替换成真实输出。 */
    (void)tag;
    (void)fmt;
}

#endif
