"""Build ``AppItem`` rows from workspace assets, skills, second-level dirs, and MCP config."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from uniflo.agent.skills import SkillsLoader
from uniflo.assets.store import AssetStore
from uniflo.assets.types import AssetRecord
from uniflo.catalog.models import AppItem, AppItemKind
from uniflo.config.schema import Config, MCPServerConfig


_STRIP_FM = re.compile(r"^---\s*\r?\n(.*?)\r?\n---\s*\r?\n?", re.DOTALL)

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None  # type: ignore[assignment]


def _uniflo_payload_from_frontmatter(meta: dict[str, Any] | None) -> dict[str, Any]:
    if not meta:
        return {}
    raw = meta.get("metadata")
    if isinstance(raw, dict):
        inner = raw.get("uniflo") or raw.get("openclaw")
        return inner if isinstance(inner, dict) else {}
    if isinstance(raw, str):
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return {}
        if isinstance(data, dict):
            inner = data.get("uniflo") or data.get("openclaw")
            return inner if isinstance(inner, dict) else {}
    return {}


def _parse_skill_frontmatter(skill_md: Path) -> dict[str, Any] | None:
    try:
        text = skill_md.read_text(encoding="utf-8")
    except OSError:
        return None
    if not text.startswith("---") or yaml is None:
        return None
    m = _STRIP_FM.match(text)
    if not m:
        return None
    try:
        parsed = yaml.safe_load(m.group(1))
    except yaml.YAMLError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _mcp_public_provenance(name: str, cfg: MCPServerConfig) -> dict[str, Any]:
    """Expose transport shape without secrets (no headers values, no env values)."""
    transport = cfg.type
    if transport is None:
        transport = "stdio" if (cfg.command or "").strip() else ("sse" if cfg.url else "auto")
    out: dict[str, Any] = {
        "server_name": name,
        "transport": transport,
        "has_command": bool((cfg.command or "").strip()),
        "has_remote_url": bool((cfg.url or "").strip()),
        "tool_timeout_s": cfg.tool_timeout,
        "enabled_tools": list(cfg.enabled_tools) if cfg.enabled_tools else ["*"],
    }
    if cfg.command:
        out["command_preview"] = (cfg.command.strip() + (" …" if len(cfg.command) > 64 else ""))[:64]
    if cfg.args:
        out["args_count"] = len(cfg.args)
    if cfg.url:
        # host only for UI grouping — full URL stays server-side
        from urllib.parse import urlparse

        try:
            p = urlparse(cfg.url)
            out["url_host"] = p.hostname or ""
        except Exception:
            out["url_host"] = ""
    return out


def asset_to_app_item(record: AssetRecord) -> AppItem:
    kind: AppItemKind = "asset_application" if record.type == "application" else "asset_file"
    return AppItem(
        id=f"asset:{record.id}",
        kind=kind,
        title=record.title or record.id,
        subtitle=record.type,
        description=record.description,
        path=record.path or None,
        source="asset_index",
        api_detail=f"/api/assets/{record.id}",
        provenance={
            "asset_id": record.id,
            "asset_type": record.type,
            "source_run_id": record.source_run_id,
            "source_trace_event_id": record.source_trace_event_id,
            "metadata": dict(record.metadata or {}),
            "created_at": record.created_at,
            "updated_at": record.updated_at,
        },
    )


def run_skill_metadata_to_app_item(meta: dict[str, Any], workspace: Path) -> AppItem | None:
    sid = str(meta.get("id") or "").strip()
    if not sid.startswith("sls_"):
        return None
    skill_dir = workspace / "skills" / "second_level" / sid
    rel_skill = (skill_dir / "SKILL.md").relative_to(workspace).as_posix()
    return AppItem(
        id=f"sls:{sid}",
        kind="second_level_run_skill",
        title=str(meta.get("name") or sid),
        subtitle="from_run",
        description=str(meta.get("description") or "") or None,
        path=rel_skill,
        source="second_level_run",
        api_detail=f"/api/second-level-skills/{sid}",
        provenance={
            "skill_id": sid,
            "source_run_id": meta.get("source_run_id"),
            "created_at": meta.get("created_at"),
            "storage": "metadata.json",
        },
    )


def discover_second_level_disk_items(workspace: Path, loader: SkillsLoader) -> list[AppItem]:
    """Classify ``skills/second_level/*`` dirs as run-skills vs workflow apps vs generic skills."""
    root = workspace / "skills" / "second_level"
    out: list[AppItem] = []
    if not root.is_dir():
        return out

    seen_slugs: set[str] = set()

    for meta_path in sorted(root.glob("*/metadata.json")):
        try:
            data = json.loads(meta_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict):
            continue
        item = run_skill_metadata_to_app_item(data, workspace)
        if item is not None:
            seen_slugs.add(str(data.get("id")))
            out.append(item)

    for skill_dir in sorted(root.iterdir()):
        if not skill_dir.is_dir():
            continue
        name = skill_dir.name
        if name in seen_slugs:
            continue
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.is_file():
            continue
        fm = _parse_skill_frontmatter(skill_md)
        uf = _uniflo_payload_from_frontmatter(fm)
        rel = skill_md.resolve().relative_to(workspace.resolve()).as_posix()
        desc = None
        title = name
        if fm:
            desc_any = fm.get("description")
            if isinstance(desc_any, str):
                desc = desc_any.strip() or None
            name_any = fm.get("name")
            if isinstance(name_any, str) and name_any.strip():
                title = name_any.strip()

        if uf.get("kind") == "workflow_app":
            out.append(
                AppItem(
                    id=f"workflow_app:{name}",
                    kind="workflow_app",
                    title=title,
                    subtitle="second_level_skill_md",
                    description=desc,
                    path=rel,
                    source="workspace:second_level",
                    api_detail=None,
                    provenance={
                        "slug": name,
                        "uniflo": dict(uf),
                        "skill_md_relative": rel,
                    },
                )
            )
        else:
            entry_path = str(skill_md)
            src = "workspace:second_level"
            try:
                for e in loader.list_skills(filter_unavailable=False):
                    if e.get("name") == name and "second_level" in str(e.get("source", "")):
                        src = str(e.get("source"))
                        entry_path = str(e.get("path", entry_path))
                        break
            except Exception:
                pass
            out.append(
                AppItem(
                    id=f"skill:{src.replace(':', '_')}:{name}",
                    kind="skill",
                    title=title,
                    subtitle=src,
                    description=desc,
                    path=entry_path,
                    source=src,
                    api_detail=None,
                    provenance={"skill_name": name, "uniflo": dict(uf), "skill_md_relative": rel},
                )
            )
    return out


