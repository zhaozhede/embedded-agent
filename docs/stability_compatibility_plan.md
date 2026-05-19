# embedded-agent 稳定性与兼容性计划

## 当前定位

embedded-agent 负责资料准备、硬件解析、手册解析、人工核查、结构化需求和代码智能体上下文。代码开发、构建和调试由代码智能体在真实固件工程目录中完成。

## 已落地

1. 板级描述文件
   - 输出：`output/analysis/board_profile.json`
   - 作用：把 MCU、封装、外设、候选日志串口、时钟/下载/复位待确认项和模板兼容状态集中到一个可核查文件。
   - 人工核查必须覆盖 `board_profile.json`、`pin_map.json`、`hardware_knowledge.md`。

2. MCU 系列能力库
   - 位置：`embedded_driver_pipeline/mcu_capabilities/stm32/`
   - 当前覆盖：STM32F1、STM32F4、STM32G0、STM32H7、STM32L4。
   - 作用：给代码智能体明确不同系列的 HAL/CMSIS、时钟、调试、模板风险，不再靠提示词写死某块开发板。

3. 模板索引
   - 位置：`embedded_driver_pipeline/templates/template_index.json`
   - 当前状态：F1 模板 ready，F4/G0/H7/L4 为 planned。
   - 作用：以后扩展新系列时，只需补模板和索引，不需要改业务提示词。

4. 代码智能体工具
   - 新增工具：`embedded_project_context`
   - 作用：代码智能体可直接读取当前项目的 requirements、board_profile、pin_map、硬件事实、MCU 能力和模板状态。

## 后续按优先级推进

1. 扩展模板
   - 先补 STM32F4 或 G0 的最小 GCC Makefile 模板。
   - 每个模板必须有启动文件、链接脚本、HAL 配置、Makefile 和 smoke verify。

2. 增强 board_profile
   - 从原理图解析中更精确识别 HSE/LSE、BOOT、RESET、SWD、日志串口。
   - 对 unknown 字段在 Web 人工核查中给出明确提醒。

3. 增强需求文档契约
   - 需求文档继续只描述“要做什么”。
   - 硬件和芯片事实全部引用 board_profile、pin_map、manuals，不把具体开发板写进 embedded-agent 代码。

4. 清理旧工程生成代码
   - 当前旧后端仍保留以防回退。
   - 新流程稳定后，分批删除旧工程生成窗口、旧调试修复流程和无入口 API。

5. 做真实跨板验证
   - 至少验证一块 F1 和一块非 F1 板。
   - 验证重点：模板选择、board_profile 核查、代码智能体读取上下文、构建命令、日志串口。
