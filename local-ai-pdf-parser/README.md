# Local AI PDF Parser

本地 AI 可读 PDF 解析器，将技术类 PDF 解析成本地可管理、可检索、可供 AI 使用的 Markdown、JSON、JSONL 文件。

## 快速开始

```bash
make install
make web
```

然后打开浏览器访问 http://127.0.0.1:7860

## 功能特性

- **本地 Web 管理**：上传、解析、查看、下载一站式完成
- **文本层优先**：优先使用 PDF 自带文本层，不默认全页 OCR
- **智能页面分类**：自动识别文本、表格、代码、图像、扫描页等类型
- **图像语义解析**：对波形图、时序图、框图等调用视觉模型解析技术含义
- **结构化输出**：生成 `document.md`、`document.json`、`chunks.jsonl` 等 AI 易读格式
- **断点续跑**：已解析页面和图像结果缓存，避免重复调用模型
- **本地存储**：所有数据保存在本地，不上传第三方服务

## 目录结构

```
local-ai-pdf-parser/
├── Makefile
├── README.md
├── requirements.txt
├── .env.example
├── app/
│   ├── main.py
│   ├── config.py
│   ├── database.py
│   ├── models.py
│   ├── web/
│   ├── api/
│   ├── parser/
│   ├── providers/
│   └── utils/
├── data/
│   ├── uploads/
│   ├── library/
│   ├── cache/
│   └── tmp/
└── tests/
```

解析后的每个文档目录结构：

```
data/library/<doc_id>/
├── source/original.pdf
├── metadata/document_meta.json
├── pages/page_XXX.json
├── page_images/page_XXX.png
├── figures/images/figure_XXX.png
├── figures/json/figure_XXX.json
├── outputs/
│   ├── document.md
│   ├── document.json
│   ├── chunks.jsonl
│   ├── manifest.json
│   └── parse_report.json
└── logs/
    ├── parse.log
    └── vision.log
```

## 配置

复制 `.env.example` 为 `.env`，按需修改：

```env
APP_HOST=127.0.0.1
APP_PORT=7860
DATA_DIR=./data

VISION_PROVIDER=kimi
KIMI_API_KEY=your_key_here
KIMI_BASE_URL=https://api.moonshot.cn/v1
KIMI_MODEL=kimi-k2.6

MAX_UPLOAD_MB=500
MAX_PARSE_WORKERS=2
MAX_VISION_WORKERS=1

ENABLE_VISION=true
OPEN_BROWSER=true
```

## 命令

| 命令 | 说明 |
|------|------|
| `make install` | 创建虚拟环境并安装依赖 |
| `make web` | 启动 Web 服务并打开浏览器 |
| `make clean` | 清理临时文件和缓存 |
| `make clean-all` | 删除全部数据（需二次确认） |
| `make test` | 运行测试 |

## 技术栈

- **后端**：Python 3.11+, FastAPI, Uvicorn, SQLite
- **PDF 处理**：PyMuPDF, pdfplumber
- **前端**：HTML + CSS + JavaScript + Jinja2
- **视觉模型**：Kimi Vision Provider（可扩展）

## 开发阶段

- [x] 阶段 1：基础 Web 和文件管理
- [x] 阶段 2：文本层解析
- [x] 阶段 3：表格、代码、章节结构
- [x] 阶段 4：图像检测和裁剪
- [x] 阶段 5：视觉模型解析
- [x] 阶段 6：AI/RAG 输出
