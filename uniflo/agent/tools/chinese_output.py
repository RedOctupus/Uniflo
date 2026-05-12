"""Helpers for Chinese-safe text files: sanitization, punctuation in CJK context, encoding defaults."""

from __future__ import annotations

import hashlib
import re
import sys
import unicodedata
from typing import Literal

# Regions skipped by punctuation normalization (fenced code, inline code, URLs).
_PROTECTED = re.compile(
    r"(```[\w]*\r?\n[\s\S]*?```|`[^`\r\n]+`|https?://[^\s\]>)\]}，。]+)",
    re.MULTILINE,
)

# ASCII punctuation -> fullwidth when in Chinese context.
_PUNCT_MAP = {
    ",": "\uff0c",
    "?": "\uff1f",
    "!": "\uff01",
    ":": "\uff1a",
    ";": "\uff1b",
    "(": "\uff08",
    ")": "\uff09",
    "[": "\u3010",
    "]": "\u3011",
}


def _is_cjk(ch: str) -> bool:
    if len(ch) != 1:
        return False
    o = ord(ch)
    return (
        0x3040 <= o <= 0x30FF
        or 0x3400 <= o <= 0x4DBF
        or 0x4E00 <= o <= 0x9FFF
        or 0xF900 <= o <= 0xFAFF
    )


def _cjk_context(s: str, i: int) -> bool:
    prev = s[i - 1] if i > 0 else ""
    nxt = s[i + 1] if i + 1 < len(s) else ""
    return _is_cjk(prev) or _is_cjk(nxt)


def _should_keep_ascii_period(s: str, i: int) -> bool:
    prev = s[i - 1] if i > 0 else ""
    nxt = s[i + 1] if i + 1 < len(s) else ""
    return prev.isdigit() and nxt.isdigit()


def sanitize_text(s: str) -> str:
    """Remove control/format/surrogate chars; keep \\n \\r \\t; strip NUL."""
    out: list[str] = []
    for ch in s:
        if ch == "\x00":
            continue
        cat = unicodedata.category(ch)
        if ch in "\n\r\t":
            out.append(ch)
            continue
        if cat == "Cc" or cat == "Cf" or cat == "Cs":
            continue
        out.append(ch)
    return "".join(out)


def _normalize_plain_segment(s: str) -> str:
    out: list[str] = []
    for i, ch in enumerate(s):
        if ch == "." and not _should_keep_ascii_period(s, i) and _cjk_context(s, i):
            out.append("\u3002")
            continue
        if ch in _PUNCT_MAP and _cjk_context(s, i):
            out.append(_PUNCT_MAP[ch])
            continue
        out.append(ch)
    return "".join(out)


def normalize_punctuation_for_chinese(text: str) -> str:
    """Apply CJK-context punctuation mapping outside code fences, inline code, and URLs."""
    parts: list[str] = []
    last = 0
    for m in _PROTECTED.finditer(text):
        parts.append(_normalize_plain_segment(text[last : m.start()]))
        parts.append(m.group(0))
        last = m.end()
    parts.append(_normalize_plain_segment(text[last:]))
    return "".join(parts)


EncodingChoice = Literal["auto", "utf-8", "utf-8-bom"]


def resolve_text_encoding(choice: EncodingChoice) -> str:
    """Return Python codec name for disk write."""
    if choice == "utf-8":
        return "utf-8"
    if choice == "utf-8-bom":
        return "utf-8-sig"
    return "utf-8-sig" if sys.platform == "win32" else "utf-8"


def encoding_label(codec: str) -> str:
    if codec == "utf-8-sig":
        return "UTF-8 with BOM"
    return "UTF-8"


def utf8_strict_ok(text: str) -> tuple[bool, str]:
    try:
        text.encode("utf-8", errors="strict")
        return True, ""
    except UnicodeEncodeError as e:
        return False, str(e)


def prepare_content_for_write(
    raw: str,
    *,
    apply_punctuation: bool,
) -> tuple[str, bool]:
    """Sanitize, optionally punctuate; replace unencodable chars with �. Returns (text, replaced)."""
    s = sanitize_text(raw)
    if apply_punctuation:
        s = normalize_punctuation_for_chinese(s)
    ok, _ = utf8_strict_ok(s)
    if ok:
        return s, False
    replaced = s.encode("utf-8", errors="replace").decode("utf-8")
    return replaced, True


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify_bytes_match_disk(path: str, expected: bytes) -> bool:
    from pathlib import Path

    return Path(path).read_bytes() == expected
