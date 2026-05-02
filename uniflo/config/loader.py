"""Configuration loading utilities."""

import json
import os
import re
import tomllib
from pathlib import Path
from typing import Any

import pydantic
from loguru import logger
from pydantic import BaseModel

from uniflo.config.schema import Config
from uniflo.providers.registry import PROVIDERS

# Global variable to store current config path (for multi-instance support)
_current_config_path: Path | None = None


def set_config_path(path: Path) -> None:
    """Set the current config path (used to derive data directory)."""
    global _current_config_path
    _current_config_path = path


def get_config_path() -> Path:
    """Get the configuration file path."""
    if _current_config_path:
        return _current_config_path
    return Path.home() / ".uniflo" / "config.json"


def load_config(config_path: Path | None = None) -> Config:
    """
    Load configuration from file or create default.

    Args:
        config_path: Optional path to config file. Uses default if not provided.

    Returns:
        Loaded configuration object.
    """
    path = config_path or get_config_path()

    config = Config()
    if path.exists():
        try:
            data = _read_config_file(path)
            data = _migrate_config(data)
            config = Config.model_validate(data)
        except (
            json.JSONDecodeError,
            tomllib.TOMLDecodeError,
            ValueError,
            pydantic.ValidationError,
        ) as e:
            logger.warning(f"Failed to load config from {path}: {e}")
            logger.warning("Using default configuration.")

    _apply_ssrf_whitelist(config)
    return config


def _read_config_file(path: Path) -> dict[str, Any]:
    """Read a config file in JSON or TOML format."""
    if path.suffix.lower() == ".toml":
        with open(path, "rb") as f:
            data = tomllib.load(f)
    else:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError("Config root must be an object")
    return data


def _apply_ssrf_whitelist(config: Config) -> None:
    """Apply SSRF whitelist from config to the network security module."""
    from uniflo.security.network import configure_ssrf_whitelist

    configure_ssrf_whitelist(config.tools.ssrf_whitelist)


def save_config(config: Config, config_path: Path | None = None) -> None:
    """
    Save configuration to file.

    Args:
        config: Configuration to save.
        config_path: Optional path to save to. Uses default if not provided.
    """
    path = config_path or get_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    data = config.model_dump(mode="json", by_alias=True)

    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


_ENV_REF_PATTERN = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
_LEGACY_ENV_REF_PATTERN = re.compile(r"^env:([A-Za-z_][A-Za-z0-9_]*)$")


def resolve_config_env_vars(config: Config) -> Config:
    """Return *config* with ``${VAR}`` env-var references resolved.

    Walks in place so fields declared with ``exclude=True`` (e.g.
    ``DreamConfig.cron``) survive; returns the same instance when no
    references are present. Raises ``ValueError`` if a referenced
    variable is not set.
    """
    return _resolve_in_place(config)


def _resolve_in_place(obj: Any) -> Any:
    if isinstance(obj, str):
        legacy = _resolve_legacy_env_ref(obj)
        if legacy is not obj:
            return legacy
        new = _ENV_REF_PATTERN.sub(_env_replace, obj)
        return new if new != obj else obj
    if isinstance(obj, BaseModel):
        updates: dict[str, Any] = {}
        for name in type(obj).model_fields:
            old = getattr(obj, name)
            new = _resolve_in_place(old)
            if new is not old:
                updates[name] = new
        extras = obj.__pydantic_extra__
        new_extras: dict[str, Any] | None = None
        if extras:
            resolved = {k: _resolve_in_place(v) for k, v in extras.items()}
            if any(resolved[k] is not extras[k] for k in extras):
                new_extras = resolved
        if not updates and new_extras is None:
            return obj
        copy = obj.model_copy(update=updates) if updates else obj.model_copy()
        if new_extras is not None:
            copy.__pydantic_extra__ = new_extras
        return copy
    if isinstance(obj, dict):
        resolved = {k: _resolve_in_place(v) for k, v in obj.items()}
        return resolved if any(resolved[k] is not obj[k] for k in obj) else obj
    if isinstance(obj, list):
        resolved = [_resolve_in_place(v) for v in obj]
        return resolved if any(nv is not ov for nv, ov in zip(resolved, obj)) else obj
    return obj


