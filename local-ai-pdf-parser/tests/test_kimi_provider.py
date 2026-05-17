import json
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from app.config import settings
from app.providers.kimi import KimiProvider


class FakeResponse:
    status_code = 200
    text = '{"ok": true}'

    def raise_for_status(self):
        return None

    def json(self):
        return {"choices": [{"message": {"content": json.dumps({"confidence": 1.0})}}]}


class EmptyResponse(FakeResponse):
    def json(self):
        return {"choices": [{"message": {"content": ""}}]}


class PlainTextResponse(FakeResponse):
    def json(self):
        return {
            "choices": [
                {
                    "message": {
                        "content": (
                            "3.4.7 配置为服务器：\n\n"
                            "A 发送 `{\"type\":\"signin\",\"name\":\"UserNameA\"}`\n\n"
                            "AT+CIPSERVER=<mode>[,<port>]"
                        )
                    }
                }
            ]
        }


class MalformedJsonishResponse(FakeResponse):
    def json(self):
        return {
            "choices": [
                {
                    "message": {
                        "content": (
                            "{\n"
                            '  "status": "parsed",\n'
                            '  "text_markdown": "3.4.7 配置为服务器：\n'
                            "A 发送 `{\"type\":\"signin\",\"name\":\"UserNameA\"}`\n"
                            "AT+CIPSERVER=<mode>[,<port>]\",\n"
                            '  "confidence": 0.8\n'
                            "}"
                        )
                    }
                }
            ]
        }


def _png(path: Path):
    image = Image.new("RGB", (16, 16), "white")
    output = BytesIO()
    image.save(output, format="PNG")
    path.write_bytes(output.getvalue())


def test_kimi_payload_matches_k26_vision_requirements(tmp_path):
    image = tmp_path / "page.png"
    _png(image)

    provider = KimiProvider()
    provider.api_key = "sk-test"
    provider._get_cache_path = lambda key: tmp_path / f"{key}.json"

    with patch("app.providers.kimi.httpx.post", return_value=FakeResponse()) as post:
        result = provider.parse_figure(str(image), {"caption": "Figure 1"})

    assert result["status"] == "parsed"
    payload = post.call_args.kwargs["json"]
    assert payload["model"] == provider.model
    assert payload["thinking"] == {"type": "disabled"}
    assert payload["response_format"] == {"type": "json_object"}
    assert "temperature" not in payload
    assert "top_p" not in payload
    assert isinstance(payload["messages"][1]["content"], list)
    assert payload["messages"][1]["content"][0]["type"] == "image_url"


def test_kimi_page_ocr_uses_text_extraction_prompt(tmp_path):
    image = tmp_path / "page.png"
    _png(image)

    provider = KimiProvider()
    provider.api_key = "sk-test"
    provider._get_cache_path = lambda key: tmp_path / f"{key}.json"

    with patch("app.providers.kimi.httpx.post", return_value=FakeResponse()) as post:
        result = provider.parse_page_text(str(image), {"page": 22})

    assert result["status"] == "parsed"
    payload = post.call_args.kwargs["json"]
    content_text = payload["messages"][1]["content"][1]["text"]
    assert "页面 OCR" in content_text
    assert "text_markdown" in content_text
    assert "不要把整页合成一个长段落" in content_text
    assert "去掉页眉、页脚、页码" in content_text
    assert payload["thinking"] == {"type": "disabled"}


def test_kimi_page_ocr_retries_and_wraps_plain_text(tmp_path):
    image = tmp_path / "page.png"
    _png(image)

    provider = KimiProvider()
    provider.api_key = "sk-test"
    provider._get_cache_path = lambda key: tmp_path / f"{key}.json"

    with patch("app.providers.kimi.httpx.post", side_effect=[EmptyResponse(), PlainTextResponse()]) as post:
        result = provider.parse_page_text(str(image), {"page": 22})

    assert post.call_count == 2
    assert result["status"] == "parsed"
    assert "AT+CIPSERVER" in result["text_markdown"]
    assert result["prompt_version"] == provider.PAGE_OCR_PROMPT_VERSION


def test_kimi_page_ocr_recovers_malformed_jsonish_markdown(tmp_path):
    image = tmp_path / "page.png"
    _png(image)

    provider = KimiProvider()
    provider.api_key = "sk-test"
    provider._get_cache_path = lambda key: tmp_path / f"{key}.json"

    with patch("app.providers.kimi.httpx.post", side_effect=[EmptyResponse(), MalformedJsonishResponse()]) as post:
        result = provider.parse_page_text(str(image), {"page": 24})

    assert post.call_count == 2
    assert result["status"] == "parsed"
    assert "配置为服务器" in result["text_markdown"]
    assert '{"type":"signin","name":"UserNameA"}' in result["text_markdown"]
    assert "AT+CIPSERVER" in result["text_markdown"]
    assert result["prompt_version"] == provider.PAGE_OCR_PROMPT_VERSION


def test_kimi_provider_prefers_embedded_agent_moonshot_key(monkeypatch):
    monkeypatch.setattr(settings, "MOONSHOT_API_KEY", "sk-moonshot")
    monkeypatch.setattr(settings, "KIMI_API_KEY", "sk-legacy")

    provider = KimiProvider()

    assert provider.api_key == "sk-moonshot"
