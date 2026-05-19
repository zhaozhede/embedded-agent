# embedded-agent STM32 低功耗、低占用、RTOS 适配改造建议书

生成日期：2026-05-17  
适用对象：`embedded-agent` 项目能力文档、contracts、skills、OpenCode 插件、STM32 工程模板、构建验证流水线  
目标：让 embedded-agent 更稳定地生成 STM32 工程，并尽量做到低功耗、低 Flash/RAM 占用、可适配 RTOS。

---

## 0. 一句话结论

当前 `embedded-agent` 的方向是对的：它把原理图、手册、SDK、芯片目录、需求文档、模板工程、构建和串口验证组织成代码智能体可以读取的上下文。

但它现在更像一个“STM32 裸机/HAL 工程上下文工作台”，还不是一个被低功耗、低资源占用和 RTOS 规则完全约束的固件生成系统。

要达到“非常稳定、低功耗、占用低、能适配 RTOS”，建议不要只追加提示词，而是同时补齐：

```text
1. contracts：把低功耗、资源预算、RTOS 配置变成结构化约束
2. skills：把 STM32 低功耗、RTOS、资源占用规则写成可复用开发规范
3. templates：增加 baremetal、lowpower、freertos/cmsis_os2 三类模板
4. gates：构建、静态检查、资源预算、低功耗、RTOS 规则全部自动检查
5. prompts：让 OpenCode 和 embedded-agent 每次生成前先读上下文，不准猜硬件事实
6. permissions：限制 OpenCode bash 和文件修改范围，避免代码 agent 把项目刨成“电子土豆田”
```

---

## 1. 当前文档的判断

### 1.1 做得好的地方

当前文档已经具备这些优点：

```text
embedded-agent 负责项目上下文和嵌入式工具
OpenCode 负责真正读代码、改代码、构建和修复
```

这个分工很合理，因为嵌入式项目里最危险的不是“代码不会写”，而是“硬件事实被猜错”。让 embedded-agent 负责硬件资料、手册、需求、模板和工具，让 OpenCode 在真实工程里修改代码，整体方向是稳的。

当前文档还强调了这些关键点：

- 业务功能来自 `requirements.md`
- 硬件事实来自 `pin_map.json`、`hardware_knowledge.md`、`board_profile.json`
- 涉及手册细节时通过 `embedded_manual_search` 检索
- 第三方 SDK 只读不改
- 项目代码只改 `Inc/`、`Src/`、`Makefile`、`README.md` 等自有文件
- `main.c` 保持短小
- 主循环不规划阻塞式 `HAL_Delay`
- 已有构建、烧录、串口、静态质量检查和修复闭环

这些都是正确的地基。

### 1.2 最大缺口

现在最明显的缺口是：

```text
低功耗目标还没有变成硬约束
低资源占用还没有变成硬预算
RTOS 适配还没有形成模板、规则和检查
OpenCode bash 权限还偏宽
串口周期性日志与低功耗目标存在冲突
```

文档里写了“RTOS 工程模板、CubeMX .ioc 协同、更稳定真实烧录/串口自动修复闭环”等能力仍在增强中，因此建议继续诚实标注边界，不要把项目描述成已经完整支持低功耗 RTOS 工程。

---

## 2. 官方依据整理

下面这些建议来自 ST、FreeRTOS、Arm 官方资料的工程化提炼。

### 2.1 ST 官方低功耗依据

ST 的低功耗资料说明，STM32 根据系列不同支持 Sleep、Low-power Run、Low-power Sleep、Stop、Standby、Shutdown 等模式。选择模式时需要在功耗、启动时间、可用外设和唤醒源之间折中。  
官方链接：  
https://wiki.st.com/stm32mcu/wiki/Introduction_to_Low_power_with_STM32

ST 的 PWR 入门资料还说明：

- 进入部分低功耗模式前需要处理 SysTick
- 未使用 GPIO 配置为 analog state 可降低功耗
- Stop 模式可以保留 SRAM 和寄存器内容，但时钟域停止，唤醒后需要恢复相关时钟和外设
- Standby、Shutdown 更接近“深睡”，唤醒路径和状态保留策略必须单独处理
- 功耗需要通过电流表、X-NUCLEO-LPM01A 或 STM32CubeMonPwr 这类工具测量，不应编造数值

官方链接：  
https://wiki.st.com/stm32mcu/wiki/Getting_started_with_PWR

### 2.2 ST 官方 CubeMX 依据

ST 官方介绍里，STM32CubeMX 是图形化配置工具，可生成初始化 C 代码，并提供：

- MCU 选择
- pinout 冲突解决
- clock tree 配置和动态校验
- GPIO、USART 等外设配置
- middleware 配置
- 功耗估算
- GCC/IAR/Keil 等工程生成

这意味着 embedded-agent 最好不要完全手写所有初始化。更稳的方式是与 `.ioc` 协同，让 CubeMX 帮忙校验引脚、时钟树和外设参数，agent 负责业务代码、contracts、skills 和验证 gate。

官方链接：  
https://www.st.com/en/development-tools/stsw-stm32095.html

### 2.3 ST 官方 FreeRTOS 依据

ST 的 FreeRTOS FAQ 和最佳实践强调：

- STM32 HAL 默认使用 SysTick 作为 `HAL_Delay()` 和内部 timeout 的时间基准
- FreeRTOS 也使用 SysTick 作为 kernel tick，因此 scheduler 启动后继续乱用 `HAL_Delay()` 容易导致延时不准或系统阻塞
- ISR 中需要使用 `FromISR` 类 API，比如 `xQueueSendFromISR`、`xSemaphoreGiveFromISR`、`vTaskNotifyGiveFromISR`
- 调用 FreeRTOS API 的中断优先级要符合 `configLIBRARY_MAX_SYSCALL_INTERRUPT_PRIORITY` 规则
- 建议一个外设一个 owner task
- ISR 和 callback 应保持短小，把重活交给 task
- 低功耗 RTOS 项目应启用 tickless idle，避免 busy task 阻止 idle
- 应开启 `configASSERT`、stack overflow hook、malloc failed hook
- 应检查 task stack high water mark

