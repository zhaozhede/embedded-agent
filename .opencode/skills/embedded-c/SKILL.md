---
name: embedded-c
description: Generate MCU firmware in conservative embedded C, with bounded memory, explicit error paths, and no placeholder implementation.
---

# Embedded C Safety Rules

Use this skill whenever editing MCU C firmware.

- Treat `requirements.md` as the business source of truth. This skill constrains implementation quality only.
- Use fixed-width integer types from `stdint.h` for protocol fields, registers, counters with defined width, and persistent data.
- Avoid dynamic allocation, recursion, unbounded string functions, variable-length arrays, and long blocking loops unless the requirement explicitly demands them.
- Every public function must have defined input range, return status, and failure path.
- Every buffer write must carry or prove capacity. Protocol parsers must handle short, long, malformed, timeout, and recovery cases.
- ISR-shared data must use `volatile` for visibility and a critical section or atomic protocol for multi-byte consistency.
- Do not leave TODO, stub, placeholder, empty functions, or fake success paths.
- Debug code must be controlled by a macro such as `DEBUG` or `APP_DEBUG`, and disabling logs must not change firmware behavior.

Primary references: ISO C, MISRA C guidance, SEI CERT C Coding Standard.
