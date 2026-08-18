#include "driver_api.h"
#include "debug_log.h"
#include "app_controller.h"

void Driver_Init(void)
{
    debug_log_init();
    debug_log_puts("\r\n[BOOT] ===== STM32F103C8T6 + ESP8266 灯控系统启动 =====\r\n");
    app_init();
}

void Driver_Tick(void)
{
    app_tick();
}
