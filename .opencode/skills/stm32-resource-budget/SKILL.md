---
name: stm32-resource-budget
description: 生成或修复 STM32 低占用固件时使用，约束 Flash、RAM、堆栈、动态内存、日志字符串和 size/map 检查。
---

# STM32 资源占用规则

没有 `resource_budget.json` 时，不要声称工程满足低占用目标。

- 先读取 `.embedded_agent_codegen/context/manifest.json`，再按需读取同一目录下的 `resource_budget.json`、`requirements.md`，以及工程根目录的 `Makefile`。
- 默认禁止 `malloc/free/realloc/new/delete`、递归、VLA、printf float 和 scanf；只有 profile 明确允许时才例外。
- 大数组必须静态化或全局化，并用中文注释说明大小、生命周期和用途。
- 所有 buffer API 必须带容量参数，所有字符串处理必须有边界。
- 日志字符串必须受调试宏控制，`DEBUG=0` 时应尽量不进入最终镜像。
- Makefile 应支持 `size` 或等价目标，输出 map 文件，并启用 `-ffunction-sections`、`-fdata-sections`、`-Wl,--gc-sections`。
- 超出 Flash/RAM 预算时必须报告失败并优化，不能伪装成功。