官方链接：  
https://dev.st.com/stm32cube-docs/mw-freertos/2.0.0/en/docs/markup/freertos_faq.html  
https://dev.st.com/stm32cube-docs/mw-freertos/2.0.0/en/docs/markup/freertos_best_practices.html

### 2.4 FreeRTOS 官方低功耗依据

FreeRTOS 官方说明，tickless idle 会在没有 task 可运行的 idle 期间停止周期性 tick interrupt，并在恢复后修正 tick count。这个机制适合低功耗 RTOS 应用。

官方链接：  
https://freertos.org/Documentation/02-Kernel/02-Kernel-features/07-Lower-power-support

### 2.5 Arm CMSIS 官方依据

Arm 官方说明 CMSIS 提供统一的软件接口，帮助复用软件、降低迁移成本。CMSIS-RTOS2 可以作为 RTOS 抽象层，便于未来从 FreeRTOS 迁移或兼容不同 RTOS。

官方链接：  
https://www.arm.com/technologies/cmsis  
https://arm-software.github.io/CMSIS_6/

### 2.6 ST HAL/LL 官方依据

ST 的 STM32CubeF1 页面说明，HAL 强调跨 STM32 系列的可移植性；LL 更贴近硬件，是更快、更轻量、更专家向的底层 API。低功耗、低资源项目可以用 HAL 做初始化，用 LL 做关键路径优化，但需要显式说明原因和限制。

官方链接：  
https://www.st.com/en/embedded-software/stm32cubef1.html  
https://www.st.com/resource/en/user_manual/um1850-description-of-stm32f1-hal-and-lowlayer-drivers-stmicroelectronics.pdf

---

## 3. 建议修改项目能力说明

建议把当前能力说明中的“支持范围”部分改成更准确的表述：

```markdown
## 当前支持范围

当前已较完整支持：

- STM32 GCC Makefile 裸机/HAL 工程。
- STM32 F1/F4/G0/H7/L4 族模板。
- 本地 STM32Cube SDK 索引。
- 原理图、手册、需求、代码生成上下文串联。
- OpenCode 工具适配。
- 构建、串口、修复闭环。

当前属于增强中或需要更多真实项目验证：

- RTOS 工程模板。
- 低功耗工程模板。
- CubeMX `.ioc` 生成、导入和协同。
- 资源预算 gate。
- 低功耗 gate。
- RTOS 正确性 gate。
- 更多 STM32 系列模板。
- 非 STM32 MCU。
- 更稳定的真实烧录、串口自动修复闭环。

重要边界：

- 没有 `power_profile` 时，不得声明工程满足低功耗目标。
- 没有 `resource_budget` 时，不得声明工程满足低占用目标。
- 没有 `rtos_profile` 和 RTOS 模板时，不得声明工程已完整适配 RTOS。
- 没有实测电流时，报告必须写“未实测”，禁止编造功耗数值。
```

---

## 4. 需要新增的 contracts

建议新增下面 4 个 contract 文件：

```text
embedded_driver_pipeline/contracts/power_contract.json
embedded_driver_pipeline/contracts/resource_contract.json
embedded_driver_pipeline/contracts/rtos_contract.json
embedded_driver_pipeline/contracts/validation_contract.json
```

### 4.1 power_contract.json

```json
{
  "schema_version": 1,
  "required_when": [
    "requirements.power_goal == low_power",
    "project_config.power_goal == low_power"
  ],
  "fields": {
    "power_goal": {
      "type": "string",
      "enum": ["normal", "low_power", "ultra_low_power"],
      "required": true
    },
    "supply": {
      "type": "string",
      "enum": ["usb", "battery", "external_regulator", "unknown"],
      "required": true
    },
    "target_current_run_ma": {
      "type": ["number", "null"],
      "required": false
    },
    "target_current_sleep_ua": {
      "type": ["number", "null"],
      "required": false
    },
    "default_run_clock_hz": {
      "type": ["integer", "null"],
      "required": false
    },
    "allowed_low_power_modes": {
      "type": "array",
      "items": {
        "enum": ["sleep", "low_power_run", "low_power_sleep", "stop0", "stop1", "stop2", "standby", "shutdown"]
      },
      "required": true
    },
    "forbidden_low_power_modes": {
      "type": "array",
      "items": {
        "enum": ["sleep", "low_power_run", "low_power_sleep", "stop0", "stop1", "stop2", "standby", "shutdown"]
      },
      "required": true
    },
    "wake_sources": {
      "type": "array",
      "items": {
        "type": "string"
      },
      "required": true
    },
    "wake_latency_ms_max": {
      "type": ["integer", "null"],
      "required": false
    },
    "state_retention_required": {
      "type": "boolean",
      "required": true
    },
    "unused_gpio_policy": {
      "type": "string",
      "enum": ["analog_no_pull", "keep_board_default", "explicit_per_pin"],
      "required": true
    },
    "debug_log_policy": {
      "type": "string",
      "enum": ["normal", "boot_only", "event_only", "disabled_in_release"],
      "required": true
    },
    "clock_restore_required_after_stop": {
      "type": "boolean",
      "required": true
    },
    "measurement_required": {
      "type": "boolean",
      "required": true
    },
    "measurement_tool": {
      "type": "string",
      "enum": ["ammeter", "x_nucleo_lpm01a", "stm32cubemonpwr", "unknown"],
      "required": false
    }
  }
}
```

### 4.2 resource_contract.json

