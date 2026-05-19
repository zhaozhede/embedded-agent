---
name: stm32-rtos
description: 生成或修复 STM32 FreeRTOS/CMSIS-RTOS2 工程时使用，约束 driver/app 分层、ISR API、SysTick、tickless idle 和 task 资源。
---

# STM32 RTOS 工程规则

只有 `rtos_profile.enabled=true` 时才按本技能生成 RTOS 工程。没有 RTOS profile 时，按裸机工程处理，不要自行引入 RTOS。

- 先读取 `rtos_profile.json`、`power_profile.json`、`resource_budget.json` 和已有 RTOS 配置文件。
- driver 层不得依赖具体 RTOS；app 层负责 task、queue、timer、event、mutex 和外设 owner 策略。
- RTOS 对象创建集中在 `app_tasks.c`、`rtos_app.c` 或项目约定的应用层文件中。
- ISR 必须短小，不能 printf、阻塞 I/O、复杂解析或 `HAL_Delay`。
- ISR 中只能使用 `FromISR` 版本 API，并在需要时使用正确 yield 机制。
- scheduler 启动后禁止应用层调用 `HAL_Delay`。
- FreeRTOS 使用 SysTick 时，HAL timebase 应改为 TIM6/TIM7 或自定义 timer。
- 周期任务使用 `vTaskDelayUntil`、`osDelayUntil` 或软件定时器。
- 低功耗 RTOS 项目应启用 tickless idle，或在 README 中说明不能启用的原因。
- 默认开启 `configASSERT`、stack overflow hook、malloc failed hook，并提供 stack high water mark 检查方法。
