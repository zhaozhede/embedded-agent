from __future__ import annotations


CHINESE_VISIBLE_REASONING_RULE = (
    "语言要求：默认使用中文输出所有面向用户可见的自然语言。"
    "服务商可能把 reasoning_content / 思维链 / 推理摘要流式返回给界面；"
    "这些内容同样是用户可见内容，请尽量使用简洁中文，"
    "避免输出类似 “The user wants...” 这样的英文元分析句。"
    "如需展示推理，优先输出短句式中文推理摘要。"
    "代码、路径、芯片型号、寄存器名、引脚名、宏名、AT 命令、JSON 字段名等技术标识符保持原样。"
)
