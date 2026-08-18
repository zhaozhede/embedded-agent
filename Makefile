# 可在 .env 或环境变量中填写 Key 后运行 make run / Set keys in .env or environment, then run make run
-include .env
MOONSHOT_API_KEY ?= ...
DEEPSEEK_API_KEY ?= ...

ROOT_DIR := $(CURDIR)
VENV ?= $(ROOT_DIR)/.venv
PYTHON ?= $(VENV)/bin/python
PIP ?= $(PYTHON) -m pip
CONFIG ?= examples/project_config.json
SDK_PATH ?= sdks/stm32/st_sdks/STM32CubeF1
SDK_OUT ?= out/sdk-index
CATALOG ?= out/stm32_catalog.json
ST_SDK_ROOT ?= sdks/stm32/st_sdks
ST_CHIP_DATA_ROOT ?= sdks/stm32/chip_data/chip-data
ST_SDK_FAMILIES ?= F1
ST_INCLUDE_CMSIS_SVD ?= 0
WEB_HOST ?= 127.0.0.1
WEB_PORT ?= 4173
USER_FILE_ROOT ?= user_file
MANUAL_ROOT ?= manual_library
CHIP ?= STM32F103C8T6
MANUAL_PARSER_DIR ?= local-ai-pdf-parser

export MOONSHOT_API_KEY
export DEEPSEEK_API_KEY

ST_DOWNLOAD_EXTRA :=
ifeq ($(ST_INCLUDE_CMSIS_SVD),1)
ST_DOWNLOAD_EXTRA += --include-cmsis-svd
endif

.PHONY: help install setup run index-sdk download-st-sdk download-st-sdk-all fix-st-sdk-submodules sdk-setup st-catalog resolve-chip web manual-install manual-web manual-test test compile check-keys check-kimi-key check-portable

help:
	@echo "可用伪指令 / Available targets:"
	@echo "  make install    创建根目录统一虚拟环境并安装依赖 / Create the single root virtualenv and install dependencies"
	@echo "  make setup      一键初始化：依赖、系统工具链检查、芯片目录与 OpenCode 准备（不下载 SDK）/ One-shot setup: deps, toolchain, catalog, OpenCode (no SDK download)"
	@echo "  make check-portable  检查 user_file 示例中是否残留本机绝对路径 / Check for machine-specific paths in examples"
	@echo "  make run        运行 原理图 -> SDK -> 驱动 -> 编译/烧录/验证 流水线 / Run schematic -> SDK -> driver -> build/flash/verify pipeline"
	@echo "  make index-sdk  仅索引 SDK / Index SDK only"
	@echo "  make download-st-sdk ST_SDK_FAMILIES=F1  下载 STM32Cube SDK 和芯片数据 / Download STM32Cube SDK and chip data"
	@echo "  make download-st-sdk-all                 下载 ST 全系列 SDK / Download all ST SDK families"
	@echo "  make sdk-setup                           下载默认 SDK 并刷新芯片目录 / Download default SDK and rebuild catalog"
	@echo "  make st-catalog 扫描已下载 ST 全系芯片 / Scan downloaded ST chip catalog"
	@echo "  make resolve-chip CHIP=STM32F103C8T6  解析芯片到 SDK / Resolve chip to SDK"
	@echo "  make web        启动本地可视化界面 / Start local visualization UI"
	@echo "                  会自动释放同一仓库遗留的 Web 端口占用 / Auto-releases stale web server from this repo"
	@echo "  make manual-install 等同 make install，兼容旧命令 / Alias for make install"
	@echo "  make manual-web 启动手册解析模块独立界面 / Start standalone manual parser UI"
	@echo "  make manual-test 运行手册解析模块测试 / Run manual parser tests"
	@echo "  make test       运行单元测试 / Run unit tests"
	@echo "  make compile    编译检查 Python 文件 / Compile Python files"
	@echo ""
	@echo "变量 / Variables:"
	@echo "  PYTHON=$(PYTHON)"
	@echo "  CONFIG=$(CONFIG)"
	@echo "  SDK_PATH=$(SDK_PATH)"
	@echo "  SDK_OUT=$(SDK_OUT)"
	@echo "  CATALOG=$(CATALOG)"
	@echo "  ST_SDK_ROOT=$(ST_SDK_ROOT)"
	@echo "  ST_CHIP_DATA_ROOT=$(ST_CHIP_DATA_ROOT)"
	@echo "  ST_SDK_FAMILIES=$(ST_SDK_FAMILIES)"
	@echo "  ST_INCLUDE_CMSIS_SVD=$(ST_INCLUDE_CMSIS_SVD)"
	@echo "  WEB=http://$(WEB_HOST):$(WEB_PORT)"
	@echo "  USER_FILE_ROOT=$(USER_FILE_ROOT)"
	@echo "  MANUAL_ROOT=$(MANUAL_ROOT)"
	@echo "  MANUAL_PARSER_DIR=$(MANUAL_PARSER_DIR)"

