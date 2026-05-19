---
name: stm32-resource-budget-safety
description: STM32 Flash/RAM/堆栈资源预算规则，约束低占用固件生成。
---

# STM32 资源占用规则

本层只约束资源和危险用法，不决定业务功能。没有 `resource_budget` 时，不得声称工程满足低 Flash/RAM 占用目标。

## 必须先读取

- `requirements.md`
- `resource_budget.json`
- `contracts/resource_contract.json`
- `Makefile`

## 生成规则

- 默认禁止 `malloc/free/realloc/new/delete`，除非 `resource_budget.malloc_allowed=true`。
- 默认禁止递归和 VLA，除非对应 profile 明确允许。
- 默认禁止 printf float 和 scanf；需要浮点输出时必须由需求和预算明确允许。
- 大数组必须为静态或全局对象，并在中文注释中说明大小、生命周期和最坏情况用途。
- 所有 buffer API 必须带容量参数；所有字符串处理必须有边界。
- 日志字符串必须受调试宏控制，`DEBUG=0` 时应尽量不进入最终镜像。
- Makefile 应支持 `size` 或等价目标，生成 map 文件，并启用 `-ffunction-sections`、`-fdata-sections`、`-Wl,--gc-sections`。
- 超出 `flash_max_bytes` 或 `ram_max_bytes` 时必须报告失败并优化，不得伪装成功。

## 审查清单

- 是否存在动态内存、递归、VLA、无界字符串函数。
- 新增模块是否引入过大的全局缓冲区。
- `DEBUG=0` 后日志是否关闭，业务状态机是否仍然工作。
- 构建产物是否能通过 size/map 检查。
