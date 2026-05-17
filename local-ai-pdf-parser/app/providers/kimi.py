import json
import base64
import hashlib
import re
from io import BytesIO
from pathlib import Path
import httpx
from PIL import Image
from app.providers.base import VisionModelProvider
from app.config import settings
from app.utils.logging import get_logger
from app.config import CACHE_DIR

logger = get_logger("kimi_provider")

VISION_PROMPT = """你是嵌入式技术文档图像解析器。

请根据图片和上下文解析该图的技术含义。默认使用中文分析和返回；除 JSON 字段名、协议名、寄存器名、信号名等技术标识符外，所有自然语言内容必须使用中文。

要求：
1. 只根据图片和上下文回答。
2. 不要补充文档中没有的信息。
3. 看不清的文字标记为 [unclear]。
4. 不确定的内容放入 uncertain_parts。
5. 不要把图像重新 OCR 成一坨文本。
6. 要输出图像的语义结构。
7. 如果是时序图或波形图，必须识别信号线、方向、命令、数据阶段、时序关系。
8. 如果是框图，必须识别模块、连接关系、数据流向。
9. 如果是原理图，必须识别器件、网络名、引脚、供电、上拉下拉、连接关系。
10. 输出必须是合法 JSON。
11. semantic_description、uncertain_parts、raw_visible_text 等自然语言字段必须使用中文。

输出 JSON 格式：
{
  "figure_id": "",
  "figure_type": "waveform | timing_diagram | block_diagram | schematic | screenshot | photo | chart | other",
  "title": "",
  "protocol": "",
  "signals": [],
  "modules": [],
  "connections": [],
  "operation": "",
  "sequence": [],
  "key_values": {},
  "semantic_description": "",
  "raw_visible_text": [],
  "uncertain_parts": [],
  "confidence": 0.0
}
"""

PAGE_OCR_PROMPT = """你是嵌入式技术手册页面 OCR 与结构化转写器。

请只根据图片内容转写这一页可见的技术正文。默认使用中文；英文命令、寄存器、协议名、代码、单位、参数名必须保持原样。

要求：
1. 不要补充图片里没有的信息。
2. 保留 AT 命令、函数名、寄存器名、引脚名、参数格式、示例数据、表格内容。
3. 去掉页眉、页脚、页码、水印、重复文档标题，例如模块名页眉、公司网址、单独页码；只保留章节标题和正文。
4. text_markdown 必须是易读 Markdown：章节标题单独成行，编号列表每项单独成行，命令和 JSON 示例使用代码块或行内代码；不要把整页合成一个长段落。
5. 看不清的文字标记为 [unclear]。
6. 如果这一页确实只有页眉页脚或空白，text_markdown 返回空字符串，并说明原因。
7. 输出必须是合法 JSON。

输出 JSON 格式：
{
  "status": "parsed",
  "text_markdown": "",
  "raw_visible_text": [],
  "tables": [],
  "uncertain_parts": [],
  "confidence": 0.0
}
"""


