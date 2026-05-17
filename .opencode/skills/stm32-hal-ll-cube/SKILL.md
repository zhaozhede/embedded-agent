---
name: stm32-hal-ll-cube
description: Generate STM32 HAL/LL/Cube firmware while keeping Cube vendor code read-only and project code maintainable.
---

# STM32 HAL/LL/Cube Rules

Use this skill for STM32 projects.

- Do not modify `ThirdParty/STM32Cube`. Read it only when confirming HAL/CMSIS interfaces, macros, or example usage.
- `stm32xxxx_hal_conf.h`, Makefile sources, include paths, and actual used HAL modules must agree.
- Keep initialization order explicit: `HAL_Init`, system clock, GPIO, DMA, peripherals, then application modules.
- Keep `Src/main.c` short: HAL init, clock init, `Driver_Init`, main loop calling driver tick/process functions, and error trap.
- Put business modules in project-owned files, normally `Inc/modules/<module>.h` and `Src/modules/<module>.c`.
- Global HAL handles, DMA handles, ring buffers, and callback-shared state must have one owning source file.
- IRQ handlers should call matching `HAL_xxx_IRQHandler` or explicitly use LL flag handling. HAL callbacks stay short.
- Use `HAL_GetTick` based non-blocking timeouts for protocol state machines. Avoid long `HAL_Delay` in main loop paths.
- Debug UART and business UART must not corrupt each other. If shared, the requirement must explicitly say so.
- Always run the build after changing STM32 source or Makefile files.

Primary references: ST STM32Cube MCU packages and STM32Cube HAL/LL driver documentation.
