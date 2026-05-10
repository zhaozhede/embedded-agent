# Embedded Driver Pipeline

本项目按 `嵌入式开发平台需求文档.md` 实现一个本地 CLI 流水线：

1. 调用 Kimi K2.6 解析原理图；
2. 本地扫描 SDK 并生成索引；
3. 调用 DeepSeek V4 Pro 生成驱动工程；
4. 执行 `make build`、`make flash`、`make verify` 并归档报告。

## 环境变量

可以直接写在根目录 `Makefile` 顶部：

```make
MOONSHOT_API_KEY ?= ...
DEEPSEEK_API_KEY ?= ...
```

也可以在 shell 里提前导出同名环境变量。

## 模型接口

- Kimi K2.6：`https://api.moonshot.cn/v1/chat/completions`，模型 `kimi-k2.6`；
- DeepSeek V4 Pro：`https://api.deepseek.com/chat/completions`，模型 `deepseek-v4-pro`。
- DeepSeek 代码生成默认使用官方 SSE 流式输出，终端会显示内容字符数进度。

Kimi K2.6 参数按官方文档约束配置：

- 视觉输入使用 `message.content` 的数组格式，图片字段为 `image_url`；
- 默认先通过 Kimi 文件接口上传图片，`purpose=image`，再用 `ms://<file_id>` 引用；
- `thinking` 使用 `{"type": "disabled"}` 或 `{"type": "enabled"}`；
- 输出长度使用 `max_completion_tokens`；
- 采样类参数使用模型默认值。

官方参考：

- https://platform.kimi.com/docs/api/overview
- https://platform.kimi.com/docs/guide/use-kimi-vision-model
- https://api-docs.deepseek.com/zh-cn/

## 运行

```bash
make run
```

SDK 单独索引：

```bash
make index-sdk
```

ST 全系芯片目录：

```bash
make st-catalog
make resolve-chip CHIP=STM32F103C8T6
```

本地可视化界面：

```bash
make web
```

默认地址：`http://127.0.0.1:4173`

## 配置文件

见 `examples/project_config.json`。

关键字段：

- `schematic_files`：原理图 PDF 或图片；
- `target_vendor`、`target_chip`、`target_package`：目标芯片信息；
- `sdk_path`：厂商 SDK 路径，ST 芯片可填 `auto`；
- `st_catalog_path`：ST 芯片目录 JSON；
- `auto_resolve_st_sdk`：按目标芯片自动解析 STM32Cube SDK；
- `flash.command`：写入生成 Makefile 的烧录命令；
- `verify.command`：写入生成 Makefile 的验证命令；
- `make_build`、`make_flash`、`make_verify`：流水线实际执行的 Makefile target。
- `reuse_schematic_artifacts`、`reuse_sdk_index`、`reuse_generated_project`：调试时复用已有中间产物，减少重复模型调用。

## 输出

运行目录由 `output_dir` 指定，包含：

- `hardware_knowledge.md`
- `pin_map.json`
- `sdk_manifest.json`
- `sdk_api_index.json`
- `validation_report.json`
- `generated_project_round_*`
- `build_report.json`
- `flash_report.json`
- `verify_report.json`
- `pipeline_summary.json`
- `logs/model_calls.jsonl`
