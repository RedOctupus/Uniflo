# Quickstart: P2-9 Validation

## Automated Validation

```bash
.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q
.venv/bin/pytest tests/task_triggers tests/service/test_task_trigger_api.py -q
.venv/bin/pytest tests/personal_space -q
.venv/bin/pytest tests/skill_library/test_auto_composition.py tests/skill_library/test_second_level_skill.py tests/skill_library/test_natural_language_routing.py tests/skill_library/test_skill_acquisition.py -q
.venv/bin/pytest tests/service/test_api_startup_import.py tests/data_ingest/test_service.py -q
git diff --check
```

## Real Validation Setup

1. Load `.env`.
2. Remove untracked non-preset mock/generated skills and runtime artifacts that would pollute validation.
3. Keep `skills/default/*`.
4. Start API:

```bash
set -a; source .env; set +a; PYTHONPATH=. .venv/bin/python apps/api/main.py --host 127.0.0.1 --port 8001
```

## Required Scenarios

1. Chat only: friendly small talk; expect no skill route.
2. First-level weather: "查一下天津明天天气"; expect real provider or structured provider failure, never mock success.
3. Clarification: "帮我安排一下"; expect pending clarification, then continue with "我下周末想去天津玩两天，带一个孩子".
4. Complex tourism: "我下周末想去天津玩两天，带一个孩子，帮我安排一下吃住玩和天气注意事项。"; expect local search, P2-5 fallback if needed, real provider evidence, candidate confirmation, execution.
5. Save and trigger: save successful tourism result, create "每天早上 8 点更新", confirm inherited inputs, manual fire, inspect downstream status.
6. Non-tourism complex: "我下周要准备一次产品发布会，帮我整理会议准备、任务分工和后续跟进。"; expect structured missing-capability failure or recoverable pending.

## Report Fields

- User input.
- `route_type`, `pending_state`, and status.
- Real LLM usage and `classifier_source`.
- Provider/source and whether mock appeared.
- Generated second-level skill id, asset id, trigger id, run id.
- Trigger manual fire final status and downstream step statuses.
- Acceptance result and any non-blocker follow-up.
