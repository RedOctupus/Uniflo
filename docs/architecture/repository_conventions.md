# Repository Conventions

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
