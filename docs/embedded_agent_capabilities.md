# embedded-agent 项目能力总览

本文档总结当前仓库的定位、能力边界、主要工具、调用方式、数据产物和推荐工作流。它面向两类使用场景：

- 在本机继续开发和验证 embedded-agent。
- 把项目复制到其他电脑，换一块开发板重新走资料解析、需求整理和代码生成流程。

## 1. 项目定位

embedded-agent 是一个本地运行的嵌入式开发智能体工作台，当前重点面向 STM32 裸机/HAL 工程。

它的核心职责不是单纯“聊天生成代码”，而是把嵌入式驱动开发中的关键上下文整理成结构化资料，再把这些资料交给代码智能体使用：

- 项目信息提供：原理图、手册、SDK、芯片目录、板级事实。
- 需求整理：和用户对话，生成可执行的 `requirements.md`。
- 工程基座：按 MCU 系列初始化本地 STM32 Makefile 模板。
- 代码生成底座：通过 OpenCode 使用真实代码工程、上下文文件和嵌入式工具。
- 验证闭环：构建、烧录、串口日志、静态质量检查和调试修复。

当前更推荐的架构是：

```text
embedded-agent 负责项目上下文和嵌入式工具
OpenCode 负责真正读代码、改代码、构建和修复
```

也就是 embedded-agent 不再自己造完整代码生成智能体，而是把硬件解析、手册检索、需求文档、模板、构建和串口工具暴露给优秀代码 agent。

## 2. 总体工作流

完整流程如下：

```text
环境初始化
  -> 下载/索引 STM32 SDK 和芯片目录
  -> 启动 Web 工作台
  -> 新建项目并选择芯片
  -> 上传原理图、手册、需求资料
  -> 解析硬件资料和手册
  -> 人工核查 pin_map / board_profile / hardware_knowledge
  -> 需求对话，生成 requirements.md
  -> 初始化或恢复 STM32 模板工程
  -> 打开 OpenCode 代码智能体
  -> OpenCode 读取 embedded-agent 上下文并生成代码
  -> embedded_build_project 构建
  -> flash/reset/serial 验证
  -> 出问题时调试修复
```

关键原则：

- 具体业务功能来自 `requirements.md`。
- 具体硬件事实来自 `pin_map.json`、`hardware_knowledge.md`、`board_profile.json`。
- 具体手册细节通过手册检索工具读取。
- STM32 工程结构和安全规则由模板、contract 和 skills 约束。
- 第三方 SDK 只读不改，项目代码只改 `Inc/`、`Src/`、`Makefile`、`README.md` 等自有文件。

## 3. 环境与启动命令

### 3.1 安装 Python 依赖

项目统一使用仓库根目录 `.venv`：

```bash
cp .env.example .env
make install
```

`.env` 中至少需要：

```env
MOONSHOT_API_KEY=sk-...
DEEPSEEK_API_KEY=sk-...
```

含义：

- `MOONSHOT_API_KEY`：Kimi/Moonshot，用于原理图图片页、手册图片页语义解析。
- `DEEPSEEK_API_KEY`：DeepSeek，用于需求对话、OpenCode 默认模型等。

### 3.2 下载和索引 STM32 SDK

下载默认系列：

```bash
make download-st-sdk ST_SDK_FAMILIES=F1
make st-catalog
```

下载全系列：

```bash
make download-st-sdk-all
make st-catalog
```

直接调用脚本：

```bash
scripts/download_stm32_sdk.sh --families F1 --fix-submodules
```

解析具体芯片：

```bash
make resolve-chip CHIP=STM32F103C8T6
```

相关目录：

- `sdks/stm32/st_sdks/`：STM32Cube SDK。
- `sdks/stm32/chip_data/`：芯片数据。
- `out/stm32_catalog.json`：本地芯片目录索引。

### 3.3 启动 Web 工作台

```bash
make web
```

默认地址：

```text
http://127.0.0.1:4173
```

相关变量：

```bash
WEB_HOST=127.0.0.1
WEB_PORT=4173
USER_FILE_ROOT=user_file
MANUAL_ROOT=manual_library
CATALOG=out/stm32_catalog.json
```

