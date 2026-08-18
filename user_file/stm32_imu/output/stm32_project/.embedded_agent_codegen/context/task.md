# embedded-agent 代码智能体上下文入口

你当前位于 `output/stm32_project`，这是可以编辑和验证的 STM32 工程目录。
项目需求、硬件解析和 CubeMX 基座摘要不在此目录原生生成，而是由 embedded-agent 同步到固定上下文包。

读取顺序：
1. 先读 `.embedded_agent_codegen/context/manifest.json`，确认哪些上下文文件可用。
2. 再读 `.embedded_agent_codegen/context/requirements.md`，这是已确认需求、文件树和验收标准的主入口。
3. 需要硬件事实时按需读 `pin_map.json`、`hardware_knowledge.md`、`board_profile.json`、`cubemx_ioc_summary.json`。
4. 需要手册和协议资料时优先调用 `embedded_manual_search`，不要凭经验补协议字段。

注意：工程根目录下的 `requirements.md` 只是兼容同步副本，缺失或被保留时不要把它当作唯一来源。
生成代码时只修改 STM32 工程文件、overlay/BSP/模块文件和必要 USER CODE 区，不修改 `.embedded_agent_codegen/`。
