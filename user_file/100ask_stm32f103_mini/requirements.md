# 项目需求：100ask_stm32f103_mini

本文件由需求对话阶段的 DeepSeek 结构化摘要生成。代码生成智能体必须优先读取“结构化需求摘要”；原始对话只作为追溯来源，不应反向覆盖摘要里的已确认结论。

## 结构化需求摘要

STM32F103C8T6 通过 USART2 发送 AT 指令控制扩展板 ESP8266 模块，创建 WiFi 热点（SoftAP），在 8080 端口建立 TCP 服务器。客户端连接后可通过 TCP 消息控制板载 LED 亮灭，板载按键可翻转 LED 状态并主动通知客户端。

## 已确认功能需求

1. **ESP8266 初始化**：SoftAP 模式（`AT+CWMODE_CUR=2`）+ WPA2_PSK 加密（`AT+CWSAP_CUR="ESP8266_test_5.19","11111111",5,3`）+ 多连接（`AT+CIPMUX=1`）+ TCP Server 端口 8080（`AT+CIPSERVER=1,8080`）
2. **LED 控制**：PA1（低电平点亮），客户端 TCP 消息 `0`（单字符）→ 灭灯；其他任意内容 → 亮灯
3. **按键翻转**：PA0（按下低电平，10K 上拉），硬件已消抖，下降沿检测 → LED 翻转（亮↔灭），翻转后通过 TCP 发送 `LED:ON` 或 `LED:OFF` 通知已连接客户端
4. **调试日志**：USART1（PA9/PA10，直连 CH340G）输出 printf 调试信息，115200-8N1

## 硬件事实约束

- **芯片**：STM32F103C8T6，LQFP48，ARM Cortex-M3
- **USART2（ESP8266）**：PA2=TX → ESP8266_RXD, PA3=RX → ESP8266_TXD（交叉连接），115200-8N1，NVIC 已启用（抢占优先级 2）
- **USART1（调试日志）**：PA9=TX, PA10=RX，115200-8N1，NVIC 已启用（抢占优先级 3），直连 CH340G
- **LED**：PA1，低电平点亮（灌电流：3V3→D2→R22(10K)→PA1）
- **按键**：PA0，按下低电平，R20(10K) 上拉到 3V3，硬件已消抖
- **ESP8266 RST/EN**：经 P5 接口连接到模块自身 GPIO0/GPIO2，**未连接到 MCU**，MCU 无法软件复位 ESP8266
- **CubeMX 已配 I2C2**：PB10/PB11，本需求不涉及，保留不动
- **时钟**：8MHz HSE 晶振，PLL 由 CubeMX `SystemClock_Config` 管理
- **SWD**：PA13(SWDIO)/PA14(SWCLK)，保留调试

## 接口/协议/参数（ESP8266 AT）

| 项目 | 值 |
|------|-----|
| UART | 115200-8N1，无流控 |
| AT 指令终止符 | `\r\n`（CR LF） |
| AT 响应超时 | ≥ 2s（常规）/ ≥ 5s（CIPSEND 流程） |
| 初始化序列 | `AT` → `AT+CWMODE_CUR=2` → `AT+CWSAP_CUR="ESP8266_test_5.19","11111111",5,3` → `AT+CIPMUX=1` → `AT+CIPSERVER=1,8080` |
| 接收数据格式 | `+IPD,<link_id>,<len>:<data>` |
| 客户端连接 | `<link_id>,CONNECT` |
| 客户端断开 | `<link_id>,CLOSED` |
| 发送数据 | `AT+CIPSEND=<link_id>,<len>` → 等待 `>` → 发送数据体 → 等待 `SEND OK` |
| 通知消息 | `LED:ON`（亮）/ `LED:OFF`（灭），7 字节 |

## 生成文件树

基于 CubeMX 工程 + embedded-agent overlay 增量修改：

