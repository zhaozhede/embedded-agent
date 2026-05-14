from __future__ import annotations

import json
import re
from typing import Any


_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)


def extract_json_object(text: str) -> dict[str, Any]:
    """Extract the first JSON object from a model response, with repair."""
    stripped = text.strip()

    for candidate in _candidates(stripped):
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass

    for candidate in _candidates(stripped):
        repaired = _repair_truncated_json(candidate)
        if repaired:
            try:
                return json.loads(repaired)
            except json.JSONDecodeError:
                pass

    raise ValueError("model response does not contain a valid JSON object")


def _candidates(text: str) -> list[str]:
    result: list[str] = []
    if text.startswith("{"):
        result.append(text)
    for match in _FENCE_RE.finditer(text):
        body = match.group(1).strip()
        if body.startswith("{"):
            result.append(body)
    if not result:
        start = text.find("{")
        if start >= 0:
            depth = 0
            in_string = False
            escape = False
            for index in range(start, len(text)):
                char = text[index]
                if in_string:
                    if escape:
                        escape = False
                    elif char == "\\":
                        escape = True
                    elif char == '"':
                        in_string = False
                    continue
                if char == '"':
                    in_string = True
                elif char == "{":
                    depth += 1
                elif char == "}":
                    depth -= 1
                    if depth == 0:
                        result.append(text[start : index + 1])
                        return result
            result.append(text[start:])
    return result


def _repair_truncated_json(text: str) -> str | None:
    """Attempt to close a truncated JSON string by appending minimal closing brackets/quotes."""
    if not text.strip().startswith("{"):
        return None

    # Find the error position by trying incremental loads
    best = _greedy_close(text)
    if best:
        return best
    return _safe_close(text)


def _greedy_close(text: str) -> str | None:
    """Remove trailing incomplete fragments until JSON becomes valid."""
    working = text.rstrip()
    while len(working) > 2:
        try:
            json.loads(working)
            return working
        except json.JSONDecodeError as exc:
            pos = exc.pos
            if pos <= 0 or pos >= len(working):
                return None
    return None


def _safe_close(text: str) -> str | None:
    """Add minimal closing quotes and braces to repair truncated JSON."""
    working = text.rstrip()
    # Try progressively adding closing constructs
    fixes = ["", '"}', '"}]', '"}]}']
    for comma in [",", ""]:
        fixes.append(f'{comma}"' + "}]}")

    # More targeted: close string + close arrays/objects
    depth = 0
    in_string = False
    escape = False
    open_arrays = 0
    for char in working:
        if in_string:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
        elif char == "[":
            open_arrays += 1
        elif char == "]":
            open_arrays -= 1

    closing = ""
    if in_string:
        closing += '"'
    while open_arrays > 0:
        closing += "]"
        open_arrays -= 1
    while depth > 0:
        closing += "}"
        depth -= 1

    if closing:
        try:
            json.loads(working + closing)
            return working + closing
        except json.JSONDecodeError:
            pass

    return None


def dumps_pretty(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
