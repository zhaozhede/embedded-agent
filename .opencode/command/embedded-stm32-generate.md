# 按需求文档生成 STM32 工程代码

使用这个命令让代码智能体直接按照当前 embedded-agent 项目的 `requirements.md` 生成或补全 STM32 工程代码。

执行规则：

1. 首先调用 `embedded_project_context`，读取当前工程的稳定上下文。
   - 必须确认 `requirements.md` 存在且需求摘要可执行。
   - 必须确认 `project_base` 类型、CubeMX/模板基座、MCU 能力、`pin_map.json`、`hardware_knowledge.md`、`board_profile.json`。
   - 如果当前目录不是 STM32 工程目录，先说明问题并停止，不要在错误目录生成文件。
2. 以 `requirements.md` 为最高优先级输入；硬件事实以 `pin_map.json`、`hardware_knowledge.md`、`board_profile.json` 和 CubeMX 摘要为准。
   - 不要用常见开发板默认引脚覆盖项目事实。
   - 用户已确认的需求参数不要反复追问。
   - 只有发现需求、硬件、CubeMX 配置直接冲突时才提出阻塞问题。
3. 如果涉及协议、模块手册、AT 指令、寄存器、时序、电气约束或不确定硬件行为，先调用 `embedded_manual_search` 检索当前项目已选择的手册和解析资料。
   - 不要凭经验补全协议字段、地址、校验方式或默认参数。
   - 不要把一个模块的地址、寄存器或协议事实套用到另一个模块。
4. 如果 `project_base.type=cubemx_project`：
   - 当前工程来自用户上传的 CubeMX Makefile/CMake 工程，只做 overlay 增量开发。
   - 保留 CubeMX 生成的初始化代码，不重写 `SystemClock_Config`、`MX_*_Init` 和 CubeMX 自动生成区域。
   - 修改 CubeMX 生成文件时只在 `USER CODE` 区接入 `Driver_Init()`、`Driver_Tick()`、中断回调或必要 hook。
   - 新增业务代码放在项目约定的 overlay/BSP/模块目录中，避免和后续 CubeMX 重新生成冲突。
5. 如果 `project_base.type=template`：
   - 按 embedded-agent 模板和需求文档补全 `Inc/`、`Src/`、`Makefile`、模块目录和统一入口。
6. 代码实现要求：
   - 只修改当前工程自己的固件文件、构建文件和项目文档。
   - 不修改 `ThirdParty/`、`Drivers/`、`Middlewares/` 等厂商 SDK 源码。
   - 新增和修改的源码注释使用中文；技术标识符保持英文。
   - 延时、超时、周期任务使用 `HAL_GetTick()`、SysTick tick、TIM 或状态机；不要在主循环新增阻塞式 `HAL_Delay`。
   - 调试输出必须有宏开关，默认可开启，发布时可通过宏关闭。
   - 已存在的 `board_config.h` 视为用户当前部署配置；除非需求文档明确要求，不能覆盖其中 Wi-Fi、服务器、串口波特率、设备地址等参数。
   - 串口 DMA/空闲中断必须成套接入 DMA、NVIC、IRQ handler、HAL callback 和重新 arm；IRQ handler 不得手动调用业务解析 callback。
   - 断连缓存数据帧时必须实现整帧 FIFO/队列，不要只用字节环形缓冲后让发送端随意切包。
   - 协议来自表格或手册时，必须落实帧头、长度、字节序、比例系数、校验算法、波特率和样例帧；缺失时先阻塞提问。
   - 模块之间通过统一入口和清晰接口协作，避免全局变量散乱耦合。
7. 生成步骤：
   - 先给出简短实现计划和将修改的文件列表。
   - 按模块逐步实现，不重写无关模块。
   - 每完成一组核心改动后检查包含关系、Makefile/CMake 源文件列表和中断/回调接入点。
8. 验证步骤：
   - 修改完成后必须调用 `embedded_build_project` 构建工程；CubeMX Makefile 默认使用 `make all`。
   - 构建通过后必须调用 `embedded_quality_gates`。
   - 如果构建或质量检查失败，只做最小修复并重新验证。
   - 如果需要板上验证，调用 `embedded_serial_capture` 采集串口日志，再根据日志最小修复。
9. 最终回复：
   - 列出已修改/新增文件。
   - 汇总构建结果、质量检查结果。
   - 列出仍需人工核查的真实硬件项。

现在开始执行：先读取项目上下文，然后根据 `requirements.md` 生成代码并验证。