```
Core/Inc/board_config.h           # 板级宏：LED_PIN/GPIO, BTN_PIN/GPIO, ESP8266_USART, LOG_USART 等
Core/Inc/debug_log.h              # 调试日志宏/声明（USART1 printf 重定向）
Core/Src/debug_log.c              # 调试日志实现
Core/Inc/ea_bsp/led_bsp.h         # LED BSP：Led_Init/On/Off/Toggle/GetState
Core/Src/ea_bsp/led_bsp.c         # LED BSP 实现（PA1 低电平亮）
Core/Inc/ea_bsp/button_bsp.h      # 按键 BSP：Button_Init/Read/DetectPress
Core/Src/ea_bsp/button_bsp.c      # 按键 BSP 实现（下降沿检测，无软件消抖）
Core/Inc/ea_modules/esp8266_at.h  # ESP8266 AT 驱动：Init/Hotspot/TcpServer/Send/状态机/回调
Core/Src/ea_modules/esp8266_at.c  # ESP8266 AT 驱动实现（USART2 中断接收+环形缓冲+AT 解析）
Core/Inc/ea_modules/led_server.h  # LED TCP 服务器业务逻辑
Core/Src/ea_modules/led_server.c  # 业务逻辑：按键扫描、LED控制、客户端消息处理、通知发送
Core/Inc/driver_api.h             # 统一入口声明
Core/Src/driver_api.c             # Driver_Init()/Driver_Tick()
Core/Inc/main.h                   # USER CODE：include driver_api.h
Core/Src/main.c                   # USER CODE：调用 Driver_Init()、Driver_Tick()
embedded_agent.mk                 # 构建增量：新增源文件及 include 路径
Makefile                          # 最小接入：-include embedded_agent.mk
```

## 模块职责与接口

- **led_bsp**：`Led_Init()` → PA1 推挽输出高电平(灭)；`Led_On()` → PA1=0；`Led_Off()` → PA1=1；`Led_Toggle()` → 翻转；`Led_GetState()` → 返回 1(亮)/0(灭)
- **button_bsp**：`Button_Init()` → PA0 浮空输入；`Button_Read()` → 当前电平(0=按下)；`Button_DetectPress()` → 下降沿检测返回 1 次按下事件（无消抖，依赖硬件）
- **esp8266_at**：`Esp8266_Init()` 发送初始化序列并验证每步 OK；`Esp8266_StartTcpServer(port)`；`Esp8266_Send(link_id, data, len)`；中断接收解析 `+IPD`/`CONNECT`/`CLOSED` 回调业务层。依赖 USART2 中断接收+环形缓冲区
- **led_server**：`LedServer_Init()`；`LedServer_Tick()` 周期性调度（~10ms 调用），处理按键扫描和 ESP8266 接收回调。维护当前客户端 link_id 和 LED 状态。收到 `'0'`(0x30) 灭灯 → 回复 `LED:OFF`，其他内容亮灯 → 回复 `LED:ON`；按键翻转后通知客户端
- **driver_api**：`Driver_Init()` 顺序初始化 debug_log → LED → 按键 → ESP8266 → LED Server；`Driver_Tick()` 调用 `LedServer_Tick()`
- **debug_log**：printf 重定向到 USART1，输出初始化序列和关键事件日志

## 验收标准

1. 上电后手机可搜索到 `ESP8266_test_5.19` 热点，密码 `11111111` 可成功连接
2. TCP 客户端连接 8080 端口后，发送 `0` → LED 灭
3. 发送任意非 `0` 字符（如 `1`、`abc`）→ LED 亮
4. 按下 PA0 按键 → LED 翻转，TCP 客户端收到 `LED:ON` 或 `LED:OFF`
5. 调试串口 USART1（115200）可看到 AT 交互日志和状态变化

## 代码风格约束

- 注释、接口说明、README 使用中文；技术标识符保持原样
- 业务延时、超时使用 SysTick 状态机，禁止主循环 `HAL_Delay` 阻塞
- overlay 层所有新增代码写入 `ea_bsp/`、`ea_modules/`、`driver_api` 等目录，不修改 CubeMX 生成文件（除 main.c USER CODE 最小接入）

## 权威硬件事实来源

- `output/analysis/pin_map.json`
- 代码生成时必须以该文件和 `output/analysis/hardware_knowledge.md` 为硬件事实依据。
- 如果结构化摘要与权威硬件事实冲突，以权威硬件事实为准，并在生成前暴露冲突。

## 工程基座

- 类型：`cubemx_project`
- 工具链：`makefile`
- 说明：已上传可用 CubeMX Makefile/CMake 工程，工程生成阶段优先复制该工程作为 stm32_project 基座。
- 如果类型为 `cubemx_project`，代码生成阶段必须基于用户上传的 CubeMX Makefile/CMake 工程增量修改，不使用 embedded-agent 内置模板重建初始化代码。

## 原始需求对话来源

- `chat_history.jsonl` 保存完整需求对话，用于人工追溯。
- 工程生成阶段默认只以本文件的“结构化需求摘要”和权威硬件事实为主输入，避免重复读取长对话。
