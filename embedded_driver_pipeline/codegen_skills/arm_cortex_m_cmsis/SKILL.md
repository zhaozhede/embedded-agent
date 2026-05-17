---
name: arm-cortex-m-cmsis-safety
description: ARM Cortex-M 和 CMSIS-Core 固件代码生成规则，适用于使用 CMSIS 启动文件、NVIC、中断和内核寄存器的 MCU 项目。
---

# ARM Cortex-M/CMSIS 规则

本层建立在通用嵌入式 C 规则之上。不得绕过 CMSIS 随意硬编码内核寄存器、异常号或 NVIC 行为。

## 权威依据

- Arm CMSIS-Core 官方文档: https://arm-software.github.io/CMSIS_6/latest/Core/index.html
- CMSIS 通用文档入口: https://arm-software.github.io/CMSIS_6/latest/General/index.html
- Arm Developer 文档入口: https://developer.arm.com/documentation

## 生成规则

- 使用设备头文件和 CMSIS 提供的类型、IRQn、寄存器结构体、内核 intrinsic，不自行猜测异常号、NVIC 位号或 SCB 地址。
- 启动文件、vector table、`SystemInit`、链接脚本和目标芯片必须匹配；发现模板和 `target_chip` 不一致时先报错或修正模板，不继续生成假设代码。
- 中断优先级必须有意设置。涉及 SysTick、串口、DMA、定时器时，要避免长 ISR、优先级反转和在 ISR 中调用阻塞函数。
- ISR 中只做必要搬运、清标志、投递事件；不要在 ISR 中执行 printf、长循环、HAL_Delay、复杂解析或可能阻塞的协议流程。
- 修改 NVIC、SCB、SysTick、低功耗、时钟或内存映射相关逻辑时，按 CMSIS/芯片手册需要使用合适的数据和指令同步屏障。
- 访问外设寄存器、状态位和 ISR 共享标志时，不能把硬件状态缓存成普通变量后反复使用。
- 主循环和中断之间传递多字节计数、环形缓冲读写指针或状态组合时，要保证读写顺序和临界区一致。
- Fault、HardFault 或断言路径必须保留最小可观测信息，至少能通过日志、LED 或断点定位到故障来源。

## 审查清单

- IRQ 名称、handler 名称、HAL/CMSIS 回调是否和芯片启动文件一致。
- ISR 是否短小、无阻塞、无复杂字符串处理。
- 系统时钟、SysTick 和调度 tick 是否被重复初始化或错误覆盖。
- 启动文件、链接脚本、宏定义和编译器 flags 是否匹配同一芯片。
