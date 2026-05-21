"""Extract assistant text from LLMResponse for small JSON-only side calls."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from uniflo.providers.base import LLMResponse

__all__ = ("assistant_text_for_parse",)


def assistant_text_for_parse(resp: "LLMResponse") -> str:
    """Return non-empty assistant text for JSON parsing (content, then reasoning)."""
    content = (resp.content or "").strip()
    if content and not content.startswith("Error:"):
        return content
    rc = getattr(resp, "reasoning_content", None)
    if isinstance(rc, str) and rc.strip():
        return rc.strip()
    if content:
        return content
    return ""


def extract_json_array_blob(text: str) -> str:
    """Strip fences and pull the first balanced JSON array substring."""
    t = text.strip()
    if t.startswith("```"):
        t = re.sub(r"^```(?:json)?\s*", "", t, flags=re.IGNORECASE)
        if "```" in t:
            t = t.split("```", 1)[0]
        t = t.strip()
    start = t.find("[")
    if start < 0:
        return t
    depth = 0
    in_str = False
    esc = False
    for i, ch in enumerate(t[start:], start):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
            continue
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                return t[start : i + 1]
    return t[start:]
