# Personal Space Module

## Goal

Own local user personal reusable asset instances. P2-4 stores a user's saved reference to an executable P2-3 second-level skill so it can be found, managed, and executed again.

## Responsibilities

- Save validated second-level skill references as user-owned personal assets
- List, detail, update, disable, and delete personal assets by `user_id`
- Execute active personal assets by delegating to `modules.skill_lifecycle.public_api.execute_second_level_skill`
- Keep local personal asset storage separate from audit/workflow stores

## Not Responsibilities

- Skill registry, creation, acquisition, or second-level definition lifecycle
- Data source connector, adapter, or `DataResult` fetching
- Market publish/search/install
- Scheduler or background jobs
- Memory, recommendations, or self-learning
- Audit trace, run, or artifact ownership

## Public API

Use `modules.personal_space.public_api` for cross-module calls:

- `save_second_level_skill_asset`
- `list_second_level_skill_assets`
- `get_second_level_skill_asset`
- `update_second_level_skill_asset`
- `disable_second_level_skill_asset`
- `delete_second_level_skill_asset`
- `execute_second_level_skill_asset`

## Validation

```bash
.venv/bin/pytest tests/personal_space -q
.venv/bin/python -c "import modules.personal_space.public_api"
```

