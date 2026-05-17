# Embedded STM32 Minimal Validation

Use this command to validate the embedded-agent-on-OpenCode workflow.

Steps:

1. Read `requirements.md`, `output/analysis/pin_map.json`, and `output/analysis/hardware_knowledge.md` if they exist.
2. Use `embedded_manual_search` before implementing protocol details, AT commands, peripheral behavior, or module-specific rules.
3. Edit only project-owned firmware files such as `Inc/`, `Src/`, `Makefile`, and project docs. Do not edit `ThirdParty/STM32Cube`.
4. After source changes, run `embedded_build_project`.
5. If board behavior matters, run `embedded_serial_capture` with the correct baud rate and optional reset command.
6. Summarize changed files, build result, serial result, and unresolved hardware checks.

This command is a minimal validation path. It should prove OpenCode can directly use embedded-agent tools without embedded-agent wrapping OpenCode execution.
