from __future__ import annotations

import hashlib
import json
import mimetypes
import os
import re
import socket
import ssl
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable


@dataclass(frozen=True)
class ChatResponse:
    model: str
    content: str
    raw: dict[str, Any]
    elapsed_seconds: float


class OpenAICompatibleClient:
    def __init__(self, base_url: str, api_key_env: str, model: str, call_log: Path, timeout_seconds: int) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key_env = api_key_env
        self.model = model
        self.call_log = call_log
        self.timeout_seconds = timeout_seconds

    def chat_completions(
        self,
        payload: dict[str, Any],
        input_files: list[Path] | None = None,
        on_stream_delta: Callable[[dict[str, Any]], None] | None = None,
    ) -> ChatResponse:
        api_key = _api_key_from_env(self.api_key_env)

        payload = dict(payload)
        payload["model"] = payload.get("model", self.model)
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            url=f"{self.base_url}/chat/completions",
            data=body,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        started = time.time()
        status = "ok"
        error = None
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                if payload.get("stream"):
                    raw = self._read_streaming_response(response, on_stream_delta=on_stream_delta)
                else:
                    raw_text = response.read().decode("utf-8")
                    raw = json.loads(raw_text)
        except urllib.error.HTTPError as exc:
            status = "http_error"
            error = _sanitize_provider_error(exc.read().decode("utf-8", errors="replace"))
            self._log_call(payload, input_files, started, status, error)
            raise RuntimeError(_http_error_message(self.model, self.api_key_env, exc.code, error, api_key)) from exc
        except urllib.error.URLError as exc:
            status = "url_error"
            error = str(exc.reason)
            self._log_call(payload, input_files, started, status, error)
            raise RuntimeError(f"{self.model} request failed: {error}") from exc
        except (TimeoutError, socket.timeout) as exc:
            status = "timeout"
            error = str(exc) or f"request timed out after {self.timeout_seconds}s"
            self._log_call(payload, input_files, started, status, error)
            raise RuntimeError(f"{self.model} request timed out after {self.timeout_seconds}s: {error}") from exc
        except json.JSONDecodeError as exc:
            status = "bad_json"
            error = str(exc)
            self._log_call(payload, input_files, started, status, error)
            raise RuntimeError(f"{self.model} returned invalid JSON") from exc

        elapsed = time.time() - started
        content = _extract_content(raw)
        self._log_call(payload, input_files, started, status, None, raw)
        return ChatResponse(model=payload["model"], content=content, raw=raw, elapsed_seconds=elapsed)

    def _read_streaming_response(
        self,
        response: Any,
        on_stream_delta: Callable[[dict[str, Any]], None] | None = None,
    ) -> dict[str, Any]:
        content_parts: list[str] = []
        reasoning_parts: list[str] = []
        usage: dict[str, Any] | None = None
        finish_reason: str | None = None
        response_id: str | None = None
        last_progress = time.time()

        for raw_line in response:
            line = raw_line.decode("utf-8", errors="replace").strip()
            if not line or not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            try:
                chunk = json.loads(data)
            except json.JSONDecodeError:
                continue
            response_id = response_id or chunk.get("id")
            if chunk.get("usage"):
                usage = chunk["usage"]
            choices = chunk.get("choices") or []
            if choices:
                choice = choices[0]
                finish_reason = choice.get("finish_reason") or finish_reason
                delta = choice.get("delta") or {}
                reasoning_delta = ""
                content_delta = ""
                if delta.get("reasoning_content"):
                    reasoning_delta = str(delta["reasoning_content"])
                    reasoning_parts.append(reasoning_delta)
                if delta.get("content"):
                    content_delta = str(delta["content"])
                    content_parts.append(content_delta)
                if on_stream_delta and (content_delta or reasoning_delta):
                    on_stream_delta(
                        {
                            "content": content_delta,
                            "reasoning_content": reasoning_delta,
                            "content_chars": sum(len(part) for part in content_parts),
                            "reasoning_chars": sum(len(part) for part in reasoning_parts),
                        }
                    )
            now = time.time()
            if now - last_progress >= 10:
                print(
                    f"[llm] streaming response: {sum(len(part) for part in content_parts)} content chars, "
                    f"{sum(len(part) for part in reasoning_parts)} reasoning chars",
                    flush=True,
                )
                last_progress = now

        return {
            "id": response_id,
            "object": "chat.completion",
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": "".join(content_parts),
                        "reasoning_content": "".join(reasoning_parts) if reasoning_parts else None,
                    },
                    "finish_reason": finish_reason or "stop",
                }
            ],
            "usage": usage,
        }

    def upload_file(self, path: Path, purpose: str) -> dict[str, Any]:
        api_key = _api_key_from_env(self.api_key_env)

        last_error: tuple[str, str] | None = None
        for attempt in range(1, 4):
            started = time.time()
            boundary = f"----embedded-driver-{int(started * 1000)}-{attempt}"
            body = _multipart_body(path, purpose, boundary)
            request = urllib.request.Request(
                url=f"{self.base_url}/files",
                data=body,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": f"multipart/form-data; boundary={boundary}",
                },
                method="POST",
            )
            try:
                with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                    raw_text = response.read().decode("utf-8")
                    raw = json.loads(raw_text)
            except urllib.error.HTTPError as exc:
                error = _sanitize_provider_error(exc.read().decode("utf-8", errors="replace"))
                self._log_upload(path, purpose, started, "http_error", error, attempt=attempt)
                if not _retryable_http_status(exc.code) or attempt == 3:
                    raise RuntimeError(_http_error_message(self.model, self.api_key_env, exc.code, error, api_key, operation="file upload")) from exc
                last_error = ("http_error", error)
            except urllib.error.URLError as exc:
                error = str(exc.reason)
                self._log_upload(path, purpose, started, "url_error", error, attempt=attempt)
                if attempt == 3:
                    raise RuntimeError(f"{self.model} file upload failed after {attempt} attempts: {error}") from exc
                last_error = ("url_error", error)
            except (TimeoutError, socket.timeout, ssl.SSLError) as exc:
                error = str(exc) or f"file upload timed out after {self.timeout_seconds}s"
                self._log_upload(path, purpose, started, "timeout", error, attempt=attempt)
                if attempt == 3:
                    raise RuntimeError(f"{self.model} file upload timed out after {attempt} attempts: {error}") from exc
                last_error = ("timeout", error)
            except json.JSONDecodeError as exc:
                self._log_upload(path, purpose, started, "bad_json", str(exc), attempt=attempt)
                raise RuntimeError(f"{self.model} file upload returned invalid JSON") from exc
            else:
                self._log_upload(path, purpose, started, "ok", None, raw, attempt=attempt)
                return raw
            time.sleep(0.5 * attempt)

        status, error = last_error or ("failed", "unknown upload failure")
        raise RuntimeError(f"{self.model} file upload {status}: {error}")

    def _log_call(
        self,
        payload: dict[str, Any],
        input_files: list[Path] | None,
        started: float,
        status: str,
        error: str | None,
        raw: dict[str, Any] | None = None,
        attempt: int | None = None,
    ) -> None:
        self.call_log.parent.mkdir(parents=True, exist_ok=True)
        record = {
            "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started)),
            "model": payload.get("model", self.model),
            "base_url": self.base_url,
            "api_key_env": self.api_key_env,
            "status": status,
            "elapsed_seconds": round(time.time() - started, 3),
            "timeout_seconds": self.timeout_seconds,
            "input_files": [_file_digest(path) for path in input_files or []],
            "request_summary": _payload_summary(payload),
            "response_summary": _response_summary(raw) if raw else None,
            "error": error,
        }
        with self.call_log.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")

    def _log_upload(
        self,
        path: Path,
        purpose: str,
        started: float,
        status: str,
        error: str | None,
        raw: dict[str, Any] | None = None,
        attempt: int | None = None,
    ) -> None:
        self.call_log.parent.mkdir(parents=True, exist_ok=True)
        record = {
            "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started)),
            "operation": "file_upload",
            "base_url": self.base_url,
            "api_key_env": self.api_key_env,
            "purpose": purpose,
            "status": status,
            "elapsed_seconds": round(time.time() - started, 3),
            "timeout_seconds": self.timeout_seconds,
            "attempt": attempt,
            "input_file": _file_digest(path),
            "response_summary": {
                "id": raw.get("id"),
                "bytes": raw.get("bytes"),
                "filename": raw.get("filename"),
                "status": raw.get("status"),
                "purpose": raw.get("purpose"),
            }
            if raw
            else None,
            "error": error,
        }
        with self.call_log.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")


