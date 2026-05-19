---
name: stm32-rtos-safety
description: STM32 FreeRTOS/CMSIS-RTOS2 工程代码生成规则，适用于 rtos_profile.enabled=true 的项目。
---

# STM32 RTOS 工程规则

只有 `rtos_profile.enabled=true` 时才按本层生成 RTOS 工程。没有 RTOS profile 时，按裸机工程处理，不要自行引入 FreeRTOS 或 CMSIS-RTOS2。

## 必须先读取

- `requirements.md`
- `rtos_profile.json`
- `contracts/rtos_contract.json`
- `power_profile.json`
- `resource_budget.json`
- `FreeRTOSConfig.h` 或 CMSIS-RTOS2 配置文件（如果工程已有）

## 分层规则

- driver 层不得依赖具体 RTOS；驱动模块通过非阻塞 API、状态机、回调或事件标志暴露能力。
- app 层负责 task、queue、timer、event、mutex 和外设 owner 策略。
- RTOS 对象创建集中在 `app_tasks.c`、`rtos_app.c` 或项目约定的应用层文件中。
- `main.c` 只负责 `HAL_Init`、`SystemClock_Config`、板级初始化、驱动初始化和 `App_Start/RTOS_Start`。

## ISR 和 callback

- ISR 必须短小，不做复杂解析、printf、阻塞 I/O 或 `HAL_Delay`。
- ISR 中只能使用 `FromISR` 版本 API，并在需要时使用正确的 yield 机制。
- callback 中只允许清标志、搬运少量数据、通知 task。
- 调用 RTOS API 的中断优先级必须符合 `configLIBRARY_MAX_SYSCALL_INTERRUPT_PRIORITY` 规则。

## 时间基准

- scheduler 启动后禁止应用层调用 `HAL_Delay`。
- FreeRTOS 使用 SysTick 时，HAL timebase 应改为 TIM6/TIM7 或自定义 timer；不能同时让 HAL 和 RTOS 争用 SysTick。
- 周期任务必须使用 `vTaskDelayUntil`、`osDelayUntil` 或软件定时器。
- 低功耗 RTOS 项目应启用 tickless idle，或在 README 中解释不能启用的原因。

## 资源与可靠性

- 关键 task、queue、timer 默认静态分配。
- 每个外设必须有 owner task 或明确互斥策略。
- 默认开启 `configASSERT`、stack overflow hook、malloc failed hook。
- 必须提供 task stack high water mark 检查或报告方法。
