# embedded-agent overlay begin
# 本文件由 embedded-agent 维护，用于把 AI 生成的 BSP 和业务模块接入 CubeMX Makefile。
# CubeMX 重新生成工程时保留本文件，并在 Makefile 中通过 -include embedded_agent.mk 接入。

DEBUG ?= 1

AGENT_C_SOURCES := \
$(wildcard Core/Src/driver_api.c) \
$(wildcard Core/Src/debug_log.c) \
$(wildcard Core/Src/ea_bsp/*.c) \
$(wildcard Core/Src/ea_modules/*.c) \
$(wildcard Core/Src/modules/*.c) \
$(wildcard Src/driver_api.c) \
$(wildcard Src/debug_log.c) \
$(wildcard Src/ea_bsp/*.c) \
$(wildcard Src/ea_modules/*.c) \
$(wildcard Src/modules/*.c)

C_SOURCES += $(AGENT_C_SOURCES)
C_INCLUDES += \
-ICore/Inc \
-ICore/Inc/ea_bsp \
-ICore/Inc/ea_modules \
-ICore/Inc/modules \
-IInc \
-IInc/ea_bsp \
-IInc/ea_modules \
-IInc/modules
C_DEFS += -DBOARD_ENABLE_DEBUG_LOG=$(DEBUG) -DBOARD_ENABLE_STATE_LOG=$(DEBUG)

# 用户本地覆盖配置。需要固定烧录器、串口或验证命令时，创建 embedded_agent.local.mk。
# 例如：
#   EMBEDDED_AGENT_SERIAL_PORT := /dev/serial/by-id/usb-xxx
#   EMBEDDED_AGENT_FLASH_CMD := st-flash write $(BUILD_DIR)/$(TARGET).bin 0x08000000
-include embedded_agent.local.mk

EMBEDDED_AGENT_ELF ?= $(BUILD_DIR)/$(TARGET).elf
EMBEDDED_AGENT_BIN ?= $(BUILD_DIR)/$(TARGET).bin
EMBEDDED_AGENT_FLASH_ADDR ?= 0x08000000
EMBEDDED_AGENT_OPENOCD_INTERFACE ?= interface/stlink.cfg
EMBEDDED_AGENT_OPENOCD_TARGET ?= target/stm32f1x.cfg
EMBEDDED_AGENT_SERIAL_PORT ?= auto
EMBEDDED_AGENT_SERIAL_BAUD ?= 115200
EMBEDDED_AGENT_FLASH_CMD ?=
EMBEDDED_AGENT_RESET_CMD ?=
EMBEDDED_AGENT_MONITOR_CMD ?=
EMBEDDED_AGENT_VERIFY_CMD ?=


# embedded-agent overlay end

# embedded-agent managed commands begin
# 下面的目标由 embedded-agent 托管。代码智能体可以维护源文件清单，但不要删除本命令块。
.DEFAULT_GOAL := all
.PHONY: help ea-help flash reset monitor serial verify doctor size

help: ea-help

ea-help:
	@echo "embedded-agent 常用命令："
	@echo "  make all      编译 CubeMX 工程，生成 elf/bin/hex 等固件产物。"
	@echo "  make size     显示当前固件的段大小和总大小。"
	@echo "  make flash    先编译，再自动使用 OpenOCD 或 st-flash 烧录；也可用 EMBEDDED_AGENT_FLASH_CMD 覆盖。"
	@echo "  make reset    使用 OpenOCD 复位目标板；也可用 EMBEDDED_AGENT_RESET_CMD 覆盖。"
	@echo "  make monitor  自动打开串口日志；也可用 EMBEDDED_AGENT_MONITOR_CMD 覆盖。"
	@echo "  make serial   monitor 的别名。"
	@echo "  make verify   按 EMBEDDED_AGENT_VERIFY_CMD 执行板上验证；未配置时给出提示。"
	@echo "  make doctor   检查常见编译、烧录和调试工具是否在 PATH 中。"

size: $(BUILD_DIR)/$(TARGET).elf
	$(SZ) $<

flash: all
	@cmd="$(EMBEDDED_AGENT_FLASH_CMD)"; \
	if [ -n "$$cmd" ]; then \
		eval "$$cmd"; \
	elif command -v openocd >/dev/null 2>&1 && [ -n "$(EMBEDDED_AGENT_OPENOCD_TARGET)" ]; then \
		openocd -f "$(EMBEDDED_AGENT_OPENOCD_INTERFACE)" -f "$(EMBEDDED_AGENT_OPENOCD_TARGET)" -c "program $(EMBEDDED_AGENT_ELF) verify reset exit"; \
	elif command -v st-flash >/dev/null 2>&1; then \
		st-flash write "$(EMBEDDED_AGENT_BIN)" "$(EMBEDDED_AGENT_FLASH_ADDR)"; \
	else \
		echo "未找到可用烧录命令。请安装 openocd/st-flash，或在 embedded_agent.local.mk 配置 EMBEDDED_AGENT_FLASH_CMD。"; \
		echo "示例：EMBEDDED_AGENT_FLASH_CMD := st-flash write $(BUILD_DIR)/$(TARGET).bin 0x08000000"; \
		exit 2; \
	fi

reset:
	@cmd="$(EMBEDDED_AGENT_RESET_CMD)"; \
	if [ -n "$$cmd" ]; then \
		eval "$$cmd"; \
	elif command -v openocd >/dev/null 2>&1 && [ -n "$(EMBEDDED_AGENT_OPENOCD_TARGET)" ]; then \
		openocd -f "$(EMBEDDED_AGENT_OPENOCD_INTERFACE)" -f "$(EMBEDDED_AGENT_OPENOCD_TARGET)" -c "init; reset run; shutdown"; \
	else \
		echo "未找到可用复位命令。请安装 openocd，或在 embedded_agent.local.mk 配置 EMBEDDED_AGENT_RESET_CMD。"; \
		exit 2; \
	fi

monitor serial:
	@cmd="$(EMBEDDED_AGENT_MONITOR_CMD)"; \
	if [ -n "$$cmd" ]; then \
		eval "$$cmd"; \
	else \
		port="$(EMBEDDED_AGENT_SERIAL_PORT)"; \
		if [ "$$port" = "auto" ]; then \
			for candidate in /dev/serial/by-id/* /dev/ttyACM* /dev/ttyUSB* /dev/cu.usb* /dev/tty.usb*; do \
				if [ -e "$$candidate" ]; then port="$$candidate"; break; fi; \
			done; \
		fi; \
		if [ -z "$$port" ] || [ "$$port" = "auto" ]; then \
			echo "未检测到串口。请在 embedded_agent.local.mk 配置 EMBEDDED_AGENT_SERIAL_PORT。"; \
			exit 2; \
		elif python3 -c "import serial" >/dev/null 2>&1; then \
			python3 -m serial.tools.miniterm "$$port" "$(EMBEDDED_AGENT_SERIAL_BAUD)"; \
		elif command -v picocom >/dev/null 2>&1; then \
			picocom -b "$(EMBEDDED_AGENT_SERIAL_BAUD)" "$$port"; \
		elif command -v screen >/dev/null 2>&1; then \
			screen "$$port" "$(EMBEDDED_AGENT_SERIAL_BAUD)"; \
		else \
			echo "找到串口 $$port，但缺少 pyserial/picocom/screen。"; \
			echo "建议安装项目依赖或配置 EMBEDDED_AGENT_MONITOR_CMD。"; \
			exit 2; \
		fi; \
	fi

verify:
	@cmd="$(EMBEDDED_AGENT_VERIFY_CMD)"; \
	if [ -n "$$cmd" ]; then \
		eval "$$cmd"; \
	else \
		echo "未配置 EMBEDDED_AGENT_VERIFY_CMD，无法执行板上验证。"; \
		echo "可以先运行 make all，再按实际烧录器执行 make flash。"; \
		exit 2; \
	fi

doctor:
	@echo "工具检查："
	@command -v $(CC) >/dev/null 2>&1 && echo "  编译器: $(CC) 可用" || echo "  编译器: $(CC) 未找到"
	@command -v openocd >/dev/null 2>&1 && echo "  OpenOCD: 可用" || echo "  OpenOCD: 未找到"
	@command -v st-flash >/dev/null 2>&1 && echo "  st-flash: 可用" || echo "  st-flash: 未找到"
	@command -v pyocd >/dev/null 2>&1 && echo "  pyOCD: 可用" || echo "  pyOCD: 未找到"
# embedded-agent managed commands end