### 3.4 OpenCode 源码依赖

当前项目支持从 `tools/opencode` 源码运行 OpenCode bridge。

安装依赖：

```bash
scripts/install_opencode_source_deps.sh
```

验证 embedded-agent 插件底座：

```bash
scripts/validate_opencode_embedded_minimal.sh
```

在真实 STM32 工程目录中手动使用：

```bash
cd user_file/<project_name>/output/stm32_project
export EMBEDDED_AGENT_ROOT=/home/zhao/ai_code/embedded-agent-codex_2026.5.6
opencode
```

Web 中也有“打开代码智能体终端”入口，会尝试在项目工程目录打开 OpenCode。

## 4. Web 工作台能力

Web 后端在 `embedded_driver_pipeline/web_server.py`。

主要页面能力：

- 项目列表和项目状态。
- 多文件上传。
- 手册上传、解析、进度查看、HTML 预览。
- 原理图/资料解析。
- 硬件解析结果人工确认。
- 需求对话。
- 工程模板初始化、回退和恢复模板。
- 打开 OpenCode 代码智能体终端。
- 工程生成事件流。
- 调试修复对话和串口日志输入。
- 项目文件和报告预览。

主要 HTTP 接口：

- `GET /api/state`：全局状态、报告摘要、芯片目录摘要。
- `GET /api/chips`：搜索芯片。
- `GET /api/resolve-chip?chip=...`：解析芯片型号。
- `GET /api/projects`：项目列表。
- `POST /api/projects`：新建项目。
- `GET /api/projects/<name>/state`：项目状态。
- `POST /api/projects/<name>/files`：上传项目资料。
- `POST /api/projects/<name>/metadata`：更新芯片/封装等元数据，并尝试初始化模板。
- `POST /api/projects/<name>/parse-stream`：流式解析项目资料。
- `POST /api/projects/<name>/hardware-verification`：人工确认硬件解析结果。
- `POST /api/projects/<name>/chat-stream`：流式需求对话。
- `POST /api/projects/<name>/generate-stream`：流式工程生成。
- `POST /api/projects/<name>/repair-stream`：流式调试修复。
- `POST /api/projects/<name>/repair-serial`：采集调试修复串口日志。
- `POST /api/projects/<name>/board-preflight`：开发板预检。
- `POST /api/projects/<name>/opencode-terminal`：打开代码智能体终端。
- `POST /api/projects/<name>/generated-stm32-project`：仅回退生成工程。
- `POST /api/projects/<name>/generated-project`：恢复生成工程到模板。
- `GET /api/manuals`：手册库列表。
- `POST /api/manuals`：上传手册。
- `POST /api/manuals/<manual_id>/parse`：解析手册。
- `GET /api/manuals/<manual_id>/progress`：解析进度。
- `GET /api/manuals/<manual_id>/view`：查看 chunks 和摘要。
- `GET /api/manuals/<manual_id>/html`：查看 HTML 解析结果。

## 5. 项目工作区和关键文件

每个项目位于：

```text
user_file/<project_name>/
```

常见文件：

```text
project_config.json        项目配置
project_context.json       项目上下文摘要
chat_history.jsonl         需求对话历史
repair_chat.jsonl          调试修复对话历史
requirements.md            结构化需求文档
uploads/                   上传资料
derived/                   派生资料索引和选择的手册摘要
output/                    解析、报告和生成工程
```

`output/` 下常见结构：

```text
output/analysis/           硬件解析结果
output/sdk/                SDK 索引和相关 API 摘要
output/reports/            构建、烧录、串口、静态检查报告
output/repair/             修复上下文
output/logs/               日志
output/model_outputs/      模型响应、OpenCode 事件、写入事件
output/stm32_project/      生成出来的 STM32 工程
```

关键产物：