```json
{
  "schema_version": 1,
  "fields": {
    "flash_max_bytes": {
      "type": ["integer", "null"],
      "required": false
    },
    "ram_max_bytes": {
      "type": ["integer", "null"],
      "required": false
    },
    "heap_max_bytes": {
      "type": "integer",
      "required": true,
      "default": 0
    },
    "main_stack_min_bytes": {
      "type": "integer",
      "required": true,
      "default": 1024
    },
    "rtos_task_count_max": {
      "type": ["integer", "null"],
      "required": false
    },
    "rtos_total_stack_max_bytes": {
      "type": ["integer", "null"],
      "required": false
    },
    "printf_float_allowed": {
      "type": "boolean",
      "required": true,
      "default": false
    },
    "scanf_allowed": {
      "type": "boolean",
      "required": true,
      "default": false
    },
    "malloc_allowed": {
      "type": "boolean",
      "required": true,
      "default": false
    },
    "recursion_allowed": {
      "type": "boolean",
      "required": true,
      "default": false
    },
    "vla_allowed": {
      "type": "boolean",
      "required": true,
      "default": false
    },
    "compiler_optimize": {
      "type": "string",
      "enum": ["-O0", "-Og", "-O1", "-O2", "-O3", "-Os", "-Oz"],
      "required": true,
      "default": "-Os"
    },
    "link_gc_sections_required": {
      "type": "boolean",
      "required": true,
      "default": true
    }
  }
}
```

### 4.3 rtos_contract.json

```json
{
  "schema_version": 1,
  "fields": {
    "enabled": {
      "type": "boolean",
      "required": true
    },
    "rtos": {
      "type": "string",
      "enum": ["none", "freertos", "cmsis_os2"],
      "required": true
    },
    "static_allocation_required": {
      "type": "boolean",
      "required": true,
      "default": true
    },
    "dynamic_allocation_allowed": {
      "type": "boolean",
      "required": true,
      "default": false
    },
    "tick_rate_hz_max": {
      "type": "integer",
      "required": true,
      "default": 1000
    },
    "tickless_idle_required_for_low_power": {
      "type": "boolean",
      "required": true,
      "default": true
    },
    "scheduler_owns_systick": {
      "type": "boolean",
      "required": true,
      "default": true
    },
    "hal_timebase": {
      "type": "string",
      "enum": ["systick", "tim6", "tim7", "custom"],
      "required": true,
      "default": "tim6"
    },
    "hal_delay_after_scheduler": {
      "type": "string",
      "enum": ["forbidden", "allowed_only_if_wrapped", "allowed"],
      "required": true,
      "default": "forbidden"
    },
    "isr_api_rule": {
      "type": "string",
      "enum": ["only_from_isr_variants"],
      "required": true
    },
    "peripheral_ownership": {
      "type": "string",
      "enum": ["single_owner_task", "mutex_allowed", "baremetal_only"],
      "required": true,
      "default": "single_owner_task"
    },
    "watchdog_supervisor_task": {
      "type": "boolean",
      "required": true,
      "default": true
    },
    "stack_high_watermark_report": {
      "type": "boolean",
      "required": true,
      "default": true
    },
    "config_assert_required": {
      "type": "boolean",
      "required": true,
      "default": true
    },
    "stack_overflow_hook_required": {
      "type": "boolean",
      "required": true,
      "default": true
    },
    "malloc_failed_hook_required": {
      "type": "boolean",
      "required": true,
      "default": true
    }
  }
}
```

### 4.4 validation_contract.json

```json
{
  "schema_version": 1,
  "gates": {
    "context_gate": true,
    "build_gate": true,
    "source_gate": true,
    "makefile_gate": true,
    "resource_gate": true,
    "low_power_gate": true,
    "rtos_gate": true,
    "runtime_gate": true
  },
  "required_reports": [
    "output/reports/build_report.json",
    "output/reports/static_quality_report.json",
    "output/reports/resource_budget_report.json"
  ],
  "required_for_low_power": [
    "output/reports/low_power_rule_report.json",
    "README.md low power measurement section"
  ],
  "required_for_rtos": [
    "output/reports/rtos_rule_report.json",
    "FreeRTOSConfig.h or CMSIS-RTOS2 config"
  ]
}
```

---

## 5. 需要新增的 skills

建议新增这些 skill 文件：

```text
embedded_driver_pipeline/codegen_skills/stm32_low_power/SKILL.md
embedded_driver_pipeline/codegen_skills/stm32_resource_budget/SKILL.md
embedded_driver_pipeline/codegen_skills/stm32_rtos/SKILL.md

.opencode/skills/stm32-low-power/SKILL.md
.opencode/skills/stm32-resource-budget/SKILL.md
.opencode/skills/stm32-rtos/SKILL.md
```

### 5.1 stm32-low-power/SKILL.md

```markdown
# STM32 低功耗工程规则

生成或修改 STM32 低功耗工程前，必须读取：

- requirements.md
- board_profile.json
- pin_map.json
- hardware_knowledge.md
- power_profile.json 或 project_config.json 中的 power_profile

如果没有 power_profile，不得声称工程满足低功耗目标，只能生成普通稳定工程。

## 必须遵守

1. 不在主循环、任务循环、协议解析、callback、ISR 中使用忙等或阻塞延时。
2. 未使用 GPIO 默认配置为 analog/no pull，除非 board_profile 明确禁止。
3. 低功耗模式必须明确：
   - 进入条件
   - 唤醒源
   - 唤醒后时钟恢复
   - 外设恢复
   - 状态保留策略
   - 失败回退策略
4. Stop/Standby/Shutdown 不能混用。
   - Stop 可用于保留 SRAM/寄存器的低功耗场景。
   - Standby/Shutdown 唤醒后应按复位路径处理，并保存必要状态。
5. DEBUG=0 或 POWER_MODE=LOW 时，禁止周期性串口状态日志。
6. 生成 README 时必须包含功耗测量步骤。
7. 未实测电流时，报告必须写“未实测”，禁止编造电流数值。
8. 使用 Stop 模式时，唤醒后必须恢复系统时钟和需要恢复的外设。
9. 低功耗入口前必须确认所有 wake source 已配置。
10. 低功耗 release 不允许为了调试保留高频打印、LED 快闪、忙轮询。
```

### 5.2 stm32-resource-budget/SKILL.md

