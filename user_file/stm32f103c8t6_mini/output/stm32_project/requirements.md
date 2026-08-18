<!-- embedded-agent synced requirements: do not edit -->
# embedded-agent 需求文档同步副本

本文件由 embedded-agent 在打开代码智能体时从项目根目录 `requirements.md` 同步到 STM32 工程目录。
请把它当作只读输入；需求变更应回到 Web 界面的需求对话重新确认。

# 项目需求：stm32f103c8t6_mini

本文件由需求对话阶段的 DeepSeek 结构化摘要生成。代码生成智能体必须优先读取“结构化需求摘要”；原始对话只作为追溯来源，不应反向覆盖摘要里的已确认结论。

## 结构化需求摘要

项目目标：基于 STM32F103C8T6 + ESP8266（AT 固件）实现 WiFi 热点 TCP 服务器灯控系统。ESP8266 开启 SoftAP 热点（SSID=ESP8266_test_5.27，密码=11111111）、在 8080 端口建立 TCP Server（多连接 CIPMUX=1）。客户端通过 Wi-Fi 发送指令控制板载 LED；板载按键可翻转 LED 状态并主动通知当前客户端。

已确认功能需求：
1. ESP8266 开启 WiFi 热点：SSID="ESP8266_test_5.27"，密码="11111111"，加密 WPA2_PSK（AT+CWSAP_CUR 参数 3），通道 1
2. ESP8266 在 8080 端口建立 TCP 服务器，CIPMUX=1 多连接模式
3. 客户端消息处理：精确匹配单字节 ASCII '0'（0x30）→ LED 灭（PA1=HIGH）；收到任何其他内容（含含空格、换行、多字节等）→ LED 亮（PA1=LOW）
4. 按键 PA0 按下（下降沿、消抖后）→ LED 状态翻转；翻转后主动向当前连接的客户端发送 "LED:ON"（灯亮）或 "LED:OFF"（灯灭），不含换行符
5. 客户端断线后 TCP Server 保持监听，不主动重连，等待新客户端接入
6. 所有超时、轮询、消抖、状态机基于 HAL_GetTick() 实现，主循环不阻塞

硬件事实约束（全部来自 pin_map.json + CubeMX IOC）：
- MCU: STM32F103C8T6, LQFP48, Cortex-M3
- LED: PA1, active_low（3V3→D2→R22→PA1，GPIO=0 点亮，GPIO=1 熄灭）
- KEY: PA0, active_low（R20 10K 上拉至 3V3，按下接地，消抖后下降沿检测）
- ESP8266: 通过扩展板 P5 连接 USART2（PA2=TX→模块 RXD, PA3=RX→模块 TXD），波特率 115200 8N1，USART2 NVIC 中断已启用
- 调试日志: USART1（PA9=TX, PA10=RX），波特率 115200，通过 CH340G USB 转串口输出
- 项目基座: CubeMX Makefile 工程（100ask_stm32f103_mini.ioc），类型 cubemx_project，toolchain=makefile
- CubeMX 已初始化外设: USART1, USART2, I2C2（本项目不使用 I2C2）
- 无 DMA 配置，USART 使用中断收发模式
- ESP8266 模块 RST/EN 引脚未记录连接到 MCU GPIO，假定模块板上已自复位（上拉），MCU 侧无需额外控制

接口/协议/参数（仅 ESP8266 AT 模块，基于 esp8266_at_instruction_set_cn.pdf）：
- UART 参数: 115200, 8N1, 无流控
- AT 命令以 \r\n 结尾，响应以 \r\n 分隔
- 初始化 AT 序列（每条等待 OK 或特定响应，超时 2000ms）:
  1. AT\r\n → 期望 OK
  2. AT+CWMODE_CUR=2\r\n → 期望 OK（SoftAP 模式）
  3. AT+CWSAP_CUR="ESP8266_test_5.27","11111111",1,3\r\n → 期望 OK（通道1, WPA2_PSK）
  4. AT+CIPMUX=1\r\n → 期望 OK（多连接）
  5. AT+CIPSERVER=1,8080\r\n → 期望 OK（TCP Server）
- 数据接收（主动模式 +IPD 推送）: +IPD,<link_id>,<len>:<payload>
- 数据发送流程: AT+CIPSEND=<link_id>,<len>\r\n → 等待 > → 发送 payload → 等待 SEND OK
- 灯状态通知 payload: "LED:ON"（7字节）或 "LED:OFF"（8字节），不含 \\r\\n

