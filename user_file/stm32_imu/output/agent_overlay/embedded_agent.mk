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
# embedded-agent overlay end
