"""Normalize and shorten search snippets for prompt injection."""

from __future__ import annotations

import re

_MAX_SINGLE_SNIPPET = 420
_MAX_MERGED = 6000

_AD_PATTERNS = (
    r"点击查看[^。]*。?",
    r"更多详情[^。]*。?",
    r"本站声明[^。]*。?",
    r"免责声明[^。]*。?",
    r"Copyright\s*©?[^。\n]+",
    r"备案号[：:]\s*[\w\-]+",
)


def clean_search_content(raw_text: str) -> str:
    """Remove boilerplate, collapse whitespace, cap length."""
    if not raw_text or not raw_text.strip():
        return ""
    t = raw_text.strip()
    for p in _AD_PATTERNS:
        t = re.sub(p, "", t, flags=re.I)
    t = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", t)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    if len(t) > _MAX_MERGED:
        t = t[: _MAX_MERGED].rsplit(" ", 1)[0] + " …"
    return t.strip()


def truncate_snippet(text: str, limit: int = _MAX_SINGLE_SNIPPET) -> str:
    s = clean_search_content(text)
    if len(s) <= limit:
        return s
    return s[: limit - 1].rsplit(" ", 1)[0] + "…"
