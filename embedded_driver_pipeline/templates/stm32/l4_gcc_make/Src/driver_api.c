#include "driver_api.h"

#include "board_config.h"

void Driver_Init(void)
{
    /*
     * 模板阶段只提供稳定的业务入口。
     * 具体 GPIO、UART、SPI、I2C 等配置由原理图解析结果驱动后续增量修改。
     */
}

void Driver_Tick(void)
{
    /*
     * 周期调度入口由 main.c 的 SysTick 差值定时调用。
     * 业务模块应在这里推进状态机，禁止使用长时间阻塞延时。
     */
}

const char *Driver_Describe(void)
{
    return "{{FAMILY_TOKEN}} minimal template base";
}