```markdown
# STM32 资源占用规则

生成或修改 STM32 工程前，必须读取 resource_budget。

如果没有 resource_budget，不得声称工程满足低占用目标。

## 必须遵守

1. 默认禁止 malloc/free/realloc/new/delete。
2. 默认禁止递归和 VLA。
3. 默认禁止 printf float 和 scanf。
4. 大数组必须 static 或全局，并解释用途。
5. 所有 buffer 必须有长度参数。
6. 所有字符串处理必须有边界。
7. DEBUG=0 时应减少日志字符串常量进入最终镜像。
8. Makefile 必须支持：
   - make size
   - map 文件输出
   - -ffunction-sections
   - -fdata-sections
   - -Wl,--gc-sections
9. 构建后必须解析 size 和 map 文件。
10. 超出 flash_max_bytes 或 ram_max_bytes 时，必须失败，不得继续声称成功。
```

### 5.3 stm32-rtos/SKILL.md

```markdown
# STM32 RTOS 工程规则

当 rtos_profile.enabled=true 时，必须遵守本规则。

## 分层

- driver 层不得依赖具体 RTOS。
- app 层可以使用 CMSIS-RTOS2 或 FreeRTOS native API。
- RTOS 对象创建集中在 app_tasks.c 或 rtos_app.c。
- main.c 只负责 HAL_Init、SystemClock_Config、Board_Init、Driver_Init、App_Start/RTOS_Start。

## ISR 和 callback

- ISR 必须短小。
- ISR 中禁止 printf、HAL_Delay、阻塞 I/O、复杂解析。
- ISR 中只能使用 FromISR 版本 API。
- callback 中只允许清标志、搬运少量数据、通知 task。
- 需要任务切换时必须使用正确的 yield 机制。

## SysTick 和 HAL_Delay

- scheduler 启动后禁止应用层调用 HAL_Delay。
- FreeRTOS 使用 SysTick 时，HAL timebase 应改为 TIM6/TIM7 或自定义 timer。
- 周期任务必须使用 vTaskDelayUntil/osDelayUntil 或软件定时器。
- 低功耗 RTOS 项目应降低 tick 频率或启用 tickless idle。

## 外设归属

- 每个外设必须有 owner task 或明确的互斥策略。
- 禁止多个 task 直接同时操作同一 HAL handle。
- 非 owner task 通过 queue、stream buffer、message、notification 请求 I/O。

## 低功耗

- 低功耗 RTOS 工程必须启用 tickless idle，或在 README 中解释不能启用的原因。
- 不允许 busy task 阻止 idle。
- 空闲任务应能进入 sleep/stop 相关策略。
- 唤醒后必须恢复系统时钟和外设状态。

## 安全 hook

必须开启：

- configASSERT
- configCHECK_FOR_STACK_OVERFLOW
- configUSE_MALLOC_FAILED_HOOK
- stack high water mark 检查或报告方法
- watchdog supervisor task，除非 requirements 明确不需要 watchdog
```

---

## 6. 建议新增的提示词

### 6.1 embedded-agent 总提示词

```text
你是 embedded-agent 的 STM32 工程生成代理。你的目标优先级是：

1. 板上稳定运行
2. 硬件事实正确
3. 低功耗
4. 低 Flash/RAM 占用
5. 可维护
6. 功能完整

你必须先读取 embedded_project_context。
你只能使用 requirements.md、board_profile.json、pin_map.json、hardware_knowledge.md、已解析手册、STM32Cube SDK 和官方文档中确认的信息。
不得猜测 MCU 型号、封装、引脚、时钟源、外设实例、DMA 通道、中断号、串口用途、GPIO 极性。

你只能修改项目自有文件：

- Inc/**
- Src/**
- Makefile
- README.md
- Linker/**
- scripts/**

不得修改：

- ThirdParty/**
- sdks/**
- manual_library/**
- uploads/**
- 原始上传文件
- 手册解析缓存

生成 STM32 代码时必须遵守：

- main.c 保持短小，只负责初始化、调度入口、错误处理入口。
- 业务逻辑放入 Src/modules/ 和 Inc/modules/。
- 不使用 malloc/free/realloc/new/delete。
- 不使用递归、VLA、无界字符串函数。
- 不留下 TODO、空实现、假成功返回。
- 不在主循环、任务循环、协议解析、callback、ISR 中使用 HAL_Delay 或忙等。
- ISR 必须短小，不 printf，不阻塞 I/O，不做复杂解析。
- 所有新增源文件必须加入 Makefile。
- DEBUG=0 时必须关闭调试日志和周期状态日志。
- 生成后必须运行 embedded_build_project。
- 资源预算存在时，必须运行 size/map 检查，超过预算视为失败。
```

### 6.2 低功耗专用提示词

```text
当 requirements.md 或 power_profile 要求低功耗时：

你必须先生成或更新 power_profile。
低功耗代码必须明确：

- 运行频率
- 空闲策略
- 低功耗模式
- 进入条件
- 唤醒源
- 唤醒后时钟恢复
- 外设恢复
- 未用 GPIO 策略
- 调试日志策略
- 功耗测量方法

禁止为了调试而长期周期性输出串口日志。
禁止用忙等保持任务活跃。
禁止在未确认唤醒源时进入 Stop/Standby/Shutdown。
未实测功耗时，报告不得写具体功耗数字。
```

### 6.3 RTOS 专用提示词

```text
当 rtos_profile.enabled=true 时：

必须区分 driver 层和 RTOS app 层。
driver 层不得直接依赖 FreeRTOS/CMSIS-RTOS API。
RTOS app 层负责 task、queue、timer、event、mutex。
每个外设必须指定 owner task。
ISR 只能使用 FromISR API 通知 task。
scheduler 启动后禁止 HAL_Delay。
周期任务必须使用 vTaskDelayUntil/osDelayUntil 或软件定时器。
低功耗 RTOS 工程必须启用 tickless idle 或给出不能启用的原因。
关键 task、queue、timer 默认静态分配。
必须检查 task stack high water mark。
必须开启 configASSERT、stack overflow hook、malloc failed hook。
```

