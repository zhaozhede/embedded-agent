# Local AI PDF Parser

这是 embedded-agent 的内置手册解析模块，用来把技术类 PDF 解析成本地可管理、可预览、可检索、可供大模型按需查询的 Markdown、JSON 和 JSONL 文件。

它不再维护独立虚拟环境。依赖由 embedded-agent 根目录统一安装：

```bash
cd ..
make install
```

## 运行

推荐从 embedded-agent 根目录运行：

```bash
make manual-web
make manual-test
```

也可以在本目录运行兼容命令，它们仍然使用根目录 `.venv`：

```bash
make web
make test
```

独立 Web 默认地址：`http://127.0.0.1:7860`。

## API Key

手册解析图像语义使用 embedded-agent 统一的 Kimi API Key：

```env
MOONSHOT_API_KEY=sk-...
```

`KIMI_API_KEY` 仅作为旧配置兼容，不建议再单独填写。

## 功能

- 优先使用 PDF 文本层；
- 识别章节、段落、表格和代码块；
- 保守识别表格，避免普通段落被误判；
- 将 PDF 断行整理为更可读的 Markdown；
- 对波形图、时序图、框图、原理图片段等调用 Kimi K2.6 生成中文语义说明；
- 输出适合人读的 `document.md` / `document.html`；
- 输出适合检索的 `chunks.jsonl`；
- 供 embedded-agent 的 `manual_search` 本地工具按需检索。

## 输出目录

解析后的每个文档目录结构：

```text
data/library/<doc_id>/
├── source/original.pdf
├── metadata/document_meta.json
├── pages/page_XXX.json
├── page_images/page_XXX.png
├── figures/images/figure_XXX.png
├── figures/json/figure_XXX.json
├── outputs/
│   ├── document.md
│   ├── document.pdf_like.md
│   ├── document.html
│   ├── document.json
│   ├── chunks.jsonl
│   ├── manifest.json
│   └── parse_report.json
└── logs/
    ├── parse.log
    └── vision.log
```

## 模块边界

本模块只负责手册解析和本地检索数据准备。项目选择手册、同步到工作区、DeepSeek 调用 `manual_search`、生成工程等逻辑由 `embedded_driver_pipeline` 负责。
