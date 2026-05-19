PROJECT      = {{PROJECT_NAME}}
BUILD_DIR    = build
SDK_BASE     = ThirdParty/STM32Cube
DEVICE_DEFINE = {{DEVICE_DEFINE}}
LD_SCRIPT    = {{LD_SCRIPT}}
STARTUP_SRC  = {{STARTUP_SOURCE}}
FLASH_COMMAND ?= {{FLASH_COMMAND}}
RESET_COMMAND ?= {{RESET_COMMAND}}
VERIFY_COMMAND ?= {{VERIFY_COMMAND}}

# 调试期开启日志；发布或容量敏感构建可执行 make clean build DEBUG=0。
DEBUG ?= 1
STATE_LOG ?= $(DEBUG)

CROSS_COMPILE ?= arm-none-eabi-
CC      = $(CROSS_COMPILE)gcc
OBJCOPY = $(CROSS_COMPILE)objcopy
SIZE    = $(CROSS_COMPILE)size

CPU_FLAGS = {{CPU_FLAGS}}
DEFINES   = -DUSE_HAL_DRIVER -D$(DEVICE_DEFINE) -DDEBUG=$(DEBUG) -DBOARD_ENABLE_DEBUG_LOG=$(DEBUG) -DBOARD_ENABLE_STATE_LOG=$(STATE_LOG)
INCLUDES  = \
    -IInc \
    -IInc/modules \
    -I$(SDK_BASE)/Drivers/CMSIS/Include \
    -I$(SDK_BASE)/Drivers/CMSIS/Device/ST/{{CMSIS_DEVICE_DIR}}/Include \
    -I$(SDK_BASE)/Drivers/{{HAL_DRIVER_DIR}}/Inc

WARNINGS = -Wall -Wextra -Wno-undef -Wno-unused-parameter -Wno-missing-field-initializers -Wno-discarded-qualifiers
CFLAGS   = $(CPU_FLAGS) $(DEFINES) $(INCLUDES) $(WARNINGS) -std=c11 -Og -g3 -ffunction-sections -fdata-sections -MMD -MP
ASFLAGS  = $(CPU_FLAGS) -x assembler-with-cpp -MMD -MP
LDFLAGS  = $(CPU_FLAGS) -T$(LD_SCRIPT) -Wl,-Map=$(BUILD_DIR)/$(PROJECT).map -Wl,--gc-sections --specs=nano.specs --specs=nosys.specs
LDLIBS   = -Wl,--start-group -lc -lm -lnosys -Wl,--end-group

PROJECT_SRC = \
    Src/main.c \
    Src/debug_log.c \
    Src/driver_api.c \
    Src/syscalls.c \
    $(wildcard Src/modules/*.c)

# HAL_SRC 只编译本地复制的 STM32Cube HAL 文件，不修改厂商 SDK 源码。
HAL_SRC = $(wildcard $(SDK_BASE)/Drivers/{{HAL_DRIVER_DIR}}/Src/{{FAMILY_TOKEN_LOWER}}_hal*.c)

SYSTEM_SRC = {{SYSTEM_SOURCE}}
C_SOURCES  = $(PROJECT_SRC) $(SYSTEM_SRC) $(HAL_SRC)
S_SOURCES  = $(STARTUP_SRC)
C_OBJS     = $(addprefix $(BUILD_DIR)/,$(C_SOURCES:.c=.o))
S_OBJS     = $(addprefix $(BUILD_DIR)/,$(S_SOURCES:.s=.o))
OBJS       = $(C_OBJS) $(S_OBJS)
DEPS       = $(OBJS:.o=.d)

.PHONY: all help build clean flash reset verify size

all: build

help:
	@echo "嵌入式驱动工程 Makefile"
	@echo "芯片: {{TARGET_CHIP}} / $(DEVICE_DEFINE)"
	@echo "模板: {{TEMPLATE_NAME}}"
	@echo ""
	@echo "常用命令:"
	@echo "  make build   编译工程，生成 build/firmware.elf 和 build/firmware.bin，并显示固件大小。"
	@echo "  make flash   先确保固件已编译，再执行 FLASH_COMMAND，把固件烧录到开发板。"
	@echo "  make reset   执行 RESET_COMMAND，复位开发板并开始运行当前固件。"
	@echo "  make verify  执行 VERIFY_COMMAND，通常用于检查串口、运行日志或板上基础验证。"
	@echo "  make size    统计 firmware.elf 的 Flash/RAM 占用。"
	@echo "  make clean   删除 build/，清理编译产物。"
	@echo ""
	@echo "可覆盖变量: CROSS_COMPILE FLASH_COMMAND RESET_COMMAND VERIFY_COMMAND"
	@echo "调试开关: make clean build DEBUG=0 可关闭 debug_log 和状态日志"

build: $(BUILD_DIR)/firmware.elf $(BUILD_DIR)/firmware.bin size

$(BUILD_DIR)/firmware.elf: $(OBJS) | $(BUILD_DIR)/.dir
	$(CC) $(LDFLAGS) -o $@ $(OBJS) $(LDLIBS)

$(BUILD_DIR)/firmware.bin: $(BUILD_DIR)/firmware.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD_DIR)/%.o: %.c | $(BUILD_DIR)/.dir
	@mkdir -p $(dir $@)
	$(CC) $(CFLAGS) -c $< -o $@

$(BUILD_DIR)/%.o: %.s | $(BUILD_DIR)/.dir
	@mkdir -p $(dir $@)
	$(CC) $(ASFLAGS) -c $< -o $@

$(BUILD_DIR)/.dir:
	@mkdir -p $(BUILD_DIR)
	@touch $@

size: $(BUILD_DIR)/firmware.elf
	$(SIZE) $<

flash: $(BUILD_DIR)/firmware.elf
	$(FLASH_COMMAND)

reset:
	$(RESET_COMMAND)

verify:
	$(VERIFY_COMMAND)

clean:
	rm -rf $(BUILD_DIR)

-include $(DEPS)