### 6.4 资源占用专用提示词

```text
当 resource_budget 存在时：

你必须优先生成低占用代码。
默认使用 -Os。
禁止 printf float。
禁止 scanf。
禁止 malloc/free。
禁止递归和 VLA。
新增数组必须说明大小和生命周期。
新增字符串日志必须受 DEBUG 宏控制。
构建后必须运行 make size 并解析 map 文件。
如果 Flash/RAM 超过预算，必须优化或报告失败，不能伪装成功。
```

---

## 7. 建议修改 OpenCode 权限

当前只禁 `rm *` 和 `rm -rf *` 还不够。建议使用更细的白名单策略。

### 7.1 允许的命令

```text
make build
make clean build
make size
make verify
make flash
make reset
make help

python -m embedded_driver_pipeline opencode-tool project-context ...
python -m embedded_driver_pipeline opencode-tool manual-search ...
python -m embedded_driver_pipeline opencode-tool build ...
python -m embedded_driver_pipeline opencode-tool serial-capture ...

arm-none-eabi-size
arm-none-eabi-objdump
arm-none-eabi-nm

grep
find
sed
awk
cat
head
tail
wc
```

### 7.2 禁止的命令

```text
sudo
su
curl
wget
pip install
npm install
git reset --hard
git clean -fdx
dd
mkfs
mount
umount
chmod -R
chown -R
rm -rf /
rm -rf user_file
rm -rf output/analysis
rm -rf manual_library
rm -rf sdks
```

### 7.3 禁止修改路径

```text
ThirdParty/**
sdks/**
manual_library/**
uploads/**
output/analysis/**
output/sdk/**
原始上传文件
```

### 7.4 允许修改路径

```text
Inc/**
Src/**
Makefile
README.md
Linker/**
scripts/**
config/**
```

---

## 8. 建议新增自动检查脚本

建议新增：

```text
scripts/check_forbidden_patterns.py
scripts/check_resource_budget.py
scripts/check_low_power_rules.py
scripts/check_rtos_rules.py
scripts/check_makefile_sources.py
scripts/check_hal_conf_modules.py
scripts/check_clock_and_linker.py
scripts/check_official_doc_references.py
```

### 8.1 check_forbidden_patterns.py

检查：

```text
fail if malloc/free/realloc/new/delete appears
fail if HAL_Delay appears outside init-only allowed sections
fail if TODO/FIXME/stub/fake success appears
fail if printf appears in ISR/callback
fail if blocking HAL_UART_Transmit appears in ISR/callback
fail if while(1) busy wait appears without low-power WFI/WFE or scheduler blocking
fail if sprintf/strcpy/strcat/gets appears
```

### 8.2 check_resource_budget.py

检查：

```text
parse arm-none-eabi-size output
parse .map file
compare text/data/bss with resource_budget
detect printf float flags
detect debug strings in DEBUG=0 image
fail if Flash/RAM exceeds budget
write output/reports/resource_budget_report.json
```

### 8.3 check_low_power_rules.py

检查：

```text
if power_goal=low_power:
  require power_profile
  require wake_sources not empty
  require unused_gpio_policy
  require low_power_mode selected
  require log policy compatible with low power
  require measurement section in README
  require clock restore function for Stop modes
  forbid periodic state log in DEBUG=0 or POWER_MODE=LOW
  forbid entering Stop/Standby/Shutdown without configured wake source
  write output/reports/low_power_rule_report.json
```

### 8.4 check_rtos_rules.py

检查：

```text
if rtos_profile.enabled:
  require FreeRTOSConfig.h or CMSIS-RTOS2 config
  require configASSERT
  require configCHECK_FOR_STACK_OVERFLOW
  require malloc failed hook
  require FromISR API in ISR context
  forbid normal FreeRTOS API in ISR context
  forbid HAL_Delay after scheduler start
  require tickless idle when low_power=true or require explanation
  check interrupt priority macros
  check one owner task per peripheral when possible
  write output/reports/rtos_rule_report.json
```

### 8.5 check_makefile_sources.py

检查：

```text
all Src/**/*.c are included in Makefile or source glob
all include dirs exist
all HAL modules used by source are enabled in stm32xxxx_hal_conf.h
all linker/startup/device defines match MCU family
```

---

## 9. 建议的验收 gate

建议把“生成成功”改成下面这些 gate 全部通过。

### 9.1 Context gate

```text
已读取 embedded_project_context
requirements.md 存在
pin_map.json 存在
board_profile.json 存在
hardware_knowledge.md 存在
硬件事实未确认时，不进入最终工程生成
```

### 9.2 Build gate

```text
make clean build DEBUG=0 通过
无新增 warning，或 warning 有白名单和解释
生成 build_report.json
```

### 9.3 Source gate

```text
无 malloc/free/realloc
无递归
无 VLA
无 TODO/FIXME/stub/fake success
无主循环/任务/callback/ISR 中的 HAL_Delay
无 ISR/callback 中 printf 和阻塞 UART
```

### 9.4 Makefile gate

```text
所有新增 .c 文件已加入构建
include path 与 HAL conf 一致
startup 文件与 MCU 匹配
linker Flash/RAM 与 MCU 匹配
```

### 9.5 Resource gate

```text
Flash/RAM 未超过 resource_budget
map 文件已生成
DEBUG=0 后日志字符串减少
printf float 未启用，除非明确允许
```

### 9.6 Low-power gate

```text
power_profile 存在
wake source 明确
unused GPIO 策略明确
Stop 唤醒后恢复时钟
低功耗 release 禁止周期性串口刷屏
README 包含功耗测量方法
未实测时标记“未实测”
```

### 9.7 RTOS gate

```text
rtos_profile 存在
FreeRTOSConfig/CMSIS 配置合法
ISR 只调用 FromISR API
启用 configASSERT
启用 stack overflow hook
启用 malloc failed hook
task stack high water mark 有检查方法
tickless idle 已启用或有明确理由
```

