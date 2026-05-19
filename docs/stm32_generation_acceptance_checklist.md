# STM32 工程生成验收清单

生成工程不能只看“模型说完成”。至少需要检查以下项目。

## 上下文

- `requirements.md` 存在，并包含结构化需求摘要、文件树和验收标准。
- 如果使用 CubeMX 工程基座，`project_base.json` 中 `type` 应为 `cubemx_project`，并存在 `cubemx_project_manifest.json`。
- `board_profile.json` 存在。
- `pin_map.json` 已经人工核查。
- `hardware_knowledge.md` 已经人工核查。
- 需要手册事实时，已使用手册检索或缓存解析结果。

## 源码

- `Src/main.c` 保持短小。
- 业务模块在 `Src/modules/` 和 `Inc/modules/` 或项目约定目录。
- `Inc/driver_api.h` 和 `Src/driver_api.c` 作为统一入口。
- `Inc/board_config.h` 管理板级宏和可移植配置。
- `debug_log` 有宏开关，`DEBUG=0` 不需要删代码。
- 新增源码中文注释解释状态机、边界检查和关键时序。

## 构建

- 如果使用 CubeMX 工程基座，必须确认上传工程由 CubeMX 选择 Makefile 或 CMake 生成；仅 CubeIDE/Keil/IAR 工程暂不能作为基座。
- `make clean build DEBUG=1` 通过。
- `make clean build DEBUG=0` 通过。
- 所有 `Src/**/*.c` 已加入 Makefile 或被可靠 wildcard 覆盖。
- HAL conf、HAL 源文件、include path 和实际使用模块一致。
- 链接脚本和启动文件匹配 MCU 系列和容量。

## 资源

- 已运行 `make size` 或等价 size 检查。
- 如果设置了 `flash_max_bytes`，Flash 未超过预算。
- 如果设置了 `ram_max_bytes`，RAM 未超过预算。
- 无动态内存、递归、VLA、无界字符串函数，除非 profile 明确允许。

## 低功耗

- 只有 `power_profile.power_goal` 启用时才声明低功耗。
- wake source 明确。
- 未使用 GPIO 策略明确。
- Stop 类模式唤醒后恢复系统时钟。
- `DEBUG=0` 或 `POWER_MODE=LOW` 下无持续串口刷屏。
- README 包含功耗测量方法。
- 未实测时标记“未实测”。

## RTOS

- 只有 `rtos_profile.enabled=true` 时才引入 RTOS。
- driver 层不依赖 RTOS。
- 每个外设有 owner task 或明确互斥策略。
- ISR 使用 `FromISR` API。
- scheduler 启动后不使用 `HAL_Delay`。
- `configASSERT`、stack overflow hook、malloc failed hook 已配置。
- task stack high water mark 有检查方法。

## 运行

- 烧录成功。
- 复位成功。
- 串口采集成功。
- `DEBUG=1` 下能看到 `[BOOT]`、`[INIT]`、`[STATE]` 或项目约定的状态日志。
- 错误日志有清晰前缀，例如 `[WARN]`、`[ERROR]`。
