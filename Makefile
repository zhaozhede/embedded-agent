# 可在 .env 或环境变量中填写 Key 后运行 make run / Set keys in .env or environment, then run make run
-include .env
MOONSHOT_API_KEY ?= ...
DEEPSEEK_API_KEY ?= ...

PYTHON ?= python3
CONFIG ?= examples/project_config.json
SDK_PATH ?= sdks/stm32/st_sdks/STM32CubeF1
SDK_OUT ?= out/sdk-index
CATALOG ?= out/stm32_catalog.json
WEB_HOST ?= 127.0.0.1
WEB_PORT ?= 4173
USER_FILE_ROOT ?= user_file
MANUAL_ROOT ?= manual_library
CHIP ?= STM32F103C8T6
MANUAL_PARSER_DIR ?= local-ai-pdf-parser

export MOONSHOT_API_KEY
export DEEPSEEK_API_KEY

.PHONY: help run index-sdk st-catalog resolve-chip web manual-install manual-web manual-test test compile check-keys

help:
	@echo "可用伪指令 / Available targets:"
	@echo "  make run        运行 原理图 -> SDK -> 驱动 -> 编译/烧录/验证 流水线 / Run schematic -> SDK -> driver -> build/flash/verify pipeline"
	@echo "  make index-sdk  仅索引 SDK / Index SDK only"
	@echo "  make st-catalog 扫描已下载 ST 全系芯片 / Scan downloaded ST chip catalog"
	@echo "  make resolve-chip CHIP=STM32F103C8T6  解析芯片到 SDK / Resolve chip to SDK"
	@echo "  make web        启动本地可视化界面 / Start local visualization UI"
	@echo "                  会自动释放同一仓库遗留的 Web 端口占用 / Auto-releases stale web server from this repo"
	@echo "  make manual-install 安装手册解析器依赖 / Install manual parser dependencies"
	@echo "  make manual-web 启动手册解析器独立界面 / Start standalone manual parser UI"
	@echo "  make manual-test 运行手册解析器测试 / Run manual parser tests"
	@echo "  make test       运行单元测试 / Run unit tests"
	@echo "  make compile    编译检查 Python 文件 / Compile Python files"
	@echo ""
	@echo "变量 / Variables:"
	@echo "  CONFIG=$(CONFIG)"
	@echo "  SDK_PATH=$(SDK_PATH)"
	@echo "  SDK_OUT=$(SDK_OUT)"
	@echo "  CATALOG=$(CATALOG)"
	@echo "  WEB=http://$(WEB_HOST):$(WEB_PORT)"
	@echo "  USER_FILE_ROOT=$(USER_FILE_ROOT)"
	@echo "  MANUAL_ROOT=$(MANUAL_ROOT)"
	@echo "  MANUAL_PARSER_DIR=$(MANUAL_PARSER_DIR)"

check-keys:
	@test "$(MOONSHOT_API_KEY)" != "..." || (echo "请在 Makefile 或环境变量中设置 MOONSHOT_API_KEY / Please set MOONSHOT_API_KEY in Makefile or environment"; exit 1)
	@test "$(DEEPSEEK_API_KEY)" != "..." || (echo "请在 Makefile 或环境变量中设置 DEEPSEEK_API_KEY / Please set DEEPSEEK_API_KEY in Makefile or environment"; exit 1)
	@test "$(MOONSHOT_API_KEY)" != "\"...\"" || (echo "请在 Makefile 或环境变量中设置 MOONSHOT_API_KEY / Please set MOONSHOT_API_KEY in Makefile or environment"; exit 1)
	@test "$(DEEPSEEK_API_KEY)" != "\"...\"" || (echo "请在 Makefile 或环境变量中设置 DEEPSEEK_API_KEY / Please set DEEPSEEK_API_KEY in Makefile or environment"; exit 1)

run: check-keys
	$(PYTHON) -m embedded_driver_pipeline run --config $(CONFIG)

index-sdk:
	$(PYTHON) -m embedded_driver_pipeline index-sdk --sdk-path $(SDK_PATH) --out-dir $(SDK_OUT)

st-catalog:
	$(PYTHON) -m embedded_driver_pipeline st-catalog --out $(CATALOG)

resolve-chip:
	$(PYTHON) -m embedded_driver_pipeline resolve-chip --chip $(CHIP) --catalog $(CATALOG)

web: check-keys
	$(PYTHON) -m embedded_driver_pipeline web --host $(WEB_HOST) --port $(WEB_PORT) --catalog $(CATALOG) --config $(CONFIG) --user-file-root $(USER_FILE_ROOT) --manual-root $(MANUAL_ROOT)

manual-install:
	$(MAKE) -C $(MANUAL_PARSER_DIR) install

manual-web: check-keys
	@if [ -n "$$MOONSHOT_API_KEY" ] && [ -z "$$KIMI_API_KEY" ]; then export KIMI_API_KEY="$$MOONSHOT_API_KEY"; fi; \
	$(MAKE) -C $(MANUAL_PARSER_DIR) web

manual-test:
	$(MAKE) -C $(MANUAL_PARSER_DIR) test

test:
	$(PYTHON) -m unittest discover -v

compile:
	$(PYTHON) -m compileall embedded_driver_pipeline tests