生成文件树（基于 CubeMX 工程 + embedded-agent overlay 增量）：
- **不修改** CubeMX 生成层文件（.ioc, main.h, main.c 中 MX_* 段, usart.c/h, i2c.c/h, gpio.c/h, stm32f1xx_it.c/h, HAL 层, 启动文件, 链接脚本等）
- Core/Inc/ea_bsp/led.h + Core/Src/ea_bsp/led.c — LED 驱动，接口: led_init(void)/led_on(void)/led_off(void)/led_toggle(void)/led_is_on(void)→bool。PA1 active_low: on→GPIO_RESET, off→GPIO_SET
- Core/Inc/ea_bsp/key.h + Core/Src/ea_bsp/key.c — 按键消抖扫描，接口: key_init(void)/key_scan(void)→bool（每 10ms 调用，返回本次是否有下降沿按下事件，内部消抖 30ms）
- Core/Inc/ea_modules/esp8266_at.h + Core/Src/ea_modules/esp8266_at.c — ESP8266 AT 引擎（USART2 IRQ 环形缓冲区(≥512字节)、AT 命令发送+超时匹配、+IPD 帧解析提取 link_id+len+payload、CIPSEND 完整封裝），接口: esp_init(void) 执行 AT 初始化序列（状态机分步）、esp_poll(void) 处理接收数据帧并回调、esp_send_data(link_id, data, len)→bool
- Core/Inc/ea_modules/app_controller.h + Core/Src/ea_modules/app_controller.c — 业务状态机：WiFi 初始化阶段→等待客户端连接（记录首个 link_id）→运行阶段循环：处理 +IPD 数据指令 + 按键事件 + 状态通知。接口: app_init(void)/app_tick(void)
- Core/Inc/board_config.h — 板级宏定义（LED_PIN/KEY_PIN/USART 句柄等）
- Core/Inc/debug_log.h + Core/Src/debug_log.c — USART1 printf 调试输出，可通过 DEBUG_LOG_ENABLE 宏开关编译
- Core/Inc/driver_api.h + Core/Src/driver_api.c — 统一入口：Driver_Init() 依次调用各模块 init，Driver_Tick() 主循环调用各模块 tick/poll
- embedded_agent.mk — 构建增量（上述源文件 + include 路径），主 Makefile 通过 `-include embedded_agent.mk` 接入
- Core/Src/main.c — USER CODE 区最小接入：`#include "driver_api.h"`、在 MX 初始化后调用 `Driver_Init()`、while(1) 中调用 `Driver_Tick()`

模块职责与接口：
- led: 封装 PA1 active_low，led_on()→GPIO=0 点亮，led_off()→GPIO=1 熄灭
- key: 10ms 周期扫描，30ms 消抖，下降沿检测，key_scan() 返回单次按下事件
- esp8266_at: USART2 中断逐字节接收存入环形缓冲；提供 esp_send_at_cmd() 发送 AT 命令并等待 OK/ERROR（超时返回）；提供 esp_parse_ipd() 解析 +IPD 帧；提供 esp_send_data() 封装 CIPSEND 完整事务
- app_controller: 上电后状态机驱动 AT 初始化序列（5 步）→等待客户端连接（收到 +IPD 即记录 link_id）→运行态：收到 +IPD 数据后判断 payload[0]=='0' 且 len==1 → 灭灯，否则亮灯；检测到按键事件→翻转 LED→esp_send_data 发送 "LED:ON" 或 "LED:OFF" 到当前 link_id
- debug_log: USART1 输出，宏控制编译
- driver_api: 封装各模块初始化顺序和主循环调度

验收标准：
1. 上电后手机可搜索到热点 ESP8266_test_5.27 并用密码 11111111 连接
2. TCP 客户端连接 192.168.4.1:8080 成功
3. 发送单字符 '0'（0x30）→ LED 灭；发送任何其他内容 → LED 亮
4. 按下板载 K2 按键 → LED 翻转，客户端收到 "LED:ON"（灯亮时）或 "LED:OFF"（灯灭时）
5. 客户端断开后，新客户端可重新连接 8080 端口并正常控制
6. USART1 串口可观察调试日志输出

待确认问题：无（已全部澄清）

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