- `output/analysis/pin_map.json`：引脚、外设、连接关系结构化结果。
- `output/analysis/hardware_knowledge.md`：硬件知识摘要。
- `output/analysis/board_profile.json`：板级事实摘要和待确认项。
- `requirements.md`：需求对话整理出的工程需求和文件规划。
- `output/stm32_project/`：最终代码工程。
- `output/reports/build_report.json`：构建报告。
- `output/reports/serial_debug_report.json`：串口采集报告。
- `output/reports/static_quality_report.json`：静态质量检查报告。
- `output/pipeline_summary.json`：流水线结果摘要。

## 6. 硬件解析能力

硬件解析入口在：

- `embedded_driver_pipeline/project_flow.py`
- `embedded_driver_pipeline/schematic.py`
- `embedded_driver_pipeline/board_profile.py`

可处理：

- 原理图 PDF 或图片。
- 扫描页、截图、模块连接图。
- 文本资料中的硬件描述。

输出：

- `raw_schematic_pages.json`
- `hardware_knowledge.md`
- `pin_map.json`
- `board_profile.json`
- `schematic_pages/`

硬件解析之后，项目要求进入下一步前做人工确认。原因是原理图 OCR、图片解析和模型判断都可能出错，不能让后续代码生成直接把错误引脚当作事实。

人工核查重点：

- MCU 型号和封装。
- 电源和复位。
- 调试接口 SWD/JTAG。
- 下载方式。
- 日志串口。
- 业务串口、I2C、SPI、GPIO、LED、按键等连接。
- 引脚极性和外部上拉/下拉。

## 7. 手册解析和检索能力

手册解析模块位于：

```text
local-ai-pdf-parser/
```

主项目桥接入口：

```text
embedded_driver_pipeline/manual_parser_bridge.py
embedded_driver_pipeline/manual_library.py
```

能力：

- 本地解析 PDF 文本层。
- 识别章节、表格、代码块、图表。
- 有图片页时按需 OCR 或调用 Kimi 视觉解析。
- 解析结果永久缓存，避免重复调用模型。
- 生成可检索 chunks，供需求对话和 OpenCode 工具使用。

手册库目录：

```text
manual_library/
```

单本手册解析后常见产物：

```text
document.md
document.pdf_like.md
document.json
chunks.jsonl
document.html
manual_parse_summary.json
.parse_progress.json
```

Web 可以查看解析进度、HTML 预览和 chunks。

OpenCode 插件工具 `embedded_manual_search` 可以按关键词检索当前项目已选择的手册。

## 8. 需求对话和 requirements.md

需求对话入口：

```text
embedded_driver_pipeline/project_chat.py
embedded_driver_pipeline/contracts/requirements_contract.json
```

目标不是简单记录用户原话，而是把用户对话整理成可驱动工程生成的需求文档。

`requirements.md` 应包含：

- 项目目标。
- 已确认功能需求。
- 硬件事实约束。
- 接口/协议/参数。
- 生成文件树。
- 模块职责与接口。
- 验收标准。
- 待确认问题。

文件树约束：

- 通用骨架必须包含：
  - `Inc/main.h`
  - `Src/main.c`
  - `Inc/driver_api.h`
  - `Src/driver_api.c`
- 通用支撑文件必须包含：
  - `Inc/board_config.h`
  - `Inc/debug_log.h`
  - `Src/debug_log.c`
  - `Makefile`
- 功能模块默认放在：
  - `Inc/modules/<module>.h`
  - `Src/modules/<module>.c`

代码风格和时序约束也会进入需求层：

- 新增/修改的源码注释、接口说明和 README 说明使用中文。
- 技术标识符保持原样。
- 业务延时、超时和周期任务默认使用定时器 tick、`HAL_GetTick()` 差值或必要 TIM 状态机。
- 不规划主循环阻塞式 `HAL_Delay`。

## 9. STM32 模板能力

模板目录：

```text
embedded_driver_pipeline/templates/stm32/
```

当前模板：

- `f1_gcc_make`
- `f4_gcc_make`
- `g0_gcc_make`
- `h7_gcc_make`
- `l4_gcc_make`
- `generic_gcc_make`

模板选择逻辑：

