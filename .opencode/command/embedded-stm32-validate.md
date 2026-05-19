# 嵌入式 STM32 最小验证

使用这个命令验证代码智能体是否能直接调用 embedded-agent 的嵌入式工具。

步骤：

1. 先调用 `embedded_project_context`，确认 `requirements.md`、`output/analysis/board_profile.json`、`output/analysis/pin_map.json`、`output/analysis/hardware_knowledge.md`、MCU 系列能力和模板状态。
   - 如果上下文中 `project_base.type=cubemx_project`，当前工程来自用户上传的 CubeMX Makefile/CMake 工程，只做增量开发，不要重写 CubeMX 初始化代码。
2. 实现协议细节、AT 指令、外设行为或模块规则前，先使用 `embedded_manual_search` 检索手册。
3. 只修改项目自己的固件文件，例如 `Inc/`、`Src/`、`Makefile` 和项目文档。不要修改 `ThirdParty/STM32Cube`。
4. 新增和修改的源码注释使用中文；延时、超时和周期任务使用定时器 tick 或 TIM 状态机，不新增主循环阻塞式 `HAL_Delay`。
5. 修改源码后，运行 `embedded_build_project`；CubeMX Makefile 默认使用 `make all`。
6. 构建通过后运行 `embedded_quality_gates`，检查危险 C 用法、Makefile 源文件覆盖、资源预算、低功耗和 RTOS 基础规则。
7. 如果需要验证板上行为，使用正确波特率和可选复位命令运行 `embedded_serial_capture`。
8. 总结修改文件、构建结果、质量检查结果、串口结果和仍需人工核查的硬件项。

这是最小验证路径，用于确认代码智能体可以直接使用 embedded-agent 工具，而不是由 embedded-agent 再包一层生成流程。
