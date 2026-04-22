from __future__ import annotations

import json
from typing import Any, Callable


class StructuredOutputError(ValueError):
    def __init__(self, code: str, message: str = "") -> None:
        super().__init__(message or code)
        self.code = code


StructuredOutputNormalizer = Callable[[dict[str, Any]], dict[str, Any]]


def parse_json_object_text(
    raw_text: str,
    *,
    normalizer: StructuredOutputNormalizer | None = None,
) -> dict[str, Any]:
    if not raw_text or not raw_text.strip():
        raise StructuredOutputError("invalid_json", "empty model output")

    text = raw_text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 3:
            text = "\n".join(lines[1:-1]).strip()

    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise StructuredOutputError("invalid_json", "no JSON object")

    try:
        payload = json.loads(text[start : end + 1])
    except json.JSONDecodeError as exc:
        raise StructuredOutputError("invalid_json", "invalid JSON output") from exc

    if not isinstance(payload, dict):
        raise StructuredOutputError("invalid_shape", "JSON root must be an object")

    if normalizer is None:
        return payload
    normalized = normalizer(payload)
    if not isinstance(normalized, dict):
        raise StructuredOutputError("invalid_shape", "normalized JSON root must be an object")
    return normalized


__all__ = ["StructuredOutputError", "parse_json_object_text"]