check-keys:
	@test -n "$(MOONSHOT_API_KEY)" || (echo "请在 Makefile 或环境变量中设置 MOONSHOT_API_KEY / Please set MOONSHOT_API_KEY in Makefile or environment"; exit 1)
	@test -n "$(DEEPSEEK_API_KEY)" || (echo "请在 Makefile 或环境变量中设置 DEEPSEEK_API_KEY / Please set DEEPSEEK_API_KEY in Makefile or environment"; exit 1)
	@test "$(MOONSHOT_API_KEY)" != "..." || (echo "请在 Makefile 或环境变量中设置 MOONSHOT_API_KEY / Please set MOONSHOT_API_KEY in Makefile or environment"; exit 1)
	@test "$(DEEPSEEK_API_KEY)" != "..." || (echo "请在 Makefile 或环境变量中设置 DEEPSEEK_API_KEY / Please set DEEPSEEK_API_KEY in Makefile or environment"; exit 1)
	@test "$(MOONSHOT_API_KEY)" != "\"...\"" || (echo "请在 Makefile 或环境变量中设置 MOONSHOT_API_KEY / Please set MOONSHOT_API_KEY in Makefile or environment"; exit 1)
	@test "$(DEEPSEEK_API_KEY)" != "\"...\"" || (echo "请在 Makefile 或环境变量中设置 DEEPSEEK_API_KEY / Please set DEEPSEEK_API_KEY in Makefile or environment"; exit 1)

check-kimi-key:
	@test -n "$(MOONSHOT_API_KEY)" || (echo "请在 Makefile 或环境变量中设置 MOONSHOT_API_KEY / Please set MOONSHOT_API_KEY in Makefile or environment"; exit 1)
	@test "$(MOONSHOT_API_KEY)" != "..." || (echo "请在 Makefile 或环境变量中设置 MOONSHOT_API_KEY / Please set MOONSHOT_API_KEY in Makefile or environment"; exit 1)
	@test "$(MOONSHOT_API_KEY)" != "\"...\"" || (echo "请在 Makefile 或环境变量中设置 MOONSHOT_API_KEY / Please set MOONSHOT_API_KEY in Makefile or environment"; exit 1)

install:
	python3 -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt

