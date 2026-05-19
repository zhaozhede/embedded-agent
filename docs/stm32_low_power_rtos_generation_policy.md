# STM32 低功耗、资源预算、RTOS 生成策略

本策略用于约束 embedded-agent 提供给代码智能体的上下文。它不替代具体需求，也不替代真实硬件验证。

## 分层原则

- 业务功能来自 `requirements.md`。
- 硬件事实来自 `board_profile.json`、`pin_map.json`、`hardware_knowledge.md` 和手册检索结果。
- 低功耗目标来自 `power_profile.json`。
- Flash/RAM/堆栈预算来自 `resource_budget.json`。
- RTOS 选择和任务约束来自 `rtos_profile.json`。
- 平台规则来自 `codegen_skills/` 和 `.opencode/skills/`。

没有 profile 时，代码智能体不得自行声明“低功耗达标”“低占用达标”或“已适配 RTOS”。

## 低功耗

当 `power_profile.power_goal` 为 `low_power` 或 `ultra_low_power` 时，工程必须明确：

- 低功耗模式。
- 进入条件。
- 唤醒源。
- 唤醒后时钟恢复。
- 外设恢复。
- 状态保留策略。
- 未使用 GPIO 策略。
- 调试日志策略。
- 功耗测量方法。

未实测电流时，README 和报告必须写“未实测”，禁止编造电流数值。

## 资源预算

`resource_budget.json` 用于限制 Flash、RAM、堆栈和危险 C 用法。默认规则：

- 禁止动态内存。
- 禁止递归。
- 禁止 VLA。
- 禁止 printf float。
- 禁止 scanf。
- 日志必须可通过 `DEBUG=0` 关闭。
- Makefile 应输出 map 文件并支持 size 检查。

如果设置了 `flash_max_bytes` 或 `ram_max_bytes`，构建后必须检查 ELF size。超过预算时视为 gate 失败。

## RTOS

只有 `rtos_profile.enabled=true` 时才生成 RTOS 工程。没有 RTOS profile 时，默认保持裸机/HAL 工程。

RTOS 工程必须满足：

- driver 层不依赖 RTOS。
- app 层管理 task、queue、timer、event、mutex。
- ISR/callback 只投递事件，不做复杂逻辑。
- ISR 中使用 `FromISR` 版本 API。
- scheduler 启动后不使用 `HAL_Delay`。
- 低功耗 RTOS 项目启用 tickless idle，或解释不能启用的原因。
- 提供 `configASSERT`、stack overflow hook、malloc failed hook 和 stack high water mark 检查方法。

## Gate 脚本

第一阶段提供以下基础检查脚本：

- `scripts/check_forbidden_patterns.py`
- `scripts/check_resource_budget.py`
- `scripts/check_low_power_rules.py`
- `scripts/check_rtos_rules.py`
- `scripts/check_makefile_sources.py`
- `scripts/check_cubemx_project.py`

这些脚本用于早期拦截明显问题，不代表完整形式化验证。真实项目仍需要构建、烧录、串口日志和必要的人工核查。
