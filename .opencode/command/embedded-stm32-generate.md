# 按需求文档生成 STM32 工程代码

使用这个命令让代码智能体按照 embedded-agent 已确认的需求文档和硬件上下文，生成或补全当前 STM32 工程代码。

执行规则：

1. 首先调用 `embedded_project_context`，读取当前工程的稳定上下文。
   - 必须优先读取 `.embedded_agent_codegen/context/manifest.json` 和 `.embedded_agent_codegen/context/requirements.md`。
   - 工程根目录的 `requirements.md` 只是 embedded-agent 同步副本或兼容入口；不要假设原始需求文档一定在当前目录原生存在。
   - 必须确认 `.embedded_agent_codegen/context/requirements.md` 存在且需求摘要可执行；如果上下文包提示需求缺失，停止并让用户回到 Web 完成需求确认。
   - 必须确认 `project_base` 类型、CubeMX/模板基座、MCU 能力、`pin_map.json`、`hardware_knowledge.md`、`board_profile.json`。
   - 如果当前目录不是 STM32 工程目录，先说明问题并停止，不要在错误目录生成文件。
   - 如果 `project_base.type=cubemx_project`，随后必须调用 `embedded_ensure_overlay`，确保当前工程存在 `embedded_agent.mk`，且主 `Makefile`/`CMakeLists.txt` 已最小接入 overlay。
2. 以 `.embedded_agent_codegen/context/requirements.md` 为最高优先级输入；硬件事实以同一上下文目录中的 `pin_map.json`、`hardware_knowledge.md`、`board_profile.json` 和 CubeMX 摘要为准。
   - 不要用常见开发板默认引脚覆盖项目事实。
   - 用户已确认的需求参数不要反复追问。
   - 只有发现需求、硬件、CubeMX 配置直接冲突时才提出阻塞问题。
3. 如果涉及协议、模块手册、AT 指令、寄存器、时序、电气约束或不确定硬件行为，先调用 `embedded_manual_search` 检索当前项目已选择的手册和解析资料。
   - 不要凭经验补全协议字段、地址、校验方式或默认参数。
   - 不要把一个模块的地址、寄存器或协议事实套用到另一个模块。
4. 如果 `project_base.type=cubemx_project`：
   - 当前工程来自用户上传的 CubeMX Makefile/CMake 工程，只做 overlay 增量开发。
   - CubeMX 原生不会生成 `embedded_agent.mk`；如果当前工程缺失该文件，必须创建它，并让主 `Makefile` 通过 `-include embedded_agent.mk` 接入。不要因为文件缺失就直接维护 CubeMX 主 Makefile 的新增源文件清单。
   - 保留 CubeMX 生成的初始化代码，不重写 `SystemClock_Config`、`MX_*_Init` 和 CubeMX 自动生成区域。
   - 修改 CubeMX 生成文件时只在 `USER CODE` 区接入 `Driver_Init()`、`Driver_Tick()`、中断回调或必要 hook。
   - 新增业务代码放在项目约定的 overlay/BSP/模块目录中，避免和后续 CubeMX 重新生成冲突。
   - 新增 `.c` 文件后优先维护 `embedded_agent.mk` 的源文件/include 增量；保留其中 `embedded-agent managed commands begin/end` 托管命令块，不要删除 `make help/flash/monitor/verify/doctor` 等目标。
5. 如果 `project_base.type=template`：
   - 按 embedded-agent 模板和需求文档补全 `Inc/`、`Src/`、`Makefile`、模块目录和统一入口。
