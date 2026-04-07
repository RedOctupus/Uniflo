# Repository Conventions

## Global Term Constraints

Before applying any repository rule, first follow:

- [global_term_constraints.md](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/docs/architecture/global_term_constraints.md)

In particular:

- the formal concept for OpenUniflo's core composite capability is `二级 Skill`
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