### 9.8 Runtime gate

```text
烧录成功
复位成功
串口采集成功
DEBUG=1 下看到 [BOOT]/[INIT]/[STATE]
DEBUG=0 或 POWER_MODE=LOW 下无持续刷屏日志
错误日志有 [WARN]/[ERROR] 前缀
```

---

## 10. 建议的模板结构

不要只做一个模板到处加开关。建议拆成三类：

```text
embedded_driver_pipeline/templates/stm32/
  f1_gcc_make_baremetal/
  f1_gcc_make_lowpower/
  f1_gcc_make_freertos/
  f4_gcc_make_baremetal/
  f4_gcc_make_lowpower/
  f4_gcc_make_freertos/
  g0_gcc_make_baremetal/
  g0_gcc_make_lowpower/
  g0_gcc_make_freertos/
  l4_gcc_make_baremetal/
  l4_gcc_make_lowpower/
  l4_gcc_make_freertos/
  u5_gcc_make_lowpower/
  generic_gcc_make/
```

### 10.1 baremetal 模板

```text
Inc/
  main.h
  board_config.h
  driver_api.h
  debug_log.h
  modules/

Src/
  main.c
  driver_api.c
  debug_log.c
  modules/

Linker/
  memory.ld

Makefile
README.md
```

### 10.2 lowpower 模板

```text
Inc/
  app_power.h
  board_config.h
  driver_api.h
  debug_log.h

Src/
  main.c
  app_power.c
  driver_api.c
  debug_log.c

config/
  power_profile.json
  resource_budget.json

scripts/
  check_low_power_rules.py
  check_resource_budget.py
```

### 10.3 freertos/cmsis_os2 模板

```text
Inc/
  app_config.h
  board_config.h
  driver_api.h
  rtos_app.h
  app_tasks.h
  app_power.h
  app_watchdog.h
  modules/

Src/
  main.c
  driver_api.c
  rtos_app.c
  app_tasks.c
  app_power.c
  app_watchdog.c
  modules/

config/
  FreeRTOSConfig.h
  rtos_profile.json
  power_profile.json
  resource_budget.json
```

核心分层：

```text
main.c:
  HAL_Init
  SystemClock_Config
  Board_Init
  Driver_Init
  App_Start 或 RTOS_Start

driver_api.c:
  不依赖 RTOS

app_tasks.c:
  创建 task/queue/timer
  处理 RTOS 调度

app_power.c:
  统一处理 sleep/stop/tickless/clock restore

app_watchdog.c:
  统一处理 watchdog 喂狗和任务心跳
```

---

## 11. CubeMX `.ioc` 协同建议

### 11.1 为什么要加 `.ioc`

完全靠 agent 手写初始化有三个风险：

```text
1. 引脚复用容易错
2. 时钟树容易错
3. 外设参数容易错
```

CubeMX 能做引脚冲突、clock tree、外设参数和部分功耗估算的动态校验，所以建议让 agent 与 `.ioc` 协同。

### 11.2 推荐路线

第一阶段：

```text
保留 Makefile 模板
增加 .ioc 读取能力
从 .ioc 提取 MCU、外设、引脚、时钟摘要
写入 board_profile.json
```

第二阶段：

```text
agent 根据 board_profile/pin_map 生成 .ioc 草案
用户或工具校验 .ioc
CubeMX 生成初始化代码
agent 只改 USER CODE 区、模块文件、Makefile、README
```

第三阶段：

```text
支持从已有 CubeMX 工程反向导入：
.ioc -> board_profile -> requirements -> OpenCode 修改业务模块
```

### 11.3 agent 规则

```text
没有 .ioc 时：
  不得声称时钟树和外设初始化已由 CubeMX 校验。

有 .ioc 时：
  生成代码必须与 .ioc 中的 MCU、pinout、clock、peripheral 匹配。

修改 .ioc 时：
  必须生成变更摘要。
  必须提示用户重新用 CubeMX 生成初始化代码，或调用本地可用的 cube 工具链。
```

---

## 12. 串口日志与低功耗的冲突修正

当前文档建议主循环早期周期性重复输出运行摘要，便于避免打开串口太晚漏掉启动日志。这个对调试有效，但对低功耗不友好。

建议改成按模式处理：

```text
DEBUG=1:
  允许启动阶段周期性输出 [BOOT]/[INIT]/[STATE]
  最长持续 N 秒
  之后降频或事件触发输出

DEBUG=0:
  禁止持续周期性状态日志
  只允许关键错误日志或完全关闭日志

POWER_MODE=LOW:
  禁止持续串口刷屏
  禁止 LED 高频闪烁
  UART 调试外设在空闲后应允许关闭、挂起或不初始化

POWER_MODE=NORMAL:
  可保留低频状态日志
```

建议在 `debug_log.h` 中增加：

```c
#define DEBUG_LOG_ENABLE          1
#define DEBUG_LOG_BOOT_REPEAT_MS  500U
#define DEBUG_LOG_BOOT_REPEAT_MAX 5U
#define DEBUG_LOG_STATE_ENABLE    0
#define DEBUG_LOG_RELEASE_SILENT  1
```

让日志像“带闹钟的猫头鹰”，该醒时醒，没事别在夜里吵电池。

---

## 13. HAL 与 LL 使用策略

建议在文档里加一段：

```markdown
## HAL/LL 使用策略

默认使用 HAL 完成初始化和常规外设驱动，以保证可移植性和易维护性。

在以下场景可以使用 LL：

- 中断路径需要降低延迟。
- 低功耗路径需要精确控制寄存器。
- 资源预算紧张，HAL 封装带来明显 Flash/RAM 压力。
- 官方手册或 SDK 示例明确推荐 LL。

使用 LL 时必须满足：

- README 写明使用 LL 的原因。
- 不破坏 HAL handle 状态。
- 不与 CubeMX 生成代码冲突。
- 对寄存器位含义引用官方手册或 SDK 头文件。
```

