# 模块知识

由本地文本抽取生成，只保留业务/模块资料。原理图硬件事实使用 output/analysis，已选手册正文使用 manual_search。
DeepSeek/OpenCode 在代码生成前可读取这些文本块；默认请用中文回答，技术标识符保持原样。

## 文档路由

```json
{
  "document_count": 5,
  "kimi_visual_page_count": 2,
  "text_chunk_count": 28,
  "warnings": []
}
```

- open_code_agent.sh: skipped, text_chunks=0, vision_pages=0
- open_validation_terminal.sh: skipped, text_chunks=0, vision_pages=0
- derived/selected_manuals.md: text_deepseek, text_chunks=2, vision_pages=0
- uploads/100ASK_STM32F103_MINI_.pdf: pdf_text_deepseek_plus_visual_kimi, text_chunks=21, vision_pages=1
- uploads/100ASK_STM32F103_MINI__1779889439.pdf: pdf_text_deepseek_plus_visual_kimi, text_chunks=5, vision_pages=1

## 已排除

- derived/selected_manuals.md: 已选手册只保留索引；正文应通过 manual_search 检索，避免把长手册目录混入工程生成上下文。
- uploads/100ASK_STM32F103_MINI_.pdf: 该文档包含原理图/视觉页，硬件事实应以 Kimi 解析后的 output/analysis 为准。
- uploads/100ASK_STM32F103_MINI__1779889439.pdf: 该文档包含原理图/视觉页，硬件事实应以 Kimi 解析后的 output/analysis 为准。

## 文本块

暂无业务/模块文本资料。

## Kimi 视觉页

- uploads/100ASK_STM32F103_MINI_.pdf 页=1 -> derived/vision_pages/100ASK_STM32F103_MINI_c3424b37_p1.png (短 PDF 且包含类似原理图的网络名)
- uploads/100ASK_STM32F103_MINI__1779889439.pdf 页=1 -> derived/vision_pages/100ASK_STM32F103_MINI__1779889439_ab8bb615_p1.png (短 PDF 且包含类似原理图的网络名)
