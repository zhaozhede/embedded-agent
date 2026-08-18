# Embedded Agent

本项目是一个本地运行的嵌入式开发智能体，面向 STM32 等 MCU 项目完成资料解析、需求澄清、工程生成、编译、烧录和串口验证。

核心流程：

1. Kimi K2.6 解析原理图、图片页和手册图表；
2. 本地解析技术手册和 SDK；
3. DeepSeek V4 Pro 进行需求对话、工程计划、代码生成和小步修复；
4. 本地执行 `make build`、`make flash`、串口日志验证和静态质量检查；
5. 将项目资料、生成工程、报告、模型调用日志和调试经验保存在本地工作区。

## 环境

项目统一使用根目录一个虚拟环境，不再给 `local-ai-pdf-parser` 单独维护 `.venv`。

```bash
cp .env.example .env
make install
```

在根目录 `.env` 填写：

```env
MOONSHOT_API_KEY=sk-...
DEEPSEEK_API_KEY=sk-...
```

`MOONSHOT_API_KEY` 是 embedded-agent 统一的 Kimi API Key，原理图解析和手册解析图像语义都使用它。`KIMI_API_KEY` 只保留旧配置兼容，新配置不要再单独填写。

默认 Python：

```bash
.venv/bin/python
```

## 克隆后快速上手

系统依赖（Ubuntu）：

```bash
sudo apt install make git python3 python3-venv gcc-arm-none-eabi
# 上板烧录需要（二选一）：
sudo apt install stlink-tools        # ST-Link 烧录
# 或 sudo apt install openocd        # OpenOCD 烧录
```

一键初始化（依赖安装、芯片目录检查、OpenCode 检查；不下载 ST SDK）：

```bash
cp .env.example .env   # 填入 MOONSHOT_API_KEY / DEEPSEEK_API_KEY
make setup
```

`make setup` 会按顺序执行：

1. 检查系统工具链（make、arm-none-eabi-gcc、烧录工具）；
2. 创建 `.venv` 并安装 Python 依赖（缺依赖时才重装）；
3. 检查芯片目录 `out/stm32_catalog.json`（发行版自带，项目选择芯片用，无需下载 SDK）；
4. 检查 OpenCode 代码智能体是否可用，缺失时提示执行 `scripts/download_opencode.sh` 和 `scripts/install_opencode_source_deps.sh`。

说明：项目以 CubeMX 生成的 Makefile/CMake 工程为基座运行，工程自带 HAL/SDK（`Drivers/`），不需要独立下载 ST SDK。`make download-st-sdk` / `make st-catalog` 仅用于重建芯片目录（可选）。

初始化完成后启动 Web 工作台：

```bash
make web
# 打开 http://127.0.0.1:4173
```

可选：克隆后先还原示例项目中的路径占位符，让 `user_file/` 示例可直接使用：

```bash
scripts/restore_example_paths.sh
```

提交代码前可用 `make check-portable` 检查示例中是否残留本机绝对路径；发现残留时运行 `scripts/sanitize_examples.sh` 清理（会把非脚本文件中的仓库根路径替换为 `<REPO_ROOT>` 占位符）。

## 示例项目说明

`user_file/` 下的项目目录是实际使用示例（故意入库，用于展示完整流程产物）：

| 项目 | 状态 | 说明 |
|------|------|------|
| `100ask_stm32f103_mini` | 完成 | 100ASK STM32F103 最小系统板：原理图解析、CubeMX 基座、生成工程、质量门禁报告 |
| `stm32f103c8t6_mini` | 完成 | STM32F103C8T6 最小板 + ESP8266/IMU 场景（含串口验证报告） |
| `stm32_imu` | 完成 | IMU 采集场景，含上传原理图和完整生成工程 |
| `stm32F407_project_20260611123651` | 新建 | F407 项目占位，尚未开始解析 |

说明：

- `output/stm32_project/build/` 下的编译产物（`.o`/`.elf`/`.bin` 等）已从 git 移除并加入 `.gitignore`，克隆后可通过 `make all` 重建；
- 克隆后这些示例中的绝对路径已被替换为 `<REPO_ROOT>` 占位符，运行 `scripts/restore_example_paths.sh` 可还原为当前仓库根；在 Web 工作台重新生成项目时会自动使用当前仓库路径；
- `chat_history.jsonl`、`logs/model_calls.jsonl` 是真实需求对话与模型调用记录（不含 API Key），用于展示流程，介意隐私可自行删除；
- 示例中记录的文件路径与模型输出摘要仅供参考，不代表当前机器上的真实工程位置。

## 常用命令

```bash
make web
```

启动本地 Web 工作台，默认地址：`http://127.0.0.1:4173`。

```bash
make download-st-sdk ST_SDK_FAMILIES=F1
make st-catalog
make resolve-chip CHIP=STM32F103C8T6
```