class KimiProvider(VisionModelProvider):
    PROMPT_VERSION = "v1.2"
    PAGE_OCR_PROMPT_VERSION = "page-ocr-v1.1"
    _global_api_key_invalid = False

    def __init__(self):
        self.api_key = (settings.MOONSHOT_API_KEY or settings.KIMI_API_KEY or "").strip().strip("'\"")
        self.base_url = settings.KIMI_BASE_URL.rstrip("/")
        self.model = settings.KIMI_MODEL
        # Check if global error cache exists (e.g. from previous provider instance)
        if not KimiProvider._global_api_key_invalid:
            global_cache = self._get_global_error_cache_path()
            if global_cache.exists():
                try:
                    data = json.loads(global_cache.read_text(encoding="utf-8"))
                    if data.get("status") == "vision_skipped_api_key_invalid":
                        KimiProvider._global_api_key_invalid = True
                except Exception:
                    pass

    def _cache_key(self, image_bytes: bytes) -> str:
        # vision_cache_key = sha256(image_bytes + prompt_version + provider_name + model_name)
        data = image_bytes + self.PROMPT_VERSION.encode() + b"kimi" + self.model.encode()
        return hashlib.sha256(data).hexdigest()

    def _page_ocr_cache_key(self, image_bytes: bytes) -> str:
        data = image_bytes + self.PAGE_OCR_PROMPT_VERSION.encode() + b"kimi-page-ocr" + self.model.encode()
        return hashlib.sha256(data).hexdigest()

    def _get_cache_path(self, cache_key: str) -> Path:
        return CACHE_DIR / f"vision_{cache_key}.json"

    def _get_global_error_cache_path(self) -> Path:
        return CACHE_DIR / "kimi_global_error.json"

    def parse_figure(self, image_path: str, context: dict) -> dict:
        if not self.api_key:
            logger.warning("MOONSHOT_API_KEY not set, skipping vision parse")
            return {
                "status": "vision_skipped_no_api_key",
                "error": "未配置 MOONSHOT_API_KEY，已跳过图像语义解析。"
            }

        # Check global API key invalid flag
        if KimiProvider._global_api_key_invalid:
            logger.warning("Kimi API Key marked invalid earlier, skipping vision parse")
            return {
                "status": "vision_skipped_api_key_invalid",
                "error": "Kimi API Key 无效（401 Unauthorized），已跳过后续图像语义解析。请检查 embedded-agent 根目录 .env 中的 MOONSHOT_API_KEY。"
            }

        image_bytes = _prepare_image_for_kimi(Path(image_path).read_bytes())
        cache_key = self._cache_key(image_bytes)
        cache_path = self._get_cache_path(cache_key)

        if cache_path.exists():
            logger.info(f"Vision cache hit: {cache_key}")
            return json.loads(cache_path.read_text(encoding="utf-8"))

        b64 = base64.b64encode(image_bytes).decode("ascii")
        mime = "image/png"

        context_text = json.dumps(context, ensure_ascii=False, indent=2)
        content = [
            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
            {"type": "text", "text": VISION_PROMPT + "\n\n上下文：\n" + context_text},
        ]

        try:
            resp = httpx.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": "你是严谨的技术手册图像解析器。默认使用中文分析和返回；除 JSON 字段名和必要技术标识符外，所有自然语言内容必须使用中文。只输出合法 JSON。"},
                        {"role": "user", "content": content},
                    ],
                    "thinking": {"type": "disabled"},
                    "max_completion_tokens": 4096,
                    "response_format": {"type": "json_object"},
                },
                timeout=120.0,
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["choices"][0]["message"]["content"]
            # Extract JSON from markdown code block if present
            if "```json" in text:
                text = text.split("```json")[1].split("```")[0].strip()
            elif "```" in text:
                text = text.split("```")[1].split("```")[0].strip()
            result = json.loads(text)
            result["status"] = "parsed"
            # Save cache
            cache_path.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
            return result
        except httpx.HTTPStatusError as e:
            status_code = e.response.status_code if hasattr(e, 'response') else 0
            response_text = _redact_secret(e.response.text if hasattr(e, "response") else str(e))
            if status_code == 401:
                KimiProvider._global_api_key_invalid = True
                error_result = {
                    "status": "vision_skipped_api_key_invalid",
                    "error": "Kimi API Key 无效（401 Unauthorized）。可能原因：1. Key 未填写 2. Key 错误 3. Key 已过期/被禁用。请在 embedded-agent 根目录 .env 中检查 MOONSHOT_API_KEY 后重试。"
                }
                self._get_global_error_cache_path().write_text(
                    json.dumps(error_result, ensure_ascii=False), encoding="utf-8"
                )
                logger.error("Kimi API Key invalid (401). All subsequent vision calls will be skipped.")
                return error_result
            elif status_code == 429:
                logger.error(f"Kimi rate limit exceeded (429): {response_text}")
                return {
                    "status": "vision_failed",
                    "error": "Kimi 请求速率超限（429），请稍后重试或降低并发。"
                }
            else:
                logger.error(f"Vision parse failed (HTTP {status_code}): {response_text}")
                return {
                    "status": "vision_failed",
                    "error": f"HTTP {status_code}: {response_text}"
                }
        except Exception as e:
            logger.error(f"Vision parse failed: {e}")
            return {
                "status": "vision_failed",
                "error": str(e),
            }

    def parse_page_text(self, image_path: str, context: dict) -> dict:
        if not self.api_key:
            logger.warning("MOONSHOT_API_KEY not set, skipping page OCR")
            return {
                "status": "vision_skipped_no_api_key",
                "error": "未配置 MOONSHOT_API_KEY，已跳过页面 OCR。"
            }

        if KimiProvider._global_api_key_invalid:
            logger.warning("Kimi API Key marked invalid earlier, skipping page OCR")
            return {
                "status": "vision_skipped_api_key_invalid",
                "error": "Kimi API Key 无效（401 Unauthorized），已跳过页面 OCR。请检查 embedded-agent 根目录 .env 中的 MOONSHOT_API_KEY。"
            }

        image_bytes = _prepare_image_for_kimi(Path(image_path).read_bytes())
        cache_key = self._page_ocr_cache_key(image_bytes)
        cache_path = self._get_cache_path(cache_key)

        if cache_path.exists():
            logger.info(f"Page OCR cache hit: {cache_key}")
            return json.loads(cache_path.read_text(encoding="utf-8"))

        b64 = base64.b64encode(image_bytes).decode("ascii")
        mime = "image/png"
        context_text = json.dumps(context, ensure_ascii=False, indent=2)
        content = [
            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
            {"type": "text", "text": PAGE_OCR_PROMPT + "\n\n上下文：\n" + context_text},
        ]

        try:
            resp = self._post_page_ocr(content, response_format=True)
            resp.raise_for_status()
            try:
                result = self._parse_page_ocr_response(resp.json(), allow_malformed_json_as_text=False)
            except (json.JSONDecodeError, ValueError) as first_error:
                logger.warning(f"Page OCR JSON-mode response unusable, retrying as plain text: {first_error}")
                retry = self._post_page_ocr(content, response_format=False)
                retry.raise_for_status()
                result = self._parse_page_ocr_response(
                    retry.json(),
                    allow_malformed_json_as_text=True,
                )
            result["prompt_version"] = self.PAGE_OCR_PROMPT_VERSION
            cache_path.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
            return result
        except httpx.HTTPStatusError as e:
            status_code = e.response.status_code if hasattr(e, 'response') else 0
            response_text = _redact_secret(e.response.text if hasattr(e, "response") else str(e))
            if status_code == 401:
                KimiProvider._global_api_key_invalid = True
                error_result = {
                    "status": "vision_skipped_api_key_invalid",
                    "error": "Kimi API Key 无效（401 Unauthorized）。请在 embedded-agent 根目录 .env 中检查 MOONSHOT_API_KEY 后重试。"
                }
                self._get_global_error_cache_path().write_text(
                    json.dumps(error_result, ensure_ascii=False), encoding="utf-8"
                )
                logger.error("Kimi API Key invalid (401). All subsequent page OCR calls will be skipped.")
                return error_result
            if status_code == 429:
                logger.error(f"Kimi page OCR rate limit exceeded (429): {response_text}")
                return {
                    "status": "vision_failed",
                    "error": "Kimi 请求速率超限（429），请稍后重试或降低并发。"
                }
            logger.error(f"Page OCR failed (HTTP {status_code}): {response_text}")
            return {
                "status": "vision_failed",
                "error": f"HTTP {status_code}: {response_text}"
            }
        except Exception as e:
            logger.error(f"Page OCR failed: {e}")
            return {
                "status": "vision_failed",
                "error": str(e),
            }

    def _post_page_ocr(self, content: list[dict], *, response_format: bool) -> httpx.Response:
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": "你是严谨的技术手册 OCR 转写器。只输出合法 JSON；如果无法保证 JSON，则直接输出干净的 Markdown 正文。",
                },
                {"role": "user", "content": content},
            ],
            "thinking": {"type": "disabled"},
            "max_completion_tokens": 4096,
        }
        if response_format:
            payload["response_format"] = {"type": "json_object"}
        return httpx.post(
            f"{self.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=120.0,
        )

    def _parse_page_ocr_response(self, data: dict, *, allow_malformed_json_as_text: bool = False) -> dict:
        text = _assistant_message_text(data)
        if not text:
            raise ValueError("Kimi 返回空内容")
        json_text = _extract_json_object_text(text)
        if json_text:
            try:
                result = json.loads(json_text)
                result["status"] = result.get("status") or "parsed"
                return result
            except json.JSONDecodeError:
                if not allow_malformed_json_as_text and (text.lstrip().startswith("{") or "```json" in text):
                    raise
                text = _strip_jsonish_wrapper(text)
        elif allow_malformed_json_as_text and (text.lstrip().startswith("{") or "```json" in text):
            text = _strip_jsonish_wrapper(text)
        return {
            "status": "parsed",
            "text_markdown": text.strip(),
            "raw_visible_text": [line.strip() for line in text.splitlines() if line.strip()],
            "tables": [],
            "uncertain_parts": ["Kimi 未按 JSON 返回；已按纯文本 OCR 结果写入。"],
            "confidence": 0.5,
        }


