---
name: stm32-hal-ll-cube
description: 生成 STM32 HAL/LL/Cube 固件，保持 Cube 厂商代码只读，并保证项目代码结构清晰、可维护。
---

# STM32 HAL/LL/Cube 规则

编写 STM32 工程时使用这个技能。

- 不要修改 `ThirdParty/STM32Cube`。只有在确认 HAL/CMSIS 接口、宏定义或示例用法时才读取它。
- 适配新开发板或新 STM32 系列前，先调用 `embedded_project_context`，并把 `board_profile.json` 和 `mcu_capability.json` 作为平台事实。不要复用其他开发板的时钟、链接脚本、启动文件、UART 或引脚默认值。
- 如果 `project_base.type=cubemx_project`，当前工程来自用户上传的 CubeMX Makefile/CMake 工程。保留 CubeMX 初始化基座；新增 BSP 默认放入 `Core/Inc/ea_bsp/`、`Core/Src/ea_bsp/`，新增业务模块默认放入 `Core/Inc/ea_modules/`、`Core/Src/ea_modules/`。
- CubeMX 原生工程不会包含 `embedded_agent.mk`。CubeMX 基座模式下开始改代码前必须调用 `embedded_ensure_overlay`；如果手动操作，则创建 `embedded_agent.mk` 并在主 `Makefile` 中加入 `-include embedded_agent.mk`。
- CubeMX 基座模式下新增 `.c` 文件优先纳入 `embedded_agent.mk`，不要直接维护 CubeMX 主 Makefile 的业务源文件清单；保留 `embedded-agent managed commands begin/end` 托管命令块。
- CubeMX 基座模式下不要随意重写 `.ioc`、`SystemClock_Config`、`MX_*_Init`、启动文件、链接脚本、HAL conf 或 `Drivers/`。必须修改时先说明构建/需求触发原因，并保持最小 diff。
- `stm32xxxx_hal_conf.h`、Makefile 源文件列表、include 路径和实际启用的 HAL 模块必须一致。
- 初始化顺序必须清晰：`HAL_Init`、系统时钟、GPIO、DMA、外设，然后是应用模块。
- 保持 `Src/main.c` 短小：HAL 初始化、时钟初始化、`Driver_Init`、主循环中调用驱动 tick/process 函数，以及错误陷阱。
- 业务模块放在项目自有文件中：内置模板使用 `Inc/modules/<module>.h` 和 `Src/modules/<module>.c`；CubeMX 基座使用 `Core/Inc/ea_modules/<module>.h` 和 `Core/Src/ea_modules/<module>.c`。
- 全局 HAL 句柄、DMA 句柄、环形缓冲区和回调共享状态必须只有一个源文件拥有。
- 中断处理函数应调用匹配的 `HAL_xxx_IRQHandler`，或明确使用 LL 标志位处理。HAL 回调必须短小。
- 使用 `HAL_UARTEx_ReceiveToIdle_DMA` 或空闲中断接收时，必须成套确认 GPIO 复用、DMA 初始化、DMA IRQ/NVIC、USART IRQ/NVIC、`HAL_UART_IRQHandler`、`HAL_UARTEx_RxEventCallback` 和重新 arm 接收。IRQ handler 不得手动调用业务解析 callback，避免同一帧被处理两次。
- ESP8266/AT 模块的 `+IPD,<link_id>,<len>:<payload>` 是长度前缀字节流，不能等待 `\r\n` 后再按文本行解析；读到 `:` 后必须按声明长度收满 payload。第一条携带 payload 的 `+IPD` 必须同时完成建链和业务处理，不能被 WAIT_CLIENT/RUNNING 状态切换吞掉。
- ESP8266 `CIPMUX=1` 多连接模式下合法 `link_id` 包含 0，禁止用 0 表示无连接；使用 0xFF、负值或单独 valid 标志。
- 延时、超时和周期任务必须使用 SysTick 定时器 tick、`HAL_GetTick` 差值或必要的 TIM 状态机。避免在主循环路径中使用 `HAL_Delay`，禁止在 ISR、回调和协议解析中使用阻塞延时。
- 禁止在业务路径中用 `while` 忙等 DMA 计数器、UART/I2C/SPI 状态、外设 flag 或 `HAL_GetTick()` 超时；ESP8266/AT 命令、硬件复位、联网、发送都必须拆成非阻塞状态机步骤，每次 tick 快速返回。
- 需要断连缓存业务数据时，优先使用长度受控的整帧 FIFO/队列；字节环形缓冲只能作为接收缓存，不应直接承担待发送帧队列。
- 已存在的 `board_config.h` 中 Wi-Fi、服务器、串口波特率、设备地址等部署参数视为用户当前配置；除非需求文档明确要求，不要用默认值覆盖。
- 如果需求包含按键/用户键/GPIO 输入交互，按键事件必须输出稳定日志，推荐 `[BUTTON] name=<key> event=<press|release|long>`，便于自动烧录后的交互式串口验证。
- 按键扫描、GPIO 输入轮询或 EXTI 事件处理必须作为本地输入链路持续运行，不能只放在网络已连接、协议运行态或某个外设初始化完成后的分支里；本地 LED 翻转、页面切换、启动/暂停等动作必须先本地生效，网络通知只作为附加动作。
- 按键事件处理函数只能投递请求、更新本地状态或切换轻量页面；不要直接执行可能阻塞的复位、AT 命令、联网、串口发送、大块显示刷新。连续按键和长按必须不会卡住主循环。
- 源码注释、接口说明和 README 必须使用中文，说明时钟、GPIO alternate function、NVIC、DMA、状态机和错误处理的关键依据。
- 调试 UART 和业务 UART 不能互相污染。如果必须共用，需求文档必须明确说明。
- 修改 STM32 源码或 Makefile 后，必须运行构建验证；CubeMX Makefile 默认使用 `make all`。

主要参考：ST STM32Cube MCU 软件包和 STM32Cube HAL/LL 驱动文档。