def loader_skill_to_app_item(entry: dict[str, str], loader: SkillsLoader) -> AppItem:
    name = str(entry.get("name") or "")
    path = str(entry.get("path") or "")
    source = str(entry.get("source") or "unknown")
    meta = loader.get_skill_metadata(name) or {}
    uf = _uniflo_payload_from_frontmatter(meta)
    desc_raw = meta.get("description")
    desc = str(desc_raw).strip() if isinstance(desc_raw, str) else None
    if not desc:
        desc = None
    if source.startswith("workspace") and "second_level" in source:
        kind: AppItemKind = "workflow_app" if uf.get("kind") == "workflow_app" else "skill"
    else:
        kind = "skill"
    slug = name
    if kind == "workflow_app":
        item_id = f"workflow_app:{slug}"
    else:
        item_id = f"skill:{source.replace(':', '_')}:{name}"
    available_names = {e["name"] for e in loader.list_skills(filter_unavailable=True)}
    return AppItem(
        id=item_id,
        kind=kind,
        title=name,
        subtitle=source,
        description=desc if desc and desc != name else None,
        path=path or None,
        source=source,
        api_detail=None,
        provenance={
            "skill_name": name,
            "filter_unavailable_passes": name in available_names,
            "uniflo": dict(uf),
        },
    )


def mcp_to_app_item(name: str, cfg: MCPServerConfig) -> AppItem:
    prov = _mcp_public_provenance(name, cfg)
    transport = str(prov.get("transport") or "mcp")
    return AppItem(
        id=f"mcp:{name}",
        kind="mcp_server",
        title=name,
        subtitle=transport,
        description=f"MCP server ({transport})",
        path=None,
        source="config.tools.mcp_servers",
        api_detail=None,
        provenance=prov,
    )


def build_catalog(
    *,
    workspace: Path,
    asset_store: AssetStore,
    runtime_config: Config | None,
    kinds: set[str] | None = None,
    limit: int = 500,
) -> list[dict[str, Any]]:
    """Aggregate catalog rows. *kinds* filters by ``AppItem.kind``; None means all."""
    workspace = workspace.resolve()
    items: list[AppItem] = []
    want = kinds or {
        "asset_application",
        "asset_file",
        "skill",
        "workflow_app",
        "second_level_run_skill",
        "mcp_server",
    }

    if any(k.startswith("asset") for k in want):
        for record in asset_store.list():
            ai = asset_to_app_item(record)
            if ai.kind in want:
                items.append(ai)

    loader = SkillsLoader(workspace)
    if "skill" in want or "workflow_app" in want:
        try:
            for entry in loader.list_skills(filter_unavailable=False):
                src = str(entry.get("source") or "")
                if "second_level" in src:
                    continue
                ai = loader_skill_to_app_item(entry, loader)
                if ai.kind in want:
                    items.append(ai)
        except Exception:
            pass

    if "workflow_app" in want or "skill" in want or "second_level_run_skill" in want:
        for ai in discover_second_level_disk_items(workspace, loader):
            if ai.kind in want:
                items.append(ai)

    if "mcp_server" in want and runtime_config is not None:
        for name, cfg in (runtime_config.tools.mcp_servers or {}).items():
            if isinstance(cfg, MCPServerConfig):
                items.append(mcp_to_app_item(name, cfg))
            elif isinstance(cfg, dict):
                try:
                    items.append(mcp_to_app_item(name, MCPServerConfig.model_validate(cfg)))
                except Exception:
                    continue

    out = [x.to_dict() for x in items][: max(1, min(limit, 2000))]
    return out


def catalog_schema() -> dict[str, Any]:
    """Static JSON shape for frontends and issues (no workspace I/O)."""
    return {
        "version": 1,
        "app_item_fields": {
            "id": "Stable id: asset:<id> | skill:<source>_<name> | workflow_app:<slug> | sls:<id> | mcp:<name>",
            "kind": "asset_application | asset_file | skill | workflow_app | second_level_run_skill | mcp_server",
            "title": "Primary label",
            "subtitle": "Secondary label (source, transport, …)",
            "description": "Longer text when available",
            "path": "Workspace-relative or absolute SKILL.md / asset path when safe to expose",
            "source": "Logical origin (builtin, workspace:user, asset_index, …)",
            "api_detail": "Optional relative HTTP path for native detail fetch",
            "provenance": "Source-specific dict; see docs/CATALOG_APP_ITEM.md",
        },
        "kinds": list(
            {
                "asset_application",
                "asset_file",
                "skill",
                "workflow_app",
                "second_level_run_skill",
                "mcp_server",
            }
        ),
    }
