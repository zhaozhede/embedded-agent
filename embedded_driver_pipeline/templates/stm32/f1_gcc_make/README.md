# {{PROJECT_NAME}}

这是由嵌入式开发智能体复制出来的 STM32F1 最小模板基座。

- 目标芯片：{{TARGET_CHIP}}
- 封装：{{TARGET_PACKAGE}}
- CMSIS 宏：{{DEVICE_DEFINE}}
- Flash：{{FLASH_KB}}K
- RAM：{{RAM_KB}}K
- 模板：{{TEMPLATE_NAME}}

## 设计边界

这个模板只负责提供稳定、可编译的 STM32 HAL 工程骨架。它不假设板载 LED、调试串口或外设引脚；这些内容必须来自原理图解析结果或用户确认。

模型后续应优先增量修改 `Inc/board_config.h`、`Src/driver_api.c`、`Src/driver_api.h`，必要时再修改 `Src/main.c` 和 `Makefile`。

## 常用命令

```sh
make build
make flash
make verify
make clean
```
