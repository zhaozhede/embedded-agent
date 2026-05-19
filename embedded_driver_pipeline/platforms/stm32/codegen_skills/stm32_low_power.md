---
name: stm32-low-power-safety
description: STM32 低功耗工程代码生成规则，适用于 Sleep/Stop/Standby/Shutdown 等低功耗目标的工程。
---

# STM32 低功耗工程规则

本层只在 `power_profile.power_goal` 为 `low_power` 或 `ultra_low_power` 时形成硬约束。没有 `power_profile` 或目标为 `normal` 时，不得声称工程满足低功耗目标。

## 必须先读取

- `requirements.md`
- `board_profile.json`
- `pin_map.json`
- `hardware_knowledge.md`
- `power_profile.json`
- `contracts/power_contract.json`

## 生成规则

- 不在主循环、任务循环、协议解析、callback、ISR 中使用忙等或阻塞延时。
- 未使用 GPIO 的处理必须遵守 `unused_gpio_policy`；没有明确允许时保持板级默认，不能盲目改动会影响外设、电源或下载调试的引脚。
- 低功耗模式必须明确进入条件、唤醒源、唤醒后时钟恢复、外设恢复、状态保留策略和失败回退策略。
- Stop、Standby、Shutdown 不能混用。Stop 用于需要 SRAM/寄存器保留的场景；Standby/Shutdown 唤醒后应按复位路径处理。
- `DEBUG=0` 或 `POWER_MODE=LOW` 时禁止周期性串口状态日志、LED 高频闪烁和无意义轮询。
- 使用 Stop 类模式时，唤醒后必须恢复系统时钟，并恢复被低功耗影响的外设。
- 低功耗入口前必须确认所有 wake source 已配置；未确认唤醒源时禁止进入 Stop/Standby/Shutdown。
- README 必须包含功耗测量步骤、测量工具、测量点和当前状态。
- 未实测电流时，报告必须写“未实测”，禁止编造功耗数字。

## 审查清单

- 低功耗模式、唤醒源和状态保留策略是否来自 profile 或需求，而不是模型猜测。
- 调试日志是否能通过 `DEBUG=0` 或 `POWER_MODE=LOW` 关闭。
- 唤醒后是否恢复时钟、GPIO/USART/I2C/SPI/TIM 等必要外设。
- README 是否说明无法启用某个低功耗策略的原因。
