<!-- embedded-agent synced requirements: do not edit -->
# embedded-agent 需求文档同步副本

本文件由 embedded-agent 在打开代码智能体时从项目根目录 `requirements.md` 同步到 STM32 工程目录。
请把它当作只读输入；需求变更应回到 Web 界面的需求对话重新确认。

# 项目需求：stm32_imu

本文件由需求对话阶段的 DeepSeek 结构化摘要生成。代码生成智能体必须优先读取“结构化需求摘要”；原始对话只作为追溯来源，不应反向覆盖摘要里的已确认结论。

## 结构化需求摘要

项目目标：基于 STM32F103C8T6 + CubeMX Makefile 工程基座，构建 IMU 数据 Wi-Fi 透传中继系统。IMU 通过 USART3 自动上报原始数据帧，MCU 解析校验后经 ESP8266 Wi-Fi 透传至远端 TCP 服务器，OLED 实时显示连接状态与传输统计，LED 指示系统状态，按键控制启停与页面切换。

已确认功能需求：
1. 调试串口 USART1(PA9/PA10 115200 8N1) 周期性输出系统状态、计数、错误码
2. IMU 数据接收：USART3(PB10/PB11 115200 8N1)，DMA1_Channel3 循环接收 + USART3 空闲中断帧边界检测
3. IMU 帧协议：包头 0x7E 0x23，累加校验(取低字节)，小端多字节，黄色背景帧为自动上报数据，功能字 0x04(原始数据)/0x16(四元数)/0x26(欧拉角)/0x32(气压计)，默认 25Hz 可配 10-100Hz
4. ESP8266 AT 控制：USART2(PA2/TX PA3/RX 115200 8N1) + DMA1_Channel7 TX，PB1 低电平复位(≥100ms)
5. WiFi 状态机：Reset→CWMODE=1(STA)→CWJAP(SSID:swy1234, 密码:12345678)→CIPSTA?→CIPSTART(TCP,192.168.2.23,8888)→CIPMODE=1→CIPSEND 进入透传；每步超时重试 3 次
6. 环形缓冲区：2KB SRAM，FIFO 入队/出队，溢出丢弃最旧帧并触发 LED 快闪告警
7. 断网缓冲：ESP8266 断连或服务器不可达期间持续缓冲，恢复后优先发送缓冲区旧数据
8. OLED 128×32 I2C1(PB6/PB7, 100kHz, 地址 0x3C)：页0显示 WiFi SSID/IP/服务器连接状态/当前步骤；页1显示 IMU 接收帧率(fps)/累计成功发送帧数/缓冲区使用率
9. LED(PC13 低电平点亮)：慢闪(500ms)=就绪/待连接，快闪(200ms)=WiFi连接中，常亮=透传运行中，极快闪(100ms)=异常/缓冲溢出
10. 按键 PA0(内部上拉，按下低电平)：短按(<1s)启停数据传输，长按(>3s)复位 ESP8266
11. 按键 PA1(内部上拉，按下低电平)：短按切换 OLED 页面(页0↔页1)
12. 时间调度：所有延时基于 SysTick tick 计数，严禁 HAL_Delay 阻塞

硬件事实约束：
- 芯片：STM32F103C8T6 LQFP48, 8MHz HSE + 32.768kHz LSE
- CubeMX 已配置：USART1(115200), USART2(115200+DMA TX Ch7+NIVC), USART3(115200+DMA RX Ch3), I2C1(100kHz), PB1(GPIO_Output), PC13(GPIO_Output)
- 需补充使能 NVIC：USART3_IRQn（空闲中断检测帧边界）
- OLED 复位为 RC 上电复位(R16 7kΩ+C19 4.7μF)，无 MCU GPIO 控制，软件无需处理 OLED 复位
- OLED I2C 地址：0x3C（已确认）
- ESP8266 GPIO15 已硬件下拉，EN 硬件上拉，均无需 MCU 控制
- ESP8266 GPIO0 不连接 MCU，无需处理（已确认）
- PA0/PA1 外部无上拉电阻，需使能 GPIO 内部上拉
- IMU USART3 波特率：115200（已确认）
- ESP8266 AT 固件波特率：115200（已确认，无需自适应）
- 环形缓冲区 2KB 满足需求（已确认）

接口/协议/参数：
- WiFi SSID: swy1234, 密码: 12345678
- 服务器: 192.168.2.23:8888, TCP 客户端模式
- IMU 帧协议：帧头 0x7E 0x23，校验=从包头1累加到校验位前取低字节，长度=校验位下标+1
- IMU 数据缩放：ACCEL=16/32767, GYRO=(2000/32767)*(π/180), MAG=800/32767
- 环形缓冲区：2KB，溢出策略=丢弃最旧
- 按键消抖：20ms 扫描周期
- 长按阈值：3s

