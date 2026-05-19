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
    RCC_OscInitTypeDef osc = {0};
    RCC_ClkInitTypeDef clk = {0};

    /* F1 模板默认使用内部 HSI，不假设开发板一定焊接外部晶振。 */
    osc.OscillatorType = RCC_OSCILLATORTYPE_HSI;
    osc.HSIState = RCC_HSI_ON;
    osc.HSICalibrationValue = RCC_HSICALIBRATION_DEFAULT;
    osc.PLL.PLLState = RCC_PLL_NONE;
    if (HAL_RCC_OscConfig(&osc) != HAL_OK) {
        Error_Handler();
    }

    clk.ClockType = RCC_CLOCKTYPE_HCLK | RCC_CLOCKTYPE_SYSCLK | RCC_CLOCKTYPE_PCLK1 | RCC_CLOCKTYPE_PCLK2;
    clk.SYSCLKSource = RCC_SYSCLKSOURCE_HSI;
    clk.AHBCLKDivider = RCC_SYSCLK_DIV1;
    clk.APB1CLKDivider = RCC_HCLK_DIV1;
    clk.APB2CLKDivider = RCC_HCLK_DIV1;
    if (HAL_RCC_ClockConfig(&clk, FLASH_LATENCY_0) != HAL_OK) {
        Error_Handler();
    }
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