def _prepare_image_for_kimi(image_bytes: bytes) -> bytes:
    """Keep manual diagrams within Kimi vision's recommended resolution/body size."""
    max_width = 4096
    max_height = 2160
    with Image.open(BytesIO(image_bytes)) as image:
        image.load()
        if image.mode not in {"RGB", "L"}:
            image = image.convert("RGB")
        width, height = image.size
        scale = min(max_width / width, max_height / height, 1.0)
        if scale < 1.0:
            image = image.resize((max(1, int(width * scale)), max(1, int(height * scale))), Image.Resampling.LANCZOS)
        output = BytesIO()
        image.save(output, format="PNG", optimize=True)
        return output.getvalue()


def _redact_secret(text: str) -> str:
    return re.sub(r"sk-[A-Za-z0-9_-]{6,}", "sk-<redacted>", text)


def _assistant_message_text(data: dict) -> str:
    choices = data.get("choices") if isinstance(data, dict) else None
    if not choices:
        return ""
    message = choices[0].get("message", {}) if isinstance(choices[0], dict) else {}
    content = message.get("content") or message.get("reasoning_content") or ""
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, dict):
                text = item.get("text") or item.get("content") or ""
                if text:
                    parts.append(str(text))
            elif item:
                parts.append(str(item))
        return "\n".join(parts).strip()
    return str(content or "").strip()