setup:
	@echo "[1/5] 系统工具链检查 / System toolchain check"
	@command -v make >/dev/null 2>&1 || { echo "缺少 make，请先安装：sudo apt install make" >&2; exit 1; }
	@command -v arm-none-eabi-gcc >/dev/null 2>&1 || { echo "缺少 arm-none-eabi-gcc（STM32 构建必需），Ubuntu 安装：sudo apt install gcc-arm-none-eabi" >&2; exit 1; }
	@command -v st-flash >/dev/null 2>&1 || command -v openocd >/dev/null 2>&1 || { echo "提示：未检测到烧录工具 st-flash/openocd，上板烧录前请安装（sudo apt install stlink-tools openocd）" >&2; }
	@echo "[2/5] 创建虚拟环境并安装依赖 / Create venv and install deps"
	@test -x $(VENV)/bin/python || $(MAKE) install
	@$(PYTHON) -c "import fastapi, pymupdf, pyserial" 2>/dev/null || $(MAKE) install
	@echo "[3/5] 检查芯片目录 / Check chip catalog"
	@test -f $(CATALOG) && echo "芯片目录已就绪：$(CATALOG)（发行版自带，无需下载 SDK）" || \
		{ echo "缺少 $(CATALOG)。项目基于上传的 CubeMX 工程运行，不依赖独立 SDK；如需重建芯片目录，执行：make download-st-sdk && make st-catalog" >&2; }
	@echo "[4/5] 准备 OpenCode 代码智能体 / Prepare OpenCode code agent"
	@if [ -d tools/opencode ] || [ -x .tools/bin/opencode ] || command -v opencode >/dev/null 2>&1; then \
		echo "OpenCode 已可用 / OpenCode available"; \
	else \
		echo "未检测到 OpenCode，请执行：scripts/download_opencode.sh 后 scripts/install_opencode_source_deps.sh"; \
	fi
	@echo "[5/5] 初始化完成 / Setup done"
	@echo "下一步 / Next: 复制 .env.example 为 .env 并填写 API Key，然后 make web"

check-portable:
	@if grep -rl '/home/' user_file --include='*.sh' --include='*.json' --include='*.md' --include='*.jsonl' 2>/dev/null; then \
		echo "发现 user_file 中残留本机绝对路径，请先运行 scripts/sanitize_examples.sh" >&2; exit 1; \
	fi
	@echo "OK: user_file 示例中无本机绝对路径 / No machine-specific paths in examples"

run: check-keys
	$(PYTHON) -m embedded_driver_pipeline run --config $(CONFIG)

index-sdk:
	$(PYTHON) -m embedded_driver_pipeline index-sdk --sdk-path $(SDK_PATH) --out-dir $(SDK_OUT)

download-st-sdk:
	$(PYTHON) -m embedded_driver_pipeline download-st-sdk --families "$(ST_SDK_FAMILIES)" --sdk-root "$(ST_SDK_ROOT)" --chip-data-root "$(ST_CHIP_DATA_ROOT)" --fix-submodules $(ST_DOWNLOAD_EXTRA)

download-st-sdk-all:
	$(MAKE) download-st-sdk ST_SDK_FAMILIES=all

fix-st-sdk-submodules:
	$(PYTHON) -m embedded_driver_pipeline fix-st-sdk-submodules --sdk-root "$(ST_SDK_ROOT)" --families "$(ST_SDK_FAMILIES)"

sdk-setup:
	$(MAKE) download-st-sdk
	$(MAKE) st-catalog

st-catalog:
	$(PYTHON) -m embedded_driver_pipeline st-catalog --sdk-root "$(ST_SDK_ROOT)" --chip-data-root "$(ST_CHIP_DATA_ROOT)" --out $(CATALOG)

resolve-chip:
	$(PYTHON) -m embedded_driver_pipeline resolve-chip --chip $(CHIP) --catalog $(CATALOG) --sdk-root "$(ST_SDK_ROOT)" --chip-data-root "$(ST_CHIP_DATA_ROOT)"

web: check-keys
	$(PYTHON) -m embedded_driver_pipeline web --host $(WEB_HOST) --port $(WEB_PORT) --catalog $(CATALOG) --config $(CONFIG) --user-file-root $(USER_FILE_ROOT) --manual-root $(MANUAL_ROOT)

manual-install: install

manual-web: check-kimi-key
	cd $(MANUAL_PARSER_DIR) && PYTHONPATH=$(ROOT_DIR)/$(MANUAL_PARSER_DIR) $(PYTHON) -m app.main --web --open-browser

manual-test:
	PYTHONPATH=$(ROOT_DIR)/$(MANUAL_PARSER_DIR) $(PYTHON) -m pytest $(MANUAL_PARSER_DIR)/tests -q

test:
	$(PYTHON) -m unittest discover -v

compile:
	$(PYTHON) -m compileall embedded_driver_pipeline tests $(MANUAL_PARSER_DIR)/app $(MANUAL_PARSER_DIR)/tests
