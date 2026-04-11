# Repository Conventions

## Global Term Constraints

Before applying any repository rule, first follow:

- [global_term_constraints.md](../local/architecture/global_term_constraints.md)

In particular:

- the formal concept for Uniflo's core composite capability is `二级 Skill`
- `workflow` remains only as a historical compatibility name and must not be used as a new formal product term

## Canonical Runtime Paths

- Python virtualenv: `.venv/`
- API entrypoint: `apps/api/main.py`
- Agent CLI: `apps/agent_cli/main.py`
- Workflow CLI: `apps/workflow_cli/main.py`
- Config: `config/`
- Tests: `tests/`

## Where New Code Goes

- Business implementation: `modules/`
- Shared contracts and utilities: `shared/`
- Skill assets: `skills/`
- Standalone scripts: `scripts/`

Special rule:

- Platform-specific data access, crawler, scraper, API client, connector, adapter:
  - put the real implementation in `modules/data_ingest`
  - if `orchestration` needs a tool-shaped entry, keep it as a thin adapter only
  - do not put new platform implementation back into `modules/orchestration/runtime/tools`

## Directories That Are Not Primary Implementation Layers

- `frontend/`
  Compatibility shell only
- `integrations/`
  Protocol adapters and external wrappers only
- `legacy/`
  Frozen compatibility code
- `workspace/`
  Runtime artifacts only
- `logs/`
  Runtime logs only

## Default Rule

If a new feature belongs to one of the 5 core modules, implement it in `modules/` rather than in `apps/`, `frontend/`, `integrations/`, or `legacy/`.

## Compatibility Shells

Compatibility shells are allowed only when all of the following are true:

- an old import path must remain temporarily usable
- the real implementation has already been moved to the correct module
- the shell contains no business logic and only re-exports or forwards
- the shell is documented as transitional

Current accepted example:

- `modules/orchestration/runtime/tools/xhs_mediacrawler_tool.py`
  - compatibility shell only
  - real implementation lives in `modules/data_ingest/tools/xhs_mediacrawler.py`
