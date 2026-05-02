"""Provider media capability helpers for library attachments."""

from __future__ import annotations

from typing import Any


def provider_supported_media_mimes(provider: Any) -> tuple[str, ...]:
    """Return MIME patterns declared by the active provider."""
    direct = getattr(provider, "supported_media_mimes", None)
    if isinstance(direct, (list, tuple)):
        return tuple(str(item) for item in direct)
    spec = getattr(provider, "_spec", None)
    configured = getattr(spec, "supported_media_mimes", None)
    if isinstance(configured, (list, tuple)):
        return tuple(str(item) for item in configured)
    return ()


def mime_matches(mime: str, patterns: tuple[str, ...]) -> bool:
    """Return whether a concrete MIME matches declared provider patterns."""
    mime = mime.lower()
    for pattern in patterns:
        p = pattern.lower()
        if p == mime or p == "*/*":
            return True
        if p.endswith("/*") and mime.startswith(p[:-1]):
            return True
    return False