- `embedded_driver_pipeline/mcu_capability.py`
- `embedded_driver_pipeline/templates/template_index.json`
- `embedded_driver_pipeline/mcu_capabilities/stm32/*.json`

模板提供：

- GCC Makefile 工程。
- `Inc/main.h`
- `Src/main.c`
- `Inc/board_config.h`
- `Inc/driver_api.h`
- `Src/driver_api.c`
- `Inc/debug_log.h`
- `Src/debug_log.c`
- `Src/syscalls.c`
- `Linker/memory.ld`
- `stm32xxxx_hal_conf.h`
- `scripts/smoke_verify.sh`

模板特性：

- 中文注释。
- `Src/main.c` 保持短小，只做 HAL 初始化、时钟、`Driver_Init()`、主循环 tick 调度。
- 默认使用 `HAL_GetTick()` + `BOARD_DRIVER_TICK_PERIOD_MS` 做非阻塞周期调度。
- 不在模板主循环使用 `HAL_Delay(100U)`。
- `debug_log` 有编译期开关。
- `Makefile` 支持：

```bash
make build
make flash
make reset
make verify
make size
make clean
make help
make clean build DEBUG=0
```

`DEBUG=0` 时应关闭 debug 日志和状态日志，不要求用户删除代码。

## 10. OpenCode 集成能力

OpenCode 相关目录和文件：

```text
.opencode/opencode.jsonc
.opencode/plugin/embedded-agent.ts
.opencode/skills/
scripts/opencode_source_bridge.ts
scripts/run_opencode_source_bridge.sh
scripts/install_opencode_source_deps.sh
scripts/validate_opencode_embedded_minimal.sh
```

`.opencode/opencode.jsonc` 当前权限策略：

- 允许读、列目录、glob、grep。
- 允许编辑项目文件。
- 禁止编辑 `ThirdParty/**`。
- 允许 bash。
- 禁止危险 `rm *`、`rm -rf *`。

OpenCode 插件暴露的 embedded-agent 工具：

### 10.1 embedded_project_context

用途：

- 读取当前项目结构化上下文。
- 开始开发、换板适配、硬件事实不确定时先调用。

底层调用：

```bash
python -m embedded_driver_pipeline opencode-tool project-context --cwd <工程目录> --max-chars 32000
```

返回内容包括：

- `requirements.md`
- `board_profile.json`
- `pin_map.json`
- `hardware_knowledge.md`
- MCU 系列能力
- 模板状态
- 项目上下文摘要

### 10.2 embedded_manual_search

用途：

- 检索当前项目选择的已解析手册。
- 涉及 AT 指令、协议、外设行为、寄存器细节、时序要求时必须先检索。

底层调用：

```bash
python -m embedded_driver_pipeline opencode-tool manual-search \
  --cwd <工程目录> \
  --query "AT+CIPSERVER 语法" \
  --limit 6 \
  --max-chars 12000
```

### 10.3 embedded_build_project

用途：

- 修改 STM32 固件后运行构建。
- 返回结构化构建报告。

底层调用：

```bash
python -m embedded_driver_pipeline opencode-tool build \
  --cwd <工程目录> \
  --command "make build" \
  --timeout 300
```

报告写入：

```text
output/reports/opencode_build_report.json
```

### 10.4 embedded_serial_capture

用途：

- 采集目标板串口输出。
- 可选在打开串口后执行复位命令，减少漏掉启动日志的问题。

底层调用：

```bash
python -m embedded_driver_pipeline opencode-tool serial-capture \
  --cwd <工程目录> \
  --port auto \
  --baud 115200 \
  --seconds 5 \
  --max-bytes 20000
```

可带复位命令：

```bash
python -m embedded_driver_pipeline opencode-tool serial-capture \
  --cwd <工程目录> \
  --port /dev/ttyUSB0 \
  --baud 115200 \
  --seconds 8 \
  --reset-command "openocd ..."
```

## 11. 代码生成规则和 skills

代码生成契约：

```text
embedded_driver_pipeline/contracts/generation_contract.json
```

需求契约：

```text
embedded_driver_pipeline/contracts/requirements_contract.json
```

