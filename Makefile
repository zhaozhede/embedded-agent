# 填写这两个 Key 后运行 make run / Fill these two keys, then run make run
MOONSHOT_API_KEY ?= sk-htbNN4LyJXf5ZxwxZgPYWf86iYaNSNvNuyTq9DnUvnxoEZYe
DEEPSEEK_API_KEY ?= sk-d4ecd70a8a0348bcb37a004caa5de881

PYTHON ?= python3
CONFIG ?= examples/project_config.json
SDK_PATH ?= sdks/stm32/st_sdks/STM32CubeF1
SDK_OUT ?= out/sdk-index

export MOONSHOT_API_KEY
export DEEPSEEK_API_KEY

.PHONY: help run index-sdk test compile check-keys

help:
	@echo "可用伪指令 / Available targets:"
	@echo "  make run        运行 原理图 -> SDK -> 驱动 -> 编译/烧录/验证 流水线 / Run schematic -> SDK -> driver -> build/flash/verify pipeline"
	@echo "  make index-sdk  仅索引 SDK / Index SDK only"
	@echo "  make test       运行单元测试 / Run unit tests"
	@echo "  make compile    编译检查 Python 文件 / Compile Python files"
	@echo ""
	@echo "变量 / Variables:"
	@echo "  CONFIG=$(CONFIG)"
	@echo "  SDK_PATH=$(SDK_PATH)"
	@echo "  SDK_OUT=$(SDK_OUT)"

check-keys:
	@test "$(MOONSHOT_API_KEY)" != "..." || (echo "请在 Makefile 或环境变量中设置 MOONSHOT_API_KEY / Please set MOONSHOT_API_KEY in Makefile or environment"; exit 1)
	@test "$(DEEPSEEK_API_KEY)" != "..." || (echo "请在 Makefile 或环境变量中设置 DEEPSEEK_API_KEY / Please set DEEPSEEK_API_KEY in Makefile or environment"; exit 1)

run: check-keys
	$(PYTHON) -m embedded_driver_pipeline run --config $(CONFIG)

index-sdk:
	$(PYTHON) -m embedded_driver_pipeline index-sdk --sdk-path $(SDK_PATH) --out-dir $(SDK_OUT)

test:
	$(PYTHON) -m unittest discover -v

compile:
	$(PYTHON) -m compileall embedded_driver_pipeline tests
