---
name: arm-cortex-m-cmsis
description: 生成符合 CMSIS 习惯的 ARM Cortex-M 固件，覆盖启动文件、中断、NVIC、SysTick 和寄存器访问规则。
---

# ARM Cortex-M / CMSIS 规则

编写 Cortex-M 固件和 STM32 工程时使用这个技能。

- 使用芯片设备头文件、CMSIS 命名、IRQn 定义和 CMSIS 内联函数。不要猜测异常号、SCB 地址或 NVIC 位位置。
- 启动文件、向量表、链接脚本、目标宏和 `target_chip` 必须描述同一个 MCU。
- 中断处理函数必须短小。不要在中断上下文中使用 `printf`、`HAL_Delay`、长循环、复杂协议解析或阻塞式 I/O。
- 中断处理函数只清除或分发硬件事件；协议状态机应下放到主循环或调度任务中处理。
- 当 SysTick、UART、DMA、定时器或协议超时互相影响时，必须有意识地设置中断优先级。
- 修改内核控制、NVIC、内存映射或低功耗状态后，如果 CMSIS 或芯片参考手册要求，必须使用数据/指令屏障。
- 保留有用的 HardFault/assert 可观测性，例如最小日志、LED 模式或方便调试器停住的陷阱。

主要参考：Arm CMSIS-Core 官方文档。