代码生成 skills：

```text
embedded_driver_pipeline/codegen_skills/
.opencode/skills/
```

分层规则：

### 11.1 通用嵌入式 C 规则

文件：

```text
embedded_driver_pipeline/codegen_skills/embedded_c/SKILL.md
.opencode/skills/embedded-c/SKILL.md
```

约束：

- 固定宽度整数。
- 缓冲区边界。
- 不使用无界字符串函数。
- 不使用动态内存、递归、VLA。
- ISR 共享数据处理可见性和一致性。
- 不留下 TODO、桩函数、假成功路径。
- 调试代码可通过宏关闭。
- 中文注释说明状态机、边界检查、错误恢复和关键时序。

### 11.2 ARM Cortex-M/CMSIS 规则

文件：

```text
embedded_driver_pipeline/codegen_skills/arm_cortex_m_cmsis/SKILL.md
.opencode/skills/arm-cortex-m-cmsis/SKILL.md
```

约束：

- ISR 短小。
- ISR 不 printf、不 `HAL_Delay`、不复杂解析、不阻塞 I/O。
- 中断优先级明确。
- SysTick、UART、DMA、TIM 的交互要避免优先级反转。

### 11.3 STM32 HAL/LL/Cube 规则

文件：

```text
embedded_driver_pipeline/codegen_skills/stm32_hal_ll_cube/SKILL.md
.opencode/skills/stm32-hal-ll-cube/SKILL.md
```

约束：

- 不修改 `ThirdParty/STM32Cube`。
- HAL conf、Makefile 源文件、include path 和实际外设一致。
- `Src/main.c` 短小。
- 业务模块放 `Src/modules/`。
- HAL handle 归属清楚。
- IRQ handler 和 callback 成套。
- 调试 UART 和业务 UART 不互相污染。
- 延时、超时和周期任务使用 SysTick tick、`HAL_GetTick()` 或 TIM 状态机。
- 不在主循环、协议解析、回调、ISR 中新增阻塞延时。

## 12. 构建、烧录、验证和报告

流水线入口：

```bash
make run CONFIG=examples/project_config.json
```

或：

```bash
.venv/bin/python -m embedded_driver_pipeline run --config examples/project_config.json
```

流水线主要阶段：

1. 原理图/资料解析。
2. SDK 索引。
3. 工程模板初始化。
4. 代码生成。
5. `make build`。
6. 静态质量检查。
7. `make flash`。
8. `make verify`。
9. 串口采集。
10. runtime log gate。
11. 失败后构造 repair context 并修复。

报告类型：

- `build_report.json`
- `static_quality_report.json`
- `flash_report.json`
- `verify_report.json`
- `serial_debug_report.json`
- `runtime_log_gate_report.json`
- `repair_context_round_*.json`
- `manual_repair_*_report_round_*.json`

串口日志约定：

- `[BOOT]`：启动。
- `[INIT]`：初始化阶段。
- `[STATE]`：运行状态。
- `[WARN]`：可恢复异常。
- `[ERROR]`：致命异常。

由于串口可能在复位后才打开，生成代码应在主循环早期周期性重复输出运行摘要。

## 13. 调试修复能力

调试修复入口：

```text
embedded_driver_pipeline/project_repair.py
embedded_driver_pipeline/repair_context_builder.py
```

Web 入口：

- 调试修复对话。
- 串口输出框。
- 自动复位并采集串口。
- 用户描述现象后让 AI 自行定位。

修复上下文会包含：

- 用户描述。
- 用户粘贴或自动采集的串口日志。
- 最新构建/静态检查/串口/verify 报告。
- `project_state.json`。
- focus files。
- 建议读取策略。

修复策略：

- 不是问答咨询，而是实际修复任务。
- 先给根因假设和待读文件清单。
- 优先读取少量 focus files。
- 最多读取少量相关项目文件，避免全工程重读。
- 不重写全工程。
- 不修改无关模块。
- 不修改 `ThirdParty/STM32Cube`。
- 定位为软件问题后必须做最小 diff。
- 修改后构建验证。
- 硬件/软件不能区分时，先给硬件核查项。

