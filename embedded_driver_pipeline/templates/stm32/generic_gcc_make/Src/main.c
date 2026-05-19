#include "main.h"
#include "board_config.h"
#include "driver_api.h"

static void SystemClock_Config(void);
static void Error_Handler(void);

int main(void)
{
    /* HAL_Init 会配置 SysTick，后续用 tick 差值做非阻塞周期调度。 */
    HAL_Init();
    SystemClock_Config();
    Driver_Init();

    uint32_t last_driver_tick = HAL_GetTick();

    while (1) {
        uint32_t now = HAL_GetTick();

        /* 不使用 HAL_Delay 阻塞主循环，避免影响串口接收和状态机推进。 */
        if ((uint32_t)(now - last_driver_tick) >= BOARD_DRIVER_TICK_PERIOD_MS) {
            last_driver_tick = now;
            Driver_Tick();
        }

        /* 等待下一次 SysTick 或外设中断唤醒，降低空转功耗。 */
        __WFI();
    }
}

static void SystemClock_Config(void)
{
    /*
     * 模板阶段保持复位默认时钟，避免把具体开发板晶振和 PLL 写死。
     * 需求确认后再按 board_profile.json 和原理图增量补齐。
     */
}

void SysTick_Handler(void)
{
    HAL_IncTick();
}

static void Error_Handler(void)
{
    /* 模板阶段进入安全停机；具体项目可在调试日志接入后补充错误码输出。 */
    __disable_irq();
    while (1) {
    }
}
