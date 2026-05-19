---
name: stm32-hal-ll-cube-safety
description: STM32 HAL/LL/Cube 工程代码生成规则，适用于基于 STM32Cube HAL/LL、CMSIS 和 Makefile 的 STM32 项目。
---

# STM32 HAL/LL/Cube 规则

本层建立在通用嵌入式 C 和 ARM Cortex-M/CMSIS 规则之上。具体 STM32 系列、引脚、外设和业务功能必须来自项目上下文文件。

## 权威依据

- STM32Cube MCU/MPU packages 官方入口: https://www.st.com/en/embedded-software/stm32cube-mcu-mpu-packages.html
- ST STM32Cube HAL/LL 官方文档入口: https://dev.st.com/stm32cube-docs/
- STM32Cube HAL/LL 驱动文档示例入口: https://dev.st.com/stm32cube-docs/stm32c5xx-hal-drivers/2.0.0/en/docs/overview/ll_drivers.html

## 生成规则

- 不修改 `ThirdParty/STM32Cube`。需要确认接口时只读相关 HAL/LL/CMSIS 头文件、源文件或示例。
- 如果 `project_base.type=cubemx_project`，当前工程来自用户上传的 CubeMX Makefile/CMake 工程。必须保留 CubeMX 初始化基座，只做业务模块、统一入口、日志和构建入口的必要增量修改。
- CubeMX 基座模式下不要强行套用 embedded-agent 内置模板目录；新增 BSP 默认放入 `Core/Inc/ea_bsp/`、`Core/Src/ea_bsp/`，新增业务模块默认放入 `Core/Inc/ea_modules/`、`Core/Src/ea_modules/`。
- `stm32xxxx_hal_conf.h` 必须启用实际用到的 HAL 模块；Makefile 必须编译对应 HAL 源文件和项目新增源文件。
- 初始化顺序保持清晰：`HAL_Init`、系统时钟、GPIO、DMA、外设、业务模块。依赖波特率、tick 或 DMA 的模块必须在依赖项之后初始化。
- `main.c` 保持短小，只做系统初始化、`Driver_Init`、主循环调度和错误出口；业务和外设封装放在项目约定模块目录。内置模板使用 `Inc/modules/`、`Src/modules/`；CubeMX 基座使用 `Core/Inc/ea_modules/`、`Core/Src/ea_modules/`。
- 全局 HAL handle、DMA handle、环形缓冲和回调共享状态必须归属清楚，不能在多个源文件中重复定义。
- IRQ handler 必须调用对应 `HAL_xxx_IRQHandler` 或明确使用 LL 清标志；HAL callback 保持短小，只投递事件或搬运字节。
- 使用 `HAL_UARTEx_ReceiveToIdle_DMA` 或空闲中断接收时，必须成套确认 GPIO 复用、DMA 初始化、DMA IRQ/NVIC、USART IRQ/NVIC、`HAL_UART_IRQHandler`、`HAL_UARTEx_RxEventCallback` 和重新 arm 接收。IRQ handler 不得手动调用业务解析 callback，避免同一帧被处理两次。
- 串口调试和业务串口要分离。若共用物理串口，必须在需求文档中明确，且日志不能破坏业务协议。
- 需要断连缓存业务数据时，优先使用长度受控的整帧 FIFO/队列；字节环形缓冲只能作为接收缓存，不应直接承担待发送帧队列。
- 延时、超时和周期任务必须使用 SysTick 定时器 tick、`HAL_GetTick` 差值或必要的 TIM 状态机；禁止在 ISR、回调、协议解析和主循环关键路径中新增阻塞式 `HAL_Delay` 或忙等延时。
- 已存在的 `board_config.h` 中 Wi-Fi、服务器、串口波特率、设备地址等部署参数视为用户当前配置；除非需求文档明确要求，不要用默认值覆盖。
- STM32 源码注释、接口说明和 README 必须使用中文，说明时钟、GPIO alternate function、NVIC、DMA、状态机和错误处理的关键依据。
- Debug 日志必须受 `DEBUG`、`APP_DEBUG` 或同类宏控制，发布关闭日志时不能删除代码、不能影响状态机和通信时序。
- 生成工程完成前必须运行构建命令；CubeMX Makefile 默认使用 `make all`。构建失败必须按错误文件和行号最小修改，不能重写全工程。

## 审查清单

- HAL 模块宏、源文件、头文件 include path 和 Makefile 是否一致。
- GPIO alternate function、时钟使能、NVIC 使能和 IRQ handler 是否成套出现。
- 串口 ReceiveToIdle/DMA 是否只在 HAL callback 中投递事件并重新 arm，IRQ handler 是否避免重复调用业务解析。
- 新增 `Src/modules/*.c` 或 `Core/Src/ea_modules/*.c` 是否已加入 Makefile/`embedded_agent.mk` 构建。
- Debug 关闭后是否还有必要的错误返回和状态处理。
