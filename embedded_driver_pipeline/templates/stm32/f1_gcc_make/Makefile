PROJECT      = {{PROJECT_NAME}}
BUILD_DIR    = build
SDK_BASE     = ThirdParty/STM32Cube
DEVICE_DEFINE = {{DEVICE_DEFINE}}
LD_SCRIPT    = {{LD_SCRIPT}}
STARTUP_SRC  = {{STARTUP_SOURCE}}
FLASH_COMMAND ?= {{FLASH_COMMAND}}
RESET_COMMAND ?= {{RESET_COMMAND}}
VERIFY_COMMAND ?= {{VERIFY_COMMAND}}

CROSS_COMPILE ?= arm-none-eabi-
CC      = $(CROSS_COMPILE)gcc
OBJCOPY = $(CROSS_COMPILE)objcopy
SIZE    = $(CROSS_COMPILE)size

CPU_FLAGS = -mcpu=cortex-m3 -mthumb
DEFINES   = -DUSE_HAL_DRIVER -D$(DEVICE_DEFINE)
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
    Src/driver_api.c \
    Src/syscalls.c \
    $(wildcard Src/modules/*.c)

HAL_SRC = \
    $(SDK_BASE)/Drivers/{{HAL_DRIVER_DIR}}/Src/stm32f1xx_hal.c \
    $(SDK_BASE)/Drivers/{{HAL_DRIVER_DIR}}/Src/stm32f1xx_hal_adc.c \
    $(SDK_BASE)/Drivers/{{HAL_DRIVER_DIR}}/Src/stm32f1xx_hal_adc_ex.c \
    $(SDK_BASE)/Drivers/{{HAL_DRIVER_DIR}}/Src/stm32f1xx_hal_cortex.c \
    $(SDK_BASE)/Drivers/{{HAL_DRIVER_DIR}}/Src/stm32f1xx_hal_dma.c \
    $(SDK_BASE)/Drivers/{{HAL_DRIVER_DIR}}/Src/stm32f1xx_hal_flash.c \
    $(SDK_BASE)/Drivers/{{HAL_DRIVER_DIR}}/Src/stm32f1xx_hal_flash_ex.c \
    $(SDK_BASE)/Drivers/{{HAL_DRIVER_DIR}}/Src/stm32f1xx_hal_gpio.c \
    $(SDK_BASE)/Drivers/{{HAL_DRIVER_DIR}}/Src/stm32f1xx_hal_gpio_ex.c \
    $(SDK_BASE)/Drivers/{{HAL_DRIVER_DIR}}/Src/stm32f1xx_hal_i2c.c \
    $(SDK_BASE)/Drivers/{{HAL_DRIVER_DIR}}/Src/stm32f1xx_hal_pwr.c \
    $(SDK_BASE)/Drivers/{{HAL_DRIVER_DIR}}/Src/stm32f1xx_hal_rcc.c \
    $(SDK_BASE)/Drivers/{{HAL_DRIVER_DIR}}/Src/stm32f1xx_hal_rcc_ex.c \
    $(SDK_BASE)/Drivers/{{HAL_DRIVER_DIR}}/Src/stm32f1xx_hal_spi.c \
    $(SDK_BASE)/Drivers/{{HAL_DRIVER_DIR}}/Src/stm32f1xx_hal_tim.c \
    $(SDK_BASE)/Drivers/{{HAL_DRIVER_DIR}}/Src/stm32f1xx_hal_tim_ex.c \
    $(SDK_BASE)/Drivers/{{HAL_DRIVER_DIR}}/Src/stm32f1xx_hal_uart.c \
    $(SDK_BASE)/Drivers/{{HAL_DRIVER_DIR}}/Src/stm32f1xx_hal_usart.c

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
	@echo "目标: build clean flash reset verify size"
	@echo "芯片: {{TARGET_CHIP}} / $(DEVICE_DEFINE)"
	@echo "模板: {{TEMPLATE_NAME}}"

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