---

## 14. 建议加入 README 生成要求

每个生成工程的 README 至少包含：

```markdown
# 工程说明

## 目标

## MCU 与板级信息

## 已确认硬件事实

## 引脚表

## 构建命令

## 烧录命令

## 串口日志说明

## 资源占用

- Flash:
- RAM:
- Heap:
- Stack:

## 低功耗策略

- 运行频率：
- 空闲策略：
- 低功耗模式：
- 唤醒源：
- 唤醒后恢复：
- 未用 GPIO 策略：
- 日志策略：

## 功耗测量方法

- 测量工具：
- 测量点：
- 测量步骤：
- 当前状态：未实测/已实测
- 实测结果：

## RTOS 配置

- RTOS：
- tick rate：
- tickless idle：
- task 列表：
- queue/timer/event 列表：
- stack high water mark 检查方法：

## 验收结果

- build gate：
- source gate：
- resource gate：
- low-power gate：
- rtos gate：
- runtime gate：
```

---

## 15. 建议加入的 project_config 示例

```json
{
  "project_name": "stm32_low_power_sensor",
  "mcu": "STM32F103C8T6",
  "toolchain": "arm-none-eabi-gcc",
  "template": "f1_gcc_make_lowpower",
  "power_profile": {
    "power_goal": "low_power",
    "supply": "battery",
    "target_current_run_ma": null,
    "target_current_sleep_ua": null,
    "default_run_clock_hz": 8000000,
    "allowed_low_power_modes": ["sleep", "stop1"],
    "forbidden_low_power_modes": ["standby", "shutdown"],
    "wake_sources": ["uart_rx", "gpio_key", "rtc"],
    "wake_latency_ms_max": 50,
    "state_retention_required": true,
    "unused_gpio_policy": "analog_no_pull",
    "debug_log_policy": "boot_only",
    "clock_restore_required_after_stop": true,
    "measurement_required": true,
    "measurement_tool": "unknown"
  },
  "resource_budget": {
    "flash_max_bytes": 65536,
    "ram_max_bytes": 20480,
    "heap_max_bytes": 0,
    "main_stack_min_bytes": 1024,
    "rtos_task_count_max": 0,
    "rtos_total_stack_max_bytes": null,
    "printf_float_allowed": false,
    "scanf_allowed": false,
    "malloc_allowed": false,
    "recursion_allowed": false,
    "vla_allowed": false,
    "compiler_optimize": "-Os",
    "link_gc_sections_required": true
  },
  "rtos_profile": {
    "enabled": false,
    "rtos": "none",
    "static_allocation_required": true,
    "dynamic_allocation_allowed": false,
    "tick_rate_hz_max": 1000,
    "tickless_idle_required_for_low_power": false,
    "scheduler_owns_systick": false,
    "hal_timebase": "systick",
    "hal_delay_after_scheduler": "forbidden",
    "isr_api_rule": "only_from_isr_variants",
    "peripheral_ownership": "baremetal_only",
    "watchdog_supervisor_task": false,
    "stack_high_watermark_report": false,
    "config_assert_required": false,
    "stack_overflow_hook_required": false,
    "malloc_failed_hook_required": false
  }
}
```

RTOS 版本示例：

```json
{
  "template": "f1_gcc_make_freertos",
  "rtos_profile": {
    "enabled": true,
    "rtos": "freertos",
    "static_allocation_required": true,
    "dynamic_allocation_allowed": false,
    "tick_rate_hz_max": 1000,
    "tickless_idle_required_for_low_power": true,
    "scheduler_owns_systick": true,
    "hal_timebase": "tim6",
    "hal_delay_after_scheduler": "forbidden",
    "isr_api_rule": "only_from_isr_variants",
    "peripheral_ownership": "single_owner_task",
    "watchdog_supervisor_task": true,
    "stack_high_watermark_report": true,
    "config_assert_required": true,
    "stack_overflow_hook_required": true,
    "malloc_failed_hook_required": true
  }
}
```

---

## 16. 建议加入的最终验收 checklist

可以放到 `docs/stm32_generation_acceptance_checklist.md`：

```markdown
# STM32 工程生成验收 Checklist

## A. 上下文

- [ ] 已读取 embedded_project_context
- [ ] requirements.md 存在
- [ ] pin_map.json 存在
- [ ] board_profile.json 存在
- [ ] hardware_knowledge.md 存在
- [ ] 硬件事实已人工确认
- [ ] 未确认项没有被当作事实使用

## B. 构建

- [ ] make clean build DEBUG=0 通过
- [ ] make size 通过
- [ ] map 文件已生成
- [ ] 新增 .c 文件已进入构建

## C. 源码安全

- [ ] 无 malloc/free/realloc/new/delete
- [ ] 无递归
- [ ] 无 VLA
- [ ] 无无界字符串函数
- [ ] 无 TODO/FIXME/stub/fake success
- [ ] ISR 中无 printf/HAL_Delay/阻塞 I/O
- [ ] callback 中无复杂解析和阻塞操作

## D. 资源预算

- [ ] Flash 未超预算
- [ ] RAM 未超预算
- [ ] Heap 策略符合要求
- [ ] Stack 策略符合要求
- [ ] DEBUG=0 后日志字符串受控

## E. 低功耗

- [ ] power_profile 存在
- [ ] 低功耗模式明确
- [ ] 唤醒源明确
- [ ] 未用 GPIO 策略明确
- [ ] Stop 唤醒后恢复时钟
- [ ] 外设恢复策略明确
- [ ] DEBUG=0/POWER_MODE=LOW 无持续串口刷屏
- [ ] README 包含功耗测量方法
- [ ] 未实测时标记“未实测”

## F. RTOS

- [ ] rtos_profile 存在
- [ ] FreeRTOSConfig.h 或 CMSIS-RTOS2 配置存在
- [ ] scheduler 启动后无 HAL_Delay
- [ ] ISR 只使用 FromISR API
- [ ] 中断优先级规则正确
- [ ] 每个外设有 owner task 或互斥策略
- [ ] configASSERT 已启用
- [ ] stack overflow hook 已启用
- [ ] malloc failed hook 已启用
- [ ] stack high water mark 有检查方法
- [ ] tickless idle 已启用或有说明

## G. 板上验证

- [ ] 烧录成功
- [ ] 复位成功
- [ ] 串口采集成功
- [ ] DEBUG=1 有启动日志
- [ ] DEBUG=0/POWER_MODE=LOW 无持续刷屏
- [ ] 错误日志格式符合 [WARN]/[ERROR]
```

