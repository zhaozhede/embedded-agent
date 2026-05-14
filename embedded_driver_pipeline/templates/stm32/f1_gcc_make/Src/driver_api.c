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
}

const char *Driver_Describe(void)
{
    return "STM32F1 minimal template base";
}