生成文件树（基于 CubeMX 工程 + embedded-agent overlay 增量）：
```
Core/Inc/
├── board_config.h              # 板级宏定义(引脚/WiFi凭据/服务器地址/缓冲区大小)
├── debug_log.h                 # 调试日志接口
├── driver_api.h                # 统一入口声明
├── ea_bsp/
│   ├── bsp_led.h               # LED 闪烁模式状态机
│   ├── bsp_button.h            # 按键扫描/消抖/长短按事件
│   ├── bsp_oled.h              # SSD1306 I2C 底层(初始化/绘图/字符串, 地址0x3C)
│   └── bsp_esp8266.h           # ESP8266 AT 底层(复位/命令/透传/数据发送, 115200)
├── ea_modules/
│   ├── wifi_manager.h          # WiFi 连接状态机(STA→AP→IP→TCP→透传)
│   ├── imu_receiver.h          # IMU DMA+IDLE 接收/帧解包/校验/统计(115200)
│   ├── ring_buffer.h           # 环形 FIFO 缓冲区(2KB)
│   └── oled_display.h          # OLED 页面管理(页0连接状态/页1传输统计)
Core/Src/
├── debug_log.c                 # USART1 printf 实现
├── driver_api.c                # Driver_Init()/Driver_Tick()
├── ea_bsp/
│   ├── bsp_led.c
│   ├── bsp_button.c
│   ├── bsp_oled.c
│   └── bsp_esp8266.c
├── ea_modules/
│   ├── wifi_manager.c
│   ├── imu_receiver.c
│   ├── ring_buffer.c
│   └── oled_display.c
embedded_agent.mk               # overlay 源文件清单 + include 路径
main.c                          # 仅 USER CODE 区添加 include driver_api.h / Driver_Init() / Driver_Tick()
```
CubeMX 基座文件保持不动：.ioc, Core/Src/main.c(MX_*_Init/SystemClock_Config区域), Core/Src/stm32f1xx_it.c(除需添加 USART3_IRQHandler), Core/Inc/main.h, Drivers/, 启动文件, 链接脚本, Makefile(仅添加 `-include embedded_agent.mk`)

模块职责与接口：
- `board_config.h`: 集中配置，引用 CubeMX 外设句柄(extern UART_HandleTypeDef huart2/3, extern I2C_HandleTypeDef hi2c1)，定义引脚宏和业务常量
- `debug_log.h/c`: `log_info(fmt,...)`, `log_error(fmt,...)`, `log_hex(buf,len)` → USART1 printf
- `driver_api.h/c`: `Driver_Init()` 依次初始化 LED/按键/OLED/ESP8266/IMU/环形缓冲/WiFi状态机；`Driver_Tick()` 调用各模块 tick 函数
- `bsp_led.h/c`: `LED_SetPattern(enum)`, `LED_Tick()` (内部状态机)
- `bsp_button.h/c`: `Button_Scan()` 返回事件(短按/长按/无)
- `bsp_oled.h/c`: `OLED_Init()`, `OLED_Clear()`, `OLED_ShowString(row,col,str)`, `OLED_ShowNum(row,col,num)`, `OLED_Refresh()`
- `bsp_esp8266.h/c`: `ESP8266_Reset()`, `ESP8266_SendCmd(cmd, timeout, resp)`, `ESP8266_EnterTransparent()`, `ESP8266_SendData(buf,len)`
- `wifi_manager.h/c`: `WiFi_StateMachine_Run()` 由 Driver_Tick 周期调用；`WiFi_GetState()` 返回当前步；`WiFi_GetIP()` 返回 IP 字符串
- `imu_receiver.h/c`: `IMU_Start()`, `IMU_Stop()`, `IMU_GetFrame(buf)` 出队一帧，`IMU_GetStats(&fps,&total)`
- `ring_buffer.h/c`: `RB_Init(buf,size)`, `RB_Put(data,len)`, `RB_Get(data,len)`, `RB_Count()`, `RB_Capacity()`
- `oled_display.h/c`: `OLED_ShowPage0(state,ssid,ip,server)`, `OLED_ShowPage1(fps,total_frames,buf_usage)`, `OLED_SwitchPage()`

验收标准：
1. OLED 页0 实时显示 WiFi 连接每步状态(SSID→IP→TCP)，连接失败自动重试
2. IMU 数据帧经 DMA+IDLE 接收，解析后校验错误帧丢弃并计入错误计数
3. 透传模式下数据无失真发往 192.168.2.23:8888
4. 断网期间数据持续缓冲(≤2KB)，恢复后优先补发；溢出丢弃最旧帧+LED 极快闪
5. PA0 短按启停传输(启动后开始转发 IMU 数据到服务器)，长按>3s 复位 ESP8266(低电平≥100ms→高电平释放)
6. PA1 短按切换 OLED 页面(0↔1)
7. LED 闪烁反映系统状态(慢闪=就绪, 快闪=联网中, 常亮=透传运行, 极快闪=异常)
8. USART1 调试串口每秒输出: 系统状态/WiFi 状态/IMU 接收帧数/发送帧数/错误计数/缓冲区使用量

待确认问题：
（全部已确认，无遗留）

代码风格约束：
- 注释、接口说明默认使用中文，技术标识符保持原样
- 业务延时/超时/周期任务使用 SysTick tick 状态机，禁止 HAL_Delay 阻塞
- CubeMX 生成文件仅通过 USER CODE 区最小接入，AI 代码全部放入 ea_bsp/ ea_modules/ overlay 目录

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