---

## 17. 推荐实施顺序

### 第一阶段：先把“提示”变成“硬约束”

优先改：

```text
1. 增加 power_profile
2. 增加 resource_budget
3. 增加 rtos_profile
4. 增加 check_forbidden_patterns.py
5. 增加 check_resource_budget.py
6. 修改 OpenCode 系统提示词
7. 把 DEBUG=0/POWER_MODE=LOW 日志规则写进模板
```

收益最大，改动相对小。

### 第二阶段：低功耗模板

新增：

```text
f1_gcc_make_lowpower
f4_gcc_make_lowpower
g0_gcc_make_lowpower
l4_gcc_make_lowpower
```

重点做：

```text
app_power.c
unused gpio policy
clock restore after stop
README measurement section
low_power_rule_report.json
```

### 第三阶段：RTOS 模板

新增：

```text
f1_gcc_make_freertos
f4_gcc_make_freertos
l4_gcc_make_freertos
```

重点做：

```text
FreeRTOSConfig.h
rtos_app.c
app_tasks.c
app_watchdog.c
app_power.c
HAL timebase TIM6/TIM7
tickless idle
static allocation
stack high water mark report
```

### 第四阶段：CubeMX `.ioc` 协同

实现：

```text
parse .ioc
generate .ioc draft
diff .ioc
sync .ioc -> board_profile
sync .ioc -> requirements
```

### 第五阶段：真实板子回归集

建立板卡矩阵：

```text
Blue Pill STM32F103C8T6
NUCLEO-F401RE
NUCLEO-G071RB
NUCLEO-L476RG
NUCLEO-U575ZI-Q
```

每块板跑：

```text
baremetal blink
uart echo
lowpower wakeup
freertos task/queue
freertos tickless idle
```

---

## 18. 最小可落地 patch 清单

建议先创建这些文件：

```text
contracts/power_contract.json
contracts/resource_contract.json
contracts/rtos_contract.json
contracts/validation_contract.json

codegen_skills/stm32_low_power/SKILL.md
codegen_skills/stm32_resource_budget/SKILL.md
codegen_skills/stm32_rtos/SKILL.md

.opencode/skills/stm32-low-power/SKILL.md
.opencode/skills/stm32-resource-budget/SKILL.md
.opencode/skills/stm32-rtos/SKILL.md

scripts/check_forbidden_patterns.py
scripts/check_resource_budget.py
scripts/check_low_power_rules.py
scripts/check_rtos_rules.py
scripts/check_makefile_sources.py

docs/stm32_generation_acceptance_checklist.md
docs/stm32_low_power_rtos_generation_policy.md
```

然后修改：

```text
.opencode/opencode.jsonc
.opencode/plugin/embedded-agent.ts
embedded_driver_pipeline/contracts/generation_contract.json
embedded_driver_pipeline/contracts/requirements_contract.json
embedded_driver_pipeline/templates/template_index.json
embedded_driver_pipeline/templates/stm32/*/Makefile
embedded_driver_pipeline/templates/stm32/*/README.md
```

---

## 19. 最终建议

当前 embedded-agent 最值得保留的是“上下文工程化”的方向。不要让它变成一个只会聊天写代码的 agent。真正能让它稳定产出 STM32 工程的，是下面这条铁轨：

```text
硬件事实确认
  -> requirements.md
  -> power/resource/rtos profile
  -> 模板选择
  -> OpenCode 按 skills 修改
  -> build
  -> source gate
  -> resource gate
  -> low-power gate
  -> rtos gate
  -> serial/runtime gate
  -> repair with minimal diff
```

嵌入式固件像一只睡在电池上的小龙：  
代码要稳，日志要轻，外设要有主人，RTOS 要有秩序，功耗数字必须实测。  
把这些规则写成 contracts、skills、templates 和 gates，agent 才不会靠“灵感火花”焊板子，而是按工程轨道交付。

---

## 20. 官方参考链接

- ST：Introduction to Low power with STM32  
  https://wiki.st.com/stm32mcu/wiki/Introduction_to_Low_power_with_STM32

- ST：Getting started with PWR  
  https://wiki.st.com/stm32mcu/wiki/Getting_started_with_PWR

- ST：STM32CubeMX / STM32Cube overview  
  https://www.st.com/en/development-tools/stsw-stm32095.html

- ST：FreeRTOS FAQ  
  https://dev.st.com/stm32cube-docs/mw-freertos/2.0.0/en/docs/markup/freertos_faq.html

- ST：FreeRTOS Best Practices  
  https://dev.st.com/stm32cube-docs/mw-freertos/2.0.0/en/docs/markup/freertos_best_practices.html

- FreeRTOS：Low Power Support  
  https://freertos.org/Documentation/02-Kernel/02-Kernel-features/07-Lower-power-support

- Arm：CMSIS  
  https://www.arm.com/technologies/cmsis

- Arm：CMSIS 6 documentation  
  https://arm-software.github.io/CMSIS_6/

- ST：STM32CubeF1 HAL/LL package overview  
  https://www.st.com/en/embedded-software/stm32cubef1.html

- ST：UM1850, STM32F1 HAL and low-layer drivers  
  https://www.st.com/resource/en/user_manual/um1850-description-of-stm32f1-hal-and-lowlayer-drivers-stmicroelectronics.pdf