## 14. 开发板预检能力

入口：

```text
embedded_driver_pipeline/board_preflight.py
```

Web 接口：

```text
POST /api/projects/<name>/board-preflight
```

用途：

- 检查项目芯片目录和模板状态。
- 检查烧录命令、复位命令、串口配置。
- 检查调试环境是否具备基本可用条件。

预检不是完整硬件验证，只是减少“开始生成后才发现工具链/串口/烧录命令没配置”的情况。

## 15. Git 和回退能力

项目内有 Git 辅助：

```text
embedded_driver_pipeline/project_git.py
```

能力：

- 初始化项目工程 git 仓库。
- 创建修复分支。
- 记录里程碑提交。
- 保存 git 事件到输出目录。

Web 侧回退能力：

- 仅回退生成工程：
  - 删除 `output/stm32_project`、模型响应、修复上下文、构建/烧录/验证报告等。
  - 保留需求对话、`requirements.md`、`project_config.json`、上传文件、硬件解析结果、手册解析结果。
- 恢复生成工程到模板：
  - 重新用本地模板初始化 STM32 工程。

## 16. 主要命令清单

### 环境

```bash
make install
make test
make compile
```

### Web

```bash
make web
```

### SDK

```bash
make download-st-sdk ST_SDK_FAMILIES=F1
make download-st-sdk-all
make fix-st-sdk-submodules ST_SDK_FAMILIES=F1
make st-catalog
make resolve-chip CHIP=STM32F103C8T6
make sdk-setup
```

### 手册解析

```bash
make manual-web
make manual-test
```

### 完整流水线

```bash
make run CONFIG=examples/project_config.json
```

### OpenCode

```bash
scripts/install_opencode_source_deps.sh
scripts/validate_opencode_embedded_minimal.sh
scripts/run_opencode.sh providers
scripts/run_opencode_source_bridge.sh
```

### OpenCode 嵌入式工具

```bash
python -m embedded_driver_pipeline opencode-tool project-context --cwd <工程目录>
python -m embedded_driver_pipeline opencode-tool manual-search --cwd <工程目录> --query "关键词"
python -m embedded_driver_pipeline opencode-tool build --cwd <工程目录> --command "make build"
python -m embedded_driver_pipeline opencode-tool serial-capture --cwd <工程目录> --port auto --baud 115200 --seconds 5
```

## 17. 模型和工具分工

### Kimi / Moonshot

用途：

- 原理图图片页分析。
- 扫描页/图片表格语义解析。
- 手册中图片内容解析。

配置：

```env
MOONSHOT_API_KEY=...
```

### DeepSeek

用途：

- 需求对话。
- 需求摘要整理。
- OpenCode 默认模型供应商。
- 旧流水线中的 DeepSeek 工具调用模式。

配置：

```env
DEEPSEEK_API_KEY=...
```

### OpenCode

用途：

- 直接在真实 STM32 工程中读文件、改文件、运行构建、查看串口。
- 复用优秀开源代码 agent 的工具层和交互能力。
- embedded-agent 通过插件给它补嵌入式项目上下文和工具。

## 18. 当前支持范围

已经具备较完整支持：

- STM32 GCC Makefile 工程。
- STM32 F1/F4/G0/H7/L4 族模板。
- 本地 STM32Cube SDK 索引。
- 原理图/手册/需求/代码生成上下文串联。
- OpenCode 工具适配。
- 构建、串口、修复闭环。
- 低功耗、资源预算、RTOS 的结构化 profile 和 contract 上下文。
- OpenCode 侧 `embedded_quality_gates` 基础检查，覆盖危险 C 用法、Makefile 源文件、资源预算、低功耗和 RTOS 规则。
- 可选 CubeMX 工程基座：上传 CubeMX 生成的 Makefile/CMake 工程 zip、文件夹或 `.ioc` 后，生成阶段优先复制该工程作为 `output/stm32_project`，OpenCode 在现有工程上增量开发。

正在逐步增强或需要真实项目继续验证：