def _resolve_env_vars(obj: object) -> object:
    """Recursively resolve ``${VAR}`` patterns in plain strings/dicts/lists."""
    if isinstance(obj, str):
        legacy = _resolve_legacy_env_ref(obj)
        if legacy is not obj:
            return legacy
        return _ENV_REF_PATTERN.sub(_env_replace, obj)
    if isinstance(obj, dict):
        return {k: _resolve_env_vars(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_resolve_env_vars(v) for v in obj]
    return obj


def _env_replace(match: re.Match[str]) -> str:
    name = match.group(1)
    value = os.environ.get(name)
    if value is None:
        raise ValueError(
            f"Environment variable '{name}' referenced in config is not set"
        )
    return value


def _resolve_legacy_env_ref(value: str) -> str:
    """Resolve legacy ``env:VAR`` config references."""
    match = _LEGACY_ENV_REF_PATTERN.fullmatch(value.strip())
    if not match:
        return value
    name = match.group(1)
    resolved = os.environ.get(name)
    if resolved is None:
        raise ValueError(
            f"Environment variable '{name}' referenced in config is not set"
        )
    return resolved


def _normalize_legacy_env_ref(value: Any) -> Any:
    """Convert legacy ``env:VAR`` references into ``${VAR}``."""
    if not isinstance(value, str):
        return value
    match = _LEGACY_ENV_REF_PATTERN.fullmatch(value.strip())
    if not match:
        return value
    return f"${{{match.group(1)}}}"


def _guess_legacy_provider_name(
    model: str | None,
    api_type: str | None,
    base_url: str | None,
) -> str:
    """Infer a current provider name from legacy `[llm]` config fields."""
    api_type_normalized = (api_type or "").strip().lower().replace("-", "_")
    if api_type_normalized in {"azure", "azure_openai"}:
        return "azure_openai"
    if api_type_normalized == "ollama":
        return "ollama"
    if api_type_normalized in {"aws", "bedrock"}:
        return "custom"

    probe = " ".join(filter(None, [model, base_url])).lower()
    base = (base_url or "").lower()

    for spec in PROVIDERS:
        if spec.detect_by_base_keyword and spec.detect_by_base_keyword in base:
            return spec.name
        if any(keyword in probe for keyword in spec.keywords):
            return spec.name
    return "custom"


def _migrate_legacy_llm_config(data: dict[str, Any]) -> None:
    """Translate legacy TOML `[llm]` config into the current runtime schema."""
    llm = data.get("llm")
    if not isinstance(llm, dict):
        return

    agents = data.setdefault("agents", {})
    if not isinstance(agents, dict):
        return
    defaults = agents.setdefault("defaults", {})
    if not isinstance(defaults, dict):
        return
    providers = data.setdefault("providers", {})
    if not isinstance(providers, dict):
        return

    model = llm.get("model")
    base_url = llm.get("base_url") or llm.get("api_base")
    api_key = llm.get("api_key")
    api_type = llm.get("api_type")
    provider_name = _guess_legacy_provider_name(
        str(model) if isinstance(model, str) else None,
        str(api_type) if isinstance(api_type, str) else None,
        str(base_url) if isinstance(base_url, str) else None,
    )

    if isinstance(model, str) and "model" not in defaults:
        defaults["model"] = model
    if "provider" not in defaults:
        defaults["provider"] = provider_name
    if isinstance(llm.get("max_tokens"), int) and "max_tokens" not in defaults:
        defaults["max_tokens"] = llm["max_tokens"]
    if isinstance(llm.get("temperature"), (int, float)) and "temperature" not in defaults:
        defaults["temperature"] = llm["temperature"]
    if isinstance(llm.get("reasoning_effort"), str) and "reasoning_effort" not in defaults:
        defaults["reasoning_effort"] = llm["reasoning_effort"]

    provider_cfg = providers.setdefault(provider_name, {})
    if not isinstance(provider_cfg, dict):
        return
    if api_key is not None and "api_key" not in provider_cfg and "apiKey" not in provider_cfg:
        provider_cfg["api_key"] = _normalize_legacy_env_ref(api_key)
    if isinstance(base_url, str) and "api_base" not in provider_cfg and "apiBase" not in provider_cfg:
        provider_cfg["api_base"] = base_url


def _migrate_config(data: dict) -> dict:
    """Migrate old config formats to current."""
    _migrate_legacy_llm_config(data)
    for legacy_key in ("llm", "browser", "search", "sandbox", "mcp", "runflow"):
        data.pop(legacy_key, None)
    # Move tools.exec.restrictToWorkspace → tools.restrictToWorkspace
    tools = data.get("tools", {})
    exec_cfg = tools.get("exec", {})
    if "restrictToWorkspace" in exec_cfg and "restrictToWorkspace" not in tools:
        tools["restrictToWorkspace"] = exec_cfg.pop("restrictToWorkspace")

    # Move tools.myEnabled / tools.mySet → tools.my.{enable, allowSet}.
    # The old flat keys shipped in the initial MyTool landing; wrapping them in a
    # sub-config keeps `web` / `exec` / `my` symmetric and gives room to grow.
    if "myEnabled" in tools or "mySet" in tools:
        my_cfg = tools.setdefault("my", {})
        if "myEnabled" in tools and "enable" not in my_cfg:
            my_cfg["enable"] = tools.pop("myEnabled")
        else:
            tools.pop("myEnabled", None)
        if "mySet" in tools and "allowSet" not in my_cfg:
            my_cfg["allowSet"] = tools.pop("mySet")
        else:
            tools.pop("mySet", None)

    return data
