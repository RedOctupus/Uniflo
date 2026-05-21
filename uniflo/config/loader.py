"""Configuration loading utilities."""

import json
import os
import re
from pathlib import Path
from typing import Any
try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python < 3.11 fallback
    import tomli as tomllib  # type: ignore[no-redef]

import pydantic
from loguru import logger
from pydantic import BaseModel
from pydantic.alias_generators import to_camel

from uniflo.config.schema import Config

# Global variable to store current config path (for multi-instance support)
_current_config_path: Path | None = None

_DBMS_ENV_PREFIX = "UNIFLO_DBMS__"
# Must stay plain strings (``off`` is a valid ``ui_auth_scope``, not boolean false).
_DBMS_ENV_STRING_FIELDS = frozenset({"ui_auth_scope", "chat_run_store", "database_url", "jwt_secret"})
_DBMS_ENV_BOOL_FIELDS = frozenset(
    {
        "enabled",
        "require_auth_for_chat",
        "allow_public_registration",
        "workspace_write_requires_admin",
        "audit_dbms_requests",
    }
)


def _dbms_env_override_dict() -> dict[str, Any]:
    """Parse ``UNIFLO_DBMS__*`` from the environment into a ``dbms`` dict (snake_case keys).

    Used so `.env` / shell exports override values from ``config.json`` for DBMS toggles
    (``Config.model_validate(json)`` alone does not re-read nested env vars).
    """
    out: dict[str, Any] = {}
    plen = len(_DBMS_ENV_PREFIX)
    for key, raw in os.environ.items():
        if not key.startswith(_DBMS_ENV_PREFIX):
            continue
        tail = key[plen:]
        if not tail:
            continue
        field = tail.lower()
        val = (raw or "").strip()
        if val == "":
            continue
        if field in _DBMS_ENV_STRING_FIELDS:
            out[field] = val
            continue
        low = val.lower()
        if field in _DBMS_ENV_BOOL_FIELDS:
            if low in ("true", "1", "yes", "on"):
                out[field] = True
            elif low in ("false", "0", "no", "off"):
                out[field] = False
            else:
                out[field] = val
            continue
        try:
            out[field] = int(val)
        except ValueError:
            try:
                out[field] = float(val)
            except ValueError:
                out[field] = val
    return out


def _merge_dbms_env_over_file(data: dict[str, Any]) -> dict[str, Any]:
    """Overlay ``UNIFLO_DBMS__*`` onto the ``dbms`` section of a config dict."""
    overrides = _dbms_env_override_dict()
    if not overrides:
        return data
    merged = dict(data)
    dbms = dict(merged.get("dbms") or {})
    for k in overrides:
        dbms.pop(k, None)
        dbms.pop(to_camel(k), None)
    for k, v in overrides.items():
        dbms[k] = v
    merged["dbms"] = dbms
    return merged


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
            data = _load_config_data(path)
            data = _migrate_config(data)
            data = _resolve_env_vars(data)
            data = _merge_dbms_env_over_file(data)
            config = Config.model_validate(data)
        except (json.JSONDecodeError, ValueError, pydantic.ValidationError, tomllib.TOMLDecodeError) as e:
            logger.warning(f"Failed to load config from {path}: {e}")
            logger.warning("Using default configuration.")

    # ``UNIFLO_DBMS__*`` must apply even when ``config.json`` is missing (repo-root ``.env`` only).
    try:
        overlay = _merge_dbms_env_over_file(config.model_dump(mode="json"))
        config = Config.model_validate(overlay)
    except pydantic.ValidationError as e:
        logger.warning("DBMS environment overlay invalid, keeping prior config: {}", e)

    _apply_ssrf_whitelist(config)
    return config


def _load_config_data(path: Path) -> dict[str, Any]:
    """Load JSON or TOML config data from *path*."""
    if path.suffix.lower() == ".toml":
        with open(path, "rb") as f:
            return tomllib.load(f)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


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
_ENV_VALUE_PATTERN = re.compile(r"^env:([A-Za-z_][A-Za-z0-9_]*)$")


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
        env_match = _ENV_VALUE_PATTERN.match(obj.strip())
        if env_match:
            return _env_replace(env_match)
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


def _migrate_config(data: dict) -> dict:
    """Migrate old config formats to current."""
    if "llm" in data:
        data = _migrate_legacy_llm_config(data)
    data.pop("mcp", None)
    data.pop("runflow", None)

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


def _migrate_legacy_llm_config(data: dict[str, Any]) -> dict[str, Any]:
    """Map legacy ``[llm]`` TOML config into the current agents/providers schema."""
    llm = data.get("llm")
    if not isinstance(llm, dict):
        return data

    migrated = dict(data)
    migrated.pop("llm", None)

    model = llm.get("model")
    if isinstance(model, str) and model.strip():
        agents = dict(migrated.get("agents") or {})
        defaults = dict(agents.get("defaults") or {})
        defaults.setdefault("model", model)
        if "max_tokens" in llm:
            defaults.setdefault("max_tokens", llm["max_tokens"])
        if "temperature" in llm:
            defaults.setdefault("temperature", llm["temperature"])
        agents["defaults"] = defaults
        migrated["agents"] = agents

    provider_name = _legacy_provider_name(llm)
    providers = dict(migrated.get("providers") or {})
    provider = dict(providers.get(provider_name) or {})
    if "api_key" in llm:
        provider.setdefault("api_key", llm["api_key"])
    if "base_url" in llm:
        provider.setdefault("api_base", llm["base_url"])
    if "api_base" in llm:
        provider.setdefault("api_base", llm["api_base"])
    providers[provider_name] = provider
    migrated["providers"] = providers

    return migrated


def _legacy_provider_name(llm: dict[str, Any]) -> str:
    model = str(llm.get("model") or "").lower()
    base = str(llm.get("base_url") or llm.get("api_base") or "").lower()
    if "deepseek" in model or "deepseek" in base:
        return "deepseek"
    if "anthropic" in model or "claude" in model or "anthropic" in base:
        return "anthropic"
    if "openrouter" in base:
        return "openrouter"
    if "ollama" in model or "11434" in base:
        return "ollama"
    if "openai" in model or "openai" in base:
        return "openai"
    return "custom"
