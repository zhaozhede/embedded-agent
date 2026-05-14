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


def test_kimi_provider_prefers_embedded_agent_moonshot_key(monkeypatch):
    monkeypatch.setattr(settings, "MOONSHOT_API_KEY", "sk-moonshot")
    monkeypatch.setattr(settings, "KIMI_API_KEY", "sk-legacy")

    provider = KimiProvider()

    assert provider.api_key == "sk-moonshot"
