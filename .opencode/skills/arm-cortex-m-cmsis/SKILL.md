---
name: arm-cortex-m-cmsis
description: Generate ARM Cortex-M firmware using CMSIS-compatible startup, interrupt, NVIC, SysTick, and register practices.
---

# ARM Cortex-M / CMSIS Rules

Use this skill for Cortex-M firmware and STM32 projects.

- Use device headers, CMSIS names, IRQn definitions, and CMSIS intrinsics. Do not guess exception numbers, SCB addresses, or NVIC bit positions.
- Startup file, vector table, linker script, target macro, and `target_chip` must describe the same MCU.
- Keep interrupt handlers short. Do not put `printf`, `HAL_Delay`, long loops, complex protocol parsing, or blocking I/O in ISR context.
- IRQ handlers should clear/dispatch hardware events and defer state machines to main loop or scheduled tasks.
- Set interrupt priorities intentionally when SysTick, UART, DMA, timers, or protocol timeouts interact.
- Use data/instruction barriers where required by CMSIS or the device reference manual after changing core control, NVIC, memory mapping, or low-power state.
- Preserve useful HardFault/assert observability through a minimal log, LED pattern, or debugger-friendly trap.

Primary reference: Arm CMSIS-Core official documentation.
