"""Provider media capability helpers for library attachments."""

from __future__ import annotations

from typing import Any

_SPEC_MEDIA_MIME_MAP: dict[str, tuple[str, ...]] = {
    "openai": ("image/*",),
    "openrouter": ("image/*",),
    "deepseek": ("image/*",),
    "gemini": ("image/*",),
    "siliconflow": ("image/*",),
}

_API_BASE_MEDIA_HINTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("api.openai.com", ("image/*",)),
    ("openrouter.ai", ("image/*",)),
    ("api.deepseek.com", ("image/*",)),
    ("generativelanguage.googleapis.com", ("image/*",)),
    ("siliconflow.cn", ("image/*",)),
)


def provider_supported_media_mimes(provider: Any) -> tuple[str, ...]:
    """Return MIME patterns declared by the active provider."""
    direct = getattr(provider, "supported_media_mimes", None)
    if isinstance(direct, (list, tuple)):
        return tuple(str(item) for item in direct)
    spec = getattr(provider, "_spec", None)
    spec_name = getattr(spec, "name", None)
    if isinstance(spec_name, str):
        configured = _SPEC_MEDIA_MIME_MAP.get(spec_name)
        if configured:
            return configured
    configured = getattr(spec, "supported_media_mimes", None)
    if isinstance(configured, (list, tuple)):
        return tuple(str(item) for item in configured)
    api_base = getattr(provider, "api_base", None) or getattr(provider, "_effective_base", None)
    if isinstance(api_base, str):
        lowered = api_base.lower()
        for marker, mimes in _API_BASE_MEDIA_HINTS:
            if marker in lowered:
                return mimes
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
