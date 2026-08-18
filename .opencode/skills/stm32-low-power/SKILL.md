---
name: stm32-low-power
description: 生成或修复 STM32 低功耗工程时使用，约束 Sleep/Stop/Standby/Shutdown、唤醒源、日志和功耗测量。
---

# STM32 低功耗工程规则

仅当 `power_profile.power_goal` 为 `low_power` 或 `ultra_low_power` 时，把本技能作为硬约束。没有 `power_profile` 时，不要声称工程满足低功耗目标。

- 先读取 `.embedded_agent_codegen/context/manifest.json`，再按需读取同一目录下的 `power_profile.json`、`requirements.md`、`board_profile.json`、`pin_map.json` 和 `hardware_knowledge.md`。
- 不要在主循环、任务循环、协议解析、callback、ISR 中使用忙等或阻塞延时。
- 低功耗模式必须说明进入条件、唤醒源、唤醒后时钟恢复、外设恢复、状态保留策略和失败回退策略。
- 未确认唤醒源时禁止进入 Stop/Standby/Shutdown。
- `DEBUG=0` 或 `POWER_MODE=LOW` 时禁止周期性串口状态日志、LED 高频闪烁和无意义轮询。
- 未使用 GPIO 的处理必须遵守 `unused_gpio_policy`，不要盲目改动下载、调试、电源和外设相关引脚。
- 使用 Stop 类模式时，唤醒后必须恢复系统时钟和被影响的外设。
- README 必须包含功耗测量步骤；未实测电流时必须写“未实测”，禁止编造功耗数字。