- 更多 STM32 系列模板。
- 非 STM32 MCU。
- RTOS 工程模板。
- 低功耗专用模板和真实电流测量闭环。
- CubeMX `.ioc` 深度解析、自动再生成和冲突修复。
- 更强的寄存器级自动调试。
- 更稳定的真实烧录/串口自动修复闭环。
- 多模块增量修复时的上下文压缩和缓存命中率。

## 19. 当前已知边界和风险

### 19.1 硬件解析不是绝对可信

`pin_map.json` 和 `board_profile.json` 来自 OCR、图片解析、文本解析和模型判断。必须人工核查后再进入需求对话和工程生成。

### 19.2 编译通过不等于板上正确运行

常见风险：

- 时钟源不对。
- UART TX/RX 线序不对。
- GPIO 极性不对。
- 中断优先级不对。
- 调试串口和业务串口混用。
- 链接脚本 Flash/RAM 大小不匹配。
- 启动文件和 device define 不匹配。

### 19.3 手册解析需要质量控制

文本型 PDF 通常效果好；扫描页、图片页、复杂表格可能需要 OCR 或 Kimi 图像语义解析。解析结果已缓存，但首次解析成本较高。

### 19.4 OpenCode 工具调用仍需约束

OpenCode 能力强，但需要通过 `.opencode` 权限、contracts、skills 和工具说明限制：

- 不改 SDK。
- 不重写全工程。
- 不盲目生成无关外设。
- 没有 `power_profile` 时不声明低功耗达标。
- 没有 `resource_budget` 时不声明低占用达标。
- 没有 `rtos_profile.enabled=true` 时不主动引入 RTOS。
- 不重复读取大量文件。
- 不留下占位实现。

### 19.5 换板适配仍依赖模板覆盖

如果目标芯片系列没有模板或 SDK 目录不完整，embedded-agent 能识别风险，但不能凭空保证生成可烧录工程。需要补：

- MCU capability JSON。
- template index。
- startup/linker/HAL conf 模板。
- SDK 下载和 catalog 数据。

## 20. 推荐换开发板流程

1. 复制仓库到新电脑。
2. 执行：

```bash
make install
scripts/install_opencode_source_deps.sh
```

3. 配置 `.env`。
4. 下载对应 STM32 SDK：

```bash
make download-st-sdk ST_SDK_FAMILIES=F1
make st-catalog
```

5. 启动：

```bash
make web
```

6. 新建项目，选择具体芯片。
7. 上传原理图、模块手册、需求资料。
8. 解析资料。
9. 人工核查：

```text
pin_map.json
hardware_knowledge.md
board_profile.json
```

10. 输入 `yes` 确认硬件事实。
11. 需求对话，直到 `requirements.md` 可用于生成。
12. 初始化模板或恢复模板。
13. 打开 OpenCode 代码智能体终端。
14. 在 OpenCode 里先调用 `embedded_project_context`。
15. 涉及手册细节时调用 `embedded_manual_search`。
16. 生成/修改代码后调用 `embedded_build_project`。
17. 烧录后调用 `embedded_serial_capture`。
18. 有问题时使用调试修复，描述现象并附串口日志。

## 21. 项目最终价值

embedded-agent 当前的价值可以概括为：

```text
把嵌入式开发中分散、容易丢失、容易误用的信息
整理成代码智能体能可靠读取的上下文和工具，
让 OpenCode 这类代码 agent 在真实 STM32 工程里更安全地生成和修复代码。
```

它可以显著减少以下问题：

- AI 不知道真实引脚，乱用开发板默认引脚。
- 手册太长，模型靠记忆猜协议。
- 需求对话混乱，后续代码生成补脑。
- 模板缺失，生成工程结构不稳定。
- 新增源文件忘进 Makefile。
- 编译过但串口无日志，无法定位上板问题。
- 修复时反复重读全工程，改动范围失控。
- debug 没开关，发布时只能手删代码。

但它不是替代工程师判断的系统。硬件事实、关键接口、烧录/串口连接和最终板上行为仍需要人工确认和真实验证。
