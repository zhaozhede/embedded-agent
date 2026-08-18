#include "driver_api.h"
#include "debug_log.h"
#include "ea_bsp/led_bsp.h"
#include "ea_bsp/button_bsp.h"
#include "ea_modules/esp8266_at.h"
#include "ea_modules/led_server.h"

void Driver_Init(void)
{
    /* 1. 调试日志初始化 */
    DebugLog_Init();

    /* 2. LED 初始化 */
    Led_Init();
    DEBUG_PRINTF("LED 初始化完成\r\n");

    /* 3. 按键初始化 */
    Button_Init();
    DEBUG_PRINTF("按键初始化完成\r\n");

    /* 4. ESP8266 初始化 (发送AT序列) */
    Esp8266_Init();

    /* 5. LED Server 初始化 */
    LedServer_Init();

    DEBUG_PRINTF("驱动初始化完成\r\n");
}

void Driver_Tick(void)
{
    /* ESP8266 状态机驱动 */
    Esp8266_Tick();

    /* LED Server 状态机驱动 */
    LedServer_Tick();
}