def _extract_json_object_text(text: str) -> str:
    raw = str(text or "").strip()
    if not raw:
        return ""
    if "```json" in raw:
        return raw.split("```json", 1)[1].split("```", 1)[0].strip()
    if raw.startswith("```") and "```" in raw[3:]:
        return raw.split("```", 2)[1].strip()
    if raw.startswith("{") and raw.endswith("}"):
        return raw
    return ""


def _strip_jsonish_wrapper(text: str) -> str:
    """Recover readable OCR text when a model returns broken JSON-like content.

    Page OCR often contains JSON examples such as {"type":"signin"}. When the
    model tries to wrap that Markdown inside JSON but misses escaping, the whole
    response becomes invalid JSON. In that case we keep the useful text instead
    of failing the page.
    """
    raw = str(text or "").strip()
    if not raw:
        return ""
    if "```json" in raw:
        raw = raw.split("```json", 1)[1].split("```", 1)[0].strip()
    elif raw.startswith("```") and "```" in raw[3:]:
        raw = raw.split("```", 2)[1].strip()

    match = re.search(r'"text_markdown"\s*:\s*"(?P<body>.*)', raw, flags=re.S)
    if match:
        body = match.group("body")
        body = re.split(
            r'"\s*,\s*\n\s*"(?:raw_visible_text|tables|uncertain_parts|confidence|status)"\s*:',
            body,
            maxsplit=1,
        )[0]
        body = body.strip()
        if body.endswith('",'):
            body = body[:-2]
        elif body.endswith('"'):
            body = body[:-1]
        body = (
            body.replace("\\n", "\n")
            .replace('\\"', '"')
            .replace("\\t", "\t")
            .replace("\\r", "")
            .replace("\\\\", "\\")
        )
        if body.strip():
            return body.strip()

    if raw.startswith("{"):
        raw = raw.strip("{}").strip()
    return raw