可选：下载 ST SDK 并重建芯片目录。项目基于 CubeMX 工程基座运行时不依赖独立 SDK，芯片目录由发行版自带；只有需要重建 `out/stm32_catalog.json`（例如新增芯片数据）时才需要执行。需要全系列时使用：

```bash
make download-st-sdk-all
```

下载脚本已经整合进主项目，也可以直接调用：

```bash
scripts/download_stm32_sdk.sh --families F1 --fix-submodules
```

```bash
make manual-web
```

启动内置手册解析模块的独立界面，默认地址：`http://127.0.0.1:7860`。

```bash
make test
make manual-test
```

分别运行主项目 unittest 和手册解析模块 pytest。

## Web 项目工作区

项目工作区位于 `user_file/<project_name>`。

主要能力：

- 新建项目时必须选择芯片目录中的具体芯片，避免手输型号误识别；
- 上传原理图、模块手册和需求资料；
- 原理图/图片/扫描页进入 Kimi 解析，文本型 PDF 和 Markdown 本地解析；
- 手册进入 `manual_library` 后可被项目选择，DeepSeek 可通过本地 `manual_search` 工具检索手册片段；
- 需求对话保存到 `chat_history.jsonl`，并生成 `requirements.md`；
- 生成工程使用本地 STM32 模板基座，DeepSeek 按计划分批生成和修复；
- 修复轮只允许小补丁，静态扫描禁止 TODO、空函数和占位逻辑通过；
- 开发板预检会检查烧录方式、串口和调试工具；
- 运行验证需要串口出现与实际逻辑匹配的 `[BOOT]`、`[INIT]`、ESP8266 AT 等日志；
- 可删除/回退生成工程，保留或重置需求对话按按钮语义执行。

## 手册解析模块

`local-ai-pdf-parser` 现在作为 embedded-agent 的内置模块存在，依赖由根目录 `requirements.txt` 统一安装。

它负责：

- 解析技术手册 PDF 的文本层；
- 识别章节、表格、代码块和图表；
- 将图表按需交给 Kimi K2.6 做中文语义解析；
- 输出 `document.md`、`document.pdf_like.md`、`document.json`、`chunks.jsonl`、`document.html`；
- 为项目对话提供可检索的手册片段，而不是一次性把整本手册塞给 DeepSeek。

主项目通过 `embedded_driver_pipeline/manual_parser_bridge.py` 调用该模块。桥接层优先使用根目录 `.venv/bin/python`。

## 模型接口

- Kimi K2.6：`https://api.moonshot.cn/v1/chat/completions`，模型 `kimi-k2.6`，API Key 为 `MOONSHOT_API_KEY`；
- DeepSeek V4 Pro：`https://api.deepseek.com/chat/completions`，模型 `deepseek-v4-pro`，API Key 为 `DEEPSEEK_API_KEY`。
- OpenCode 工程生成后端默认通过 `scripts/run_opencode_source_bridge.sh` 从 `tools/opencode` 源码启动 headless server，并使用 SDK 事件流驱动生成；模型默认 `deepseek/deepseek-v4-pro`，读取 `DEEPSEEK_API_KEY`。首次使用先执行 `scripts/install_opencode_source_deps.sh`。

注意：`kimi-k2.6`、`deepseek-v4-pro` 是约定模型名，需要你的账号在该服务上可用，否则解析/生成会失败；API Key 只填在本地 `.env`，不会提交到 git。

默认所有提示词和可见输出使用中文。DeepSeek 工具调用会明确说明调用的是本地工具，例如 `manual_search`。

## 关键目录

- `embedded_driver_pipeline/`：主流水线、Web 后端、项目工作区、模型调用、工程生成和验证；
- `embedded_driver_pipeline/web_static/`：本地 Web 前端；
- `local-ai-pdf-parser/`：内置手册解析模块；
- `scripts/download_stm32_sdk.sh`：主项目维护的 STM32Cube SDK 下载入口；
- `scripts/sanitize_examples.sh` / `scripts/restore_example_paths.sh`：示例路径清理与还原（提交前清理、克隆后还原）；
- `examples/project_config.json`：`make run` 使用的项目配置示例；
- `manual_library/`：上传并解析后的全局手册库；
- `user_file/`：用户项目工作区；
- `templates/stm32/`：本地 STM32 模板基座；
- `out/`：芯片目录和 SDK 索引等缓存输出；
- `logs/model_calls.jsonl`：项目内模型调用日志。

## 输出

项目输出通常包含：

- `hardware_knowledge.md`
- `pin_map.json`
- `derived/document_index.json`
- `derived/module_knowledge.md`
- `derived/selected_manuals.md`
- `output/stm32_project/`
- `build_report.json`
- `flash_report.json`
- `verify_report.json`
- `pipeline_summary.json`
- `experience/experience.jsonl`