def _api_key_from_env(name: str) -> str:
    raw = os.environ.get(name)
    if raw is None:
        raise RuntimeError(f"missing API key environment variable: {name}")
    value = raw.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        value = value[1:-1].strip()
    if not value or value == "...":
        raise RuntimeError(f"missing API key environment variable: {name}")
    return value


def _http_error_message(
    model: str,
    api_key_env: str,
    status_code: int,
    error: str,
    api_key: str,
    operation: str = "request",
) -> str:
    provider_message = _provider_error_message(error)
    if status_code in {401, 403} or "authentication" in provider_message.lower() or "api key" in provider_message.lower():
        return (
            f"{model} {operation} HTTP {status_code}: API Key 认证失败 / API key authentication failed. "
            f"当前进程读取的是 {api_key_env} ({_api_key_fingerprint(api_key)})。"
            "请在 .env 或启动 make web 的终端设置新的有效 Key，然后重启 make web。"
            f"Provider message: {provider_message}"
        )
    return f"{model} {operation} HTTP {status_code}: {error}"


def _provider_error_message(error: str) -> str:
    try:
        raw = json.loads(error)
    except json.JSONDecodeError:
        return _sanitize_provider_error(error)
    if isinstance(raw, dict):
        detail = raw.get("error")
        if isinstance(detail, dict) and detail.get("message"):
            return _sanitize_provider_error(str(detail["message"]))
        if raw.get("message"):
            return _sanitize_provider_error(str(raw["message"]))
    return _sanitize_provider_error(error)


