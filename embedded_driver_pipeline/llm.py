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


CHAT_COMPLETION_MAX_ATTEMPTS = 4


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

        original_payload = dict(payload)
        original_payload["model"] = original_payload.get("model", self.model)
        payload_for_attempt = original_payload
        accumulated_raw: dict[str, Any] | None = None
        overall_started = time.time()
        last_error = "unknown failure"

        for attempt in range(1, CHAT_COMPLETION_MAX_ATTEMPTS + 1):
            started = time.time()
            request = _chat_completion_request(self.base_url, api_key, payload_for_attempt)
            try:
                with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                    if payload_for_attempt.get("stream"):
                        raw = self._read_streaming_response(response, on_stream_delta=on_stream_delta)
                        if accumulated_raw:
                            raw = _combine_chat_responses(accumulated_raw, raw)
                        continuation_reason = _stream_continuation_reason(raw)
                        if continuation_reason:
                            last_error = continuation_reason
                            self._log_call(payload_for_attempt, input_files, started, "stream_incomplete", continuation_reason, raw, attempt=attempt)
                            next_payload = _continuation_payload(original_payload, raw, self.base_url)
                            if next_payload and attempt < CHAT_COMPLETION_MAX_ATTEMPTS:
                                _emit_stream_retry_event(on_stream_delta, attempt + 1, CHAT_COMPLETION_MAX_ATTEMPTS, continuation_reason, raw)
                                accumulated_raw = raw
                                payload_for_attempt = next_payload
                                time.sleep(_retry_delay_seconds(attempt))
                                continue
                            raise RuntimeError(f"{self.model} stream incomplete after {attempt} attempt(s): {continuation_reason}")
                    else:
                        raw_text = response.read().decode("utf-8")
                        raw = json.loads(raw_text)
            except urllib.error.HTTPError as exc:
                error = _sanitize_provider_error(exc.read().decode("utf-8", errors="replace"))
                self._log_call(payload_for_attempt, input_files, started, "http_error", error, attempt=attempt)
                if _retryable_http_status(exc.code) and attempt < CHAT_COMPLETION_MAX_ATTEMPTS:
                    last_error = f"HTTP {exc.code}: {error}"
                    _emit_stream_retry_event(on_stream_delta, attempt + 1, CHAT_COMPLETION_MAX_ATTEMPTS, last_error, accumulated_raw)
                    time.sleep(_retry_delay_seconds(attempt))
                    continue
                raise RuntimeError(_http_error_message(self.model, self.api_key_env, exc.code, error, api_key)) from exc
            except urllib.error.URLError as exc:
                error = str(exc.reason)
                self._log_call(payload_for_attempt, input_files, started, "url_error", error, attempt=attempt)
                if attempt < CHAT_COMPLETION_MAX_ATTEMPTS:
                    last_error = error
                    _emit_stream_retry_event(on_stream_delta, attempt + 1, CHAT_COMPLETION_MAX_ATTEMPTS, error, accumulated_raw)
                    time.sleep(_retry_delay_seconds(attempt))
                    continue
                raise RuntimeError(f"{self.model} request failed after {attempt} attempts: {error}") from exc
            except (TimeoutError, socket.timeout, ssl.SSLError) as exc:
                error = str(exc) or f"request timed out after {self.timeout_seconds}s"
                self._log_call(payload_for_attempt, input_files, started, "timeout", error, attempt=attempt)
                if attempt < CHAT_COMPLETION_MAX_ATTEMPTS:
                    last_error = error
                    _emit_stream_retry_event(on_stream_delta, attempt + 1, CHAT_COMPLETION_MAX_ATTEMPTS, error, accumulated_raw)
                    time.sleep(_retry_delay_seconds(attempt))
                    continue
                raise RuntimeError(f"{self.model} request timed out after {attempt} attempts: {error}") from exc
            except json.JSONDecodeError as exc:
                error = str(exc)
                self._log_call(payload_for_attempt, input_files, started, "bad_json", error, attempt=attempt)
                raise RuntimeError(f"{self.model} returned invalid JSON") from exc
            else:
                elapsed = time.time() - overall_started
                content = _extract_content(raw)
                self._log_call(payload_for_attempt, input_files, started, "ok", None, raw, attempt=attempt)
                return ChatResponse(model=payload_for_attempt["model"], content=content, raw=raw, elapsed_seconds=elapsed)

        raise RuntimeError(f"{self.model} request failed after {CHAT_COMPLETION_MAX_ATTEMPTS} attempts: {last_error}")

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
        tool_call_parts: dict[int, dict[str, Any]] = {}
        raw_reasoning_chars = 0
        last_progress = time.time()
        last_delta_emit = 0.0
        pending_content = ""
        pending_reasoning = ""
        saw_done = False
        stream_error: str | None = None
        pending_sse_data = ""

        def _flush_pending() -> None:
            nonlocal pending_content, pending_reasoning, last_delta_emit
            if not pending_content and not pending_reasoning:
                return
            if on_stream_delta:
                on_stream_delta({
                    "content": pending_content,
                    "reasoning_content": pending_reasoning,
                })
            pending_content = ""
            pending_reasoning = ""
            last_delta_emit = time.time()

        def _process_sse_data(data: str) -> bool:
            nonlocal response_id, usage, finish_reason, pending_content, pending_reasoning, saw_done, raw_reasoning_chars
            data = data.strip()
            if not data:
                return False
            if data == "[DONE]":
                saw_done = True
                return True
            try:
                chunk = json.loads(data)
            except json.JSONDecodeError:
                return False
            response_id = response_id or chunk.get("id")
            if chunk.get("usage"):
                usage = chunk["usage"]
            choices = chunk.get("choices") or []
            if choices:
                choice = choices[0]
                finish_reason = choice.get("finish_reason") or finish_reason
                delta = choice.get("delta") or {}
                if delta.get("reasoning_content"):
                    raw_reasoning = str(delta["reasoning_content"])
                    raw_reasoning_chars += len(raw_reasoning)
                    reasoning_parts.append(raw_reasoning)
                    pending_reasoning += raw_reasoning
                if delta.get("content"):
                    content_parts.append(str(delta["content"]))
                    pending_content += str(delta["content"])
                for tool_call in delta.get("tool_calls") or []:
                    if not isinstance(tool_call, dict):
                        continue
                    index = int(tool_call.get("index", 0) or 0)
                    part = tool_call_parts.setdefault(
                        index,
                        {"index": index, "id": "", "type": "function", "function": {"name": "", "arguments": ""}},
                    )
                    if tool_call.get("id"):
                        part["id"] = tool_call.get("id")
                    if tool_call.get("type"):
                        part["type"] = tool_call.get("type")
                    function = tool_call.get("function") or {}
                    if function.get("name"):
                        part["function"]["name"] += str(function.get("name"))
                    if function.get("arguments"):
                        part["function"]["arguments"] += str(function.get("arguments"))
            return False

        try:
            for raw_line in response:
                line = raw_line.decode("utf-8", errors="replace").strip()
                if not line:
                    if pending_sse_data and _process_sse_data(pending_sse_data):
                        break
                    pending_sse_data = ""
                elif line.startswith("data:"):
                    if pending_sse_data and _process_sse_data(pending_sse_data):
                        break
                    pending_sse_data = line[5:].strip()
                elif pending_sse_data:
                    pending_sse_data += "\n" + line
                now = time.time()
                if now - last_delta_emit >= 0.3 and (pending_content or pending_reasoning):
                    _flush_pending()
                if now - last_progress >= 15:
                    print(
                        f"[llm] stream: {sum(len(p) for p in content_parts)} content, "
                        f"{raw_reasoning_chars} reasoning chars",
                        flush=True,
                    )
                    last_progress = now
        except Exception as exc:
            stream_error = f"stream interrupted mid-response: {exc}"
            print(f"[llm] {stream_error}", flush=True)

        if pending_sse_data and not saw_done:
            _process_sse_data(pending_sse_data)
        _flush_pending()
        status = "done" if saw_done else "incomplete"
        print(
            f"[llm] stream {status}: {sum(len(p) for p in content_parts)} content, "
            f"{raw_reasoning_chars} reasoning chars, "
            f"finish_reason={finish_reason or '-'}",
            flush=True,
        )
        message: dict[str, Any] = {
            "role": "assistant",
            "content": "".join(content_parts),
            "reasoning_content": "".join(reasoning_parts) if reasoning_parts else None,
        }
        if tool_call_parts:
            message["tool_calls"] = [tool_call_parts[index] for index in sorted(tool_call_parts)]
        return {
            "id": response_id,
            "object": "chat.completion",
            "_stream_complete": saw_done,
            "_stream_error": stream_error,
            "choices": [
                {
                    "index": 0,
                    "message": message,
                    "finish_reason": finish_reason or ("stop" if saw_done else None),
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
            "attempt": attempt,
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


def _chat_completion_request(base_url: str, api_key: str, payload: dict[str, Any]) -> urllib.request.Request:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return urllib.request.Request(
        url=f"{base_url}/chat/completions",
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )


def _stream_continuation_reason(raw: dict[str, Any]) -> str:
    if raw.get("_stream_complete") is False:
        finish_reason = _finish_reason(raw) or "-"
        error = raw.get("_stream_error") or "missing data: [DONE]"
        return f"流式响应未完整结束：{error}; finish_reason={finish_reason}"
    if _finish_reason(raw) == "length":
        return "模型达到输出长度上限：finish_reason=length"
    return ""


def _continuation_payload(original_payload: dict[str, Any], raw: dict[str, Any], base_url: str) -> dict[str, Any] | None:
    content = _extract_content(raw)
    reasoning_content = _extract_reasoning_content(raw)
    if not content and not reasoning_content:
        return dict(original_payload)

    payload = dict(original_payload)
    messages = list(original_payload.get("messages") or [])
    assistant_message: dict[str, Any] = {"role": "assistant", "content": content}
    if _supports_kimi_partial_mode(base_url):
        assistant_message["partial"] = True
    if reasoning_content:
        assistant_message["reasoning_content"] = reasoning_content
    messages.append(assistant_message)
    if not _supports_kimi_partial_mode(base_url):
        messages.append(
            {
                "role": "user",
                "content": (
                    "上一条 assistant 回复因为达到输出长度上限而中断。"
                    "请从上一条 assistant 内容的末尾继续输出，不要重复已经输出的内容，"
                    "并保持相同的格式。"
                ),
            }
        )
    payload["messages"] = messages
    # Kimi Partial Mode continues from the assistant prefix. JSON mode is only
    # needed for the first response and can make continuation requests brittle.
    # Other OpenAI-compatible providers use a normal follow-up user message.
    payload.pop("response_format", None)
    payload["stream"] = bool(original_payload.get("stream"))
    return payload


def _supports_kimi_partial_mode(base_url: str) -> bool:
    normalized = base_url.lower()
    return "moonshot" in normalized or "kimi" in normalized


def _emit_stream_retry_event(
    on_stream_delta: Callable[[dict[str, Any]], None] | None,
    attempt: int,
    max_attempts: int,
    reason: str,
    raw: dict[str, Any] | None,
) -> None:
    if not on_stream_delta:
        return
    on_stream_delta(
        {
            "stream_event": "retry",
            "attempt": attempt,
            "max_attempts": max_attempts,
            "reason": reason,
            "prefix_content_chars": len(_extract_content(raw or {})),
            "prefix_reasoning_chars": len(_extract_reasoning_content(raw or {})),
        }
    )


def _retry_delay_seconds(attempt: int) -> float:
    return min(3.0, 0.5 * attempt)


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


def _extract_reasoning_content(raw: dict[str, Any]) -> str:
    choices = raw.get("choices") or []
    if not choices:
        return ""
    message = choices[0].get("message") or {}
    value = message.get("reasoning_content")
    return str(value) if value else ""


def _finish_reason(raw: dict[str, Any]) -> str:
    choices = raw.get("choices") or []
    if not choices:
        return ""
    value = choices[0].get("finish_reason")
    return str(value) if value else ""


def _combine_chat_responses(prefix: dict[str, Any], suffix: dict[str, Any]) -> dict[str, Any]:
    prefix_content = _extract_content(prefix)
    suffix_content = _extract_content(suffix)
    prefix_reasoning = _extract_reasoning_content(prefix)
    suffix_reasoning = _extract_reasoning_content(suffix)

    suffix_choices = suffix.get("choices") or []
    suffix_choice = dict(suffix_choices[0]) if suffix_choices else {"index": 0}
    suffix_message = dict(suffix_choice.get("message") or {})
    suffix_message["role"] = suffix_message.get("role") or "assistant"
    suffix_message["content"] = prefix_content + suffix_content
    if prefix_reasoning or suffix_reasoning:
        suffix_message["reasoning_content"] = prefix_reasoning + suffix_reasoning
    suffix_choice["message"] = suffix_message

    combined = dict(suffix)
    combined["id"] = suffix.get("id") or prefix.get("id")
    combined["choices"] = [suffix_choice]
    combined["_stream_resume_prefix_chars"] = len(prefix_content)
    return combined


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
    partial_mode = bool(messages and isinstance(messages[-1], dict) and messages[-1].get("partial"))
    return {
        "message_count": len(messages),
        "response_format": payload.get("response_format"),
        "thinking": payload.get("thinking"),
        "reasoning_effort": payload.get("reasoning_effort"),
        "stream": payload.get("stream", False),
        "partial_mode": partial_mode,
        "max_completion_tokens": payload.get("max_completion_tokens"),
        "max_tokens": payload.get("max_tokens"),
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
        "stream_complete": raw.get("_stream_complete"),
        "stream_error": raw.get("_stream_error"),
        "stream_resume_prefix_chars": raw.get("_stream_resume_prefix_chars"),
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