6. 代码实现要求：
   - 只修改当前工程自己的固件文件、构建文件和项目文档。
   - 不修改 `ThirdParty/`、`Drivers/`、`Middlewares/` 等厂商 SDK 源码。
   - 新增和修改的源码注释使用中文；技术标识符保持英文。
   - 延时、超时、周期任务使用 `HAL_GetTick()`、SysTick tick、TIM 或状态机；不要在主循环新增阻塞式 `HAL_Delay`。
   - 禁止在业务路径中用 `while` 忙等 DMA 计数器、UART/I2C/SPI 状态、外设 flag 或 `HAL_GetTick()` 超时；AT 命令、复位、联网、发送都必须拆成状态机步骤，每次 `Driver_Tick()` 快速返回。
   - 调试输出必须有宏开关，默认可开启，发布时可通过宏关闭。
   - 已存在的 `board_config.h` 视为用户当前部署配置；除非需求文档明确要求，不能覆盖其中 Wi-Fi、服务器、串口波特率、设备地址等参数。
   - 串口 DMA/空闲中断必须成套接入 DMA、NVIC、IRQ handler、HAL callback 和重新 arm；IRQ handler 不得手动调用业务解析 callback。
   - `+IPD,<link_id>,<len>:<payload>`、长度前缀帧、二进制帧等不能按 `\r\n` 文本行解析；必须用字节流状态机，读到 `:` 后按声明长度收满 payload，首帧也必须被业务处理。
   - ESP8266 `CIPMUX=1` 多连接模式下合法 `link_id` 包含 0，禁止用 0 表示无连接；使用 0xFF、负值或单独 valid 标志。
   - 收到首个 `+IPD` 时必须同时记录客户端 link_id 并处理该 payload，不能让第一条用户命令只用于切换 WAIT_CLIENT/RUNNING 状态。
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
   - 构建或质量检查失败时，先读取工具报告，只做最小修复并重新验证。
   - 构建和质量检查通过后，必须调用 `embedded_runtime_validate` 完成自动烧录、复位后串口采集和运行日志验收；默认不要停在“请用户自己烧录”。
   - `embedded_runtime_validate` 默认检查 `[BOOT]`、`[INIT]`、`[STATE]`。如果需求文档的验收标准定义了额外日志事件，调用工具时通过 `required_events` 明确传入。
   - 如果烧录、串口采集或运行日志验收失败，读取工具返回的 flash/serial/runtime 报告，定位为软件问题时继续最小修复并再次执行 `embedded_build_project`、`embedded_quality_gates`、`embedded_runtime_validate`。
   - 如果需求里有按键、用户键、BOOT 键或 GPIO 输入交互：
     1. 生成代码时必须让按键事件输出稳定日志，推荐 `[BUTTON] name=<key> event=<press|release|long>`；
     2. 按键扫描/EXTI 事件处理必须独立于 Wi-Fi、TCP、协议连接态运行；本地 LED 翻转、模式切换等动作不能因为未连接客户端而停止，只有网络通知发送可以依赖当前客户端；
     3. 按键事件处理函数只允许修改本地状态、投递请求标志或切换页面；禁止直接调用 ESP8266 复位、AT 命令、联网、串口发送、大块 OLED 刷新等可能阻塞的流程，这些动作必须由独立状态机分步执行；
     4. PA0/用户键连续短按、长按和抖动都不能让主循环停住；按键路径必须可重入，或用 busy/request 标志安全丢弃重复请求；
     5. 调用 `embedded_runtime_validate` 前，先在对话中明确提示用户“接下来 N 秒内请按下并松开用户按键”；
     6. 调用 `embedded_runtime_validate` 时设置 `interaction="button"`，并把 `[BUTTON]` 或需求文档要求的按键日志事件加入 `required_events`；
     7. 如果串口日志没有按键事件，先检查按键引脚、上下拉、有效电平、消抖状态机和 EXTI/轮询逻辑，再做最小修复。
   - 只有在工具报告显示烧录器、串口权限、接线、供电、BOOT 模式等外部条件异常时，才把问题标记为人工硬件核查；否则继续软件修复。
9. 最终回复：
   - 列出已修改/新增文件。
   - 汇总构建、质量检查、烧录、串口和运行日志验收结果。
   - 列出仍需人工核查的真实硬件项。

现在开始执行：先读取项目上下文和 `.embedded_agent_codegen/context/requirements.md`，然后生成代码并验证。
