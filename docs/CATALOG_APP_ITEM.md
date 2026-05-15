# Unified catalog (`AppItem`) — field mapping

This document is the **contract** for `GET /api/catalog/items` and `GET /api/catalog/schema`.  
Issue / UI work can reference this file and the JSON schema endpoint.

## `AppItem` (all kinds)

| Field | Type | Meaning |
|-------|------|---------|
| `id` | string | Stable id: `asset:…`, `skill:…`, `workflow_app:…`, `sls:…`, `mcp:…` |
| `kind` | string | One of: `asset_application`, `asset_file`, `skill`, `workflow_app`, `second_level_run_skill`, `mcp_server` |
| `title` | string | Primary label |
| `subtitle` | string \| null | Secondary label (asset type, skill `source`, MCP transport, …) |
| `description` | string \| null | Longer text when available |
| `path` | string \| null | Path to `SKILL.md` or asset path (workspace-relative where possible) |
| `source` | string \| null | Logical origin (`asset_index`, `builtin`, `workspace:user`, `config.tools.mcp_servers`, …) |
| `api_detail` | string \| null | Optional relative URL for native detail (`/api/assets/{id}`, `/api/second-level-skills/{id}`) |
| `provenance` | object | **Kind-specific** payload (see below). Safe for UI; no MCP secrets. |

---

## 1. Second-level **workflow 应用** (`kind: workflow_app`)

**On disk:** `<workspace>/skills/second_level/<slug>/SKILL.md`  
**Authoring:** `workflow.render_second_level_skill` + `write_file` (see `uniflo/agent/workflow.py`).

| AppItem field | Source |
|----------------|--------|
| `id` | `workflow_app:<slug>` (`slug` = directory name under `second_level/`) |
| `title` / `description` | YAML frontmatter `name` / `description` when present |
| `path` | Workspace-relative path to `SKILL.md` |
| `source` | `workspace:second_level` |
| `provenance.slug` | Directory name |
| `provenance.uniflo` | Parsed `metadata.uniflo` (expects `kind: workflow_app`, `level: 2`) |
| `provenance.skill_md_relative` | Same as `path` (posix) |

**Note:** Run-generated second-level skills (`sls_*`) use a **different** shape; see §4.

---

## 2. First-level **Skill** (`kind: skill`)

**Loader:** `SkillsLoader` — `skills/`, `skills/user/`, `skills/builtin/` (not `second_level/`; those are handled in §1 / §4).

| AppItem field | Source |
|----------------|--------|
| `id` | `skill:<source_with_underscores>:<skill_name>` |
| `title` | Skill directory name |
| `subtitle` | `source` (`builtin`, `workspace`, `workspace:user`, …) |
| `description` | Frontmatter `description` if set |
| `path` | Absolute path to `SKILL.md` from loader |
| `provenance.skill_name` | Directory name |
| `provenance.filter_unavailable_passes` | Whether skill passes `requires` checks |
| `provenance.uniflo` | Parsed `metadata.uniflo` block |

---

## 3. **MCP** (`kind: mcp_server`)

**Source:** `config.json` → `tools.mcp_servers.<name>` (`MCPServerConfig`).

| AppItem field | Source |
|----------------|--------|
| `id` | `mcp:<server_name>` |
| `title` | Config key (server name) |
| `subtitle` | Transport (`stdio`, `sse`, `streamableHttp`, …) |
| `provenance` | `server_name`, `transport`, `has_command`, `has_remote_url`, `url_host` (host only), `tool_timeout_s`, `enabled_tools`, optional `command_preview`, `args_count` |

**Excluded on purpose:** `headers`, `env`, full `url`, full command+args (no secrets in catalog).

---

## 4. **Run 二级技能** (`kind: second_level_run_skill`)

**Source:** `SecondLevelSkillService` layout — `<workspace>/skills/second_level/<sls_id>/metadata.json` + `SKILL.md`.

| AppItem field | Source |
|----------------|--------|
| `id` | `sls:<skill_id>` |
| `title` / `description` | `metadata.name` / `metadata.description` |
| `path` | Workspace-relative `skills/second_level/<id>/SKILL.md` |
| `api_detail` | `/api/second-level-skills/<id>` |
| `provenance.skill_id`, `source_run_id`, `created_at` | From `metadata.json` |

---

## 5. **资产索引** (`kind: asset_application` \| `asset_file`)

**Source:** `AssetRecord` in `<workspace>/assets/assets.json`.

| AppItem field | Source |
|----------------|--------|
| `id` | `asset:<record.id>` |
| `kind` | `asset_application` if `type == application` else `asset_file` |
| `title` / `description` / `path` | Same as record |
| `api_detail` | `/api/assets/<record.id>` |
| `provenance` | Full record metadata + ids + timestamps |

---

## HTTP (minimal “应用管理 / 市场” surface)

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/catalog/schema` | Static field / kind contract (JSON) |
| GET | `/api/catalog/items` | Unified list; `?kinds=a,b&limit=N` |

Existing detail APIs remain authoritative:

- `GET /api/assets`, `GET /api/assets/{id}`
- `GET /api/second-level-skills`, `GET /api/second-level-skills/{id}`

**ClawHub / 公共市场：**仍通过 CLI + `clawhub` 内置技能；不在本 catalog HTTP 内（避免把注册表绑进核心 API）。