def _sanitize_provider_error(error: str) -> str:
    sanitized = re.sub(r"sk-[A-Za-z0-9_-]{6,}", "sk-<redacted>", error)
    sanitized = re.sub(r"Bearer\s+[A-Za-z0-9._~+/=-]+", "Bearer <redacted>", sanitized, flags=re.IGNORECASE)
    return sanitized


def _api_key_fingerprint(api_key: str) -> str:
    cleaned = api_key.strip()
    digest = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()[:8]
    suffix = cleaned[-4:] if len(cleaned) >= 4 else "short"
    return f"sha256:{digest}, suffix:{suffix}, length:{len(cleaned)}"


def _extract_content(raw: dict[str, Any]) -> str:
    choices = raw.get("choices") or []
    if not choices:
        return ""
    message = choices[0].get("message") or {}
    content = message.get("content", "")
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and "text" in item:
                parts.append(str(item["text"]))
        return "\n".join(parts)
    return str(content)


def _file_digest(path: Path) -> dict[str, Any]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            size += len(chunk)
            digest.update(chunk)
    return {
        "path": str(path),
        "bytes": size,
        "sha256": digest.hexdigest(),
    }


def _payload_summary(payload: dict[str, Any]) -> dict[str, Any]:
    messages = payload.get("messages", [])
    return {
        "message_count": len(messages),
        "response_format": payload.get("response_format"),
        "thinking": payload.get("thinking"),
        "reasoning_effort": payload.get("reasoning_effort"),
        "stream": payload.get("stream", False),
    }


def _response_summary(raw: dict[str, Any] | None) -> dict[str, Any] | None:
    if not raw:
        return None
    usage = raw.get("usage")
    choices = raw.get("choices") or []
    finish_reason = choices[0].get("finish_reason") if choices else None
    cache = {}
    if isinstance(usage, dict):
        cache = {
            "prompt_cache_hit_tokens": usage.get("prompt_cache_hit_tokens", 0),
            "prompt_cache_miss_tokens": usage.get("prompt_cache_miss_tokens", 0),
        }
    return {
        "id": raw.get("id"),
        "usage": usage,
        "cache": cache,
        "finish_reason": finish_reason,
    }


def _retryable_http_status(status: int) -> bool:
    return status in {408, 409, 425, 429, 500, 502, 503, 504}


def _multipart_body(path: Path, purpose: str, boundary: str) -> bytes:
    mime_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    chunks = [
        f"--{boundary}\r\n".encode("utf-8"),
        b'Content-Disposition: form-data; name="purpose"\r\n\r\n',
        purpose.encode("utf-8"),
        b"\r\n",
        f"--{boundary}\r\n".encode("utf-8"),
        f'Content-Disposition: form-data; name="file"; filename="{path.name}"\r\n'.encode("utf-8"),
        f"Content-Type: {mime_type}\r\n\r\n".encode("utf-8"),
        path.read_bytes(),
        b"\r\n",
        f"--{boundary}--\r\n".encode("utf-8"),
    ]
    return b"".join(chunks)
