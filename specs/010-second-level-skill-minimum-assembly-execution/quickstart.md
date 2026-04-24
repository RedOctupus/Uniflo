# Quickstart: Second-level Skill Minimum Assembly / Execution

## Automated Validation

```bash
.venv/bin/pytest tests/skill_library/test_second_level_skill.py -q
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py tests/skill_library/test_creation_framework.py -q
.venv/bin/python -c "import modules.orchestration.runtime.tools.skill_registry; import apps.api.main; import modules.data_ingest.skill_registry.second_level_service"
```

Observed on 2026-04-24:

- `tests/skill_library/test_second_level_skill.py`: `6 passed`
- `tests/skill_library/test_skill_acquisition.py tests/skill_library/test_creation_framework.py`: `21 passed`
- import/startup check: `imports-ok`

## Real Scenario

Use an existing runnable weather/forecast first-level skill. The deterministic test suite creates one under a temporary skill library; in a local repository run, any active `weather/forecast` first-level skill under `skills/user` is valid.

1. Assemble a second-level skill:

```python
from modules.data_ingest.public_api import assemble_second_level_skill

result = await assemble_second_level_skill({
    "name": "天气查询二级 skill",
    "description": "Use one first-level weather forecast skill through a second-level object.",
    "user_goal": "查询指定城市未来几天天气",
    "intent": "weather_forecast",
    "first_level_skill_ids": ["weather_forecast_controlled-weather-forecast-skill"],
    "input_contract": {"required": ["query"]},
    "output_contract": {"schema": "DataResult@v1"},
    "created_by": "quickstart",
})
```

Expected:

- `status == "assembled"`
- `definition.second_level_skill_id` starts with `sls_`
- `skills/second_level/<id>/definition.json` exists
- definition contains exactly one first-level skill ref

2. Execute the second-level skill:

```python
from modules.data_ingest.public_api import execute_second_level_skill

execution = await execute_second_level_skill({
    "second_level_skill_id": result.definition.second_level_skill_id,
    "inputs": {"query": "Shanghai weather forecast"},
    "user_id": "quickstart",
})
```

Expected:

- `status == "completed"`
- `run_id` is populated
- `first_level_skill_id` matches the assembled first-level ref
- `artifact_refs` contains one result artifact
- `audit_relation_refs` includes used first-level, used second-level, and produced artifact relations

3. Query audit evidence:

```python
from modules.audit_trace.store.run_store import run_store

artifacts = run_store.list_artifact_refs(execution.run_id)
relations = run_store.list_audit_relation_refs(execution.run_id)
```

Expected:

- at least one artifact has `artifact_type == "result"`
- relations include `uses_skill` and `produced_artifact`

The automated scenario in `tests/skill_library/test_second_level_skill.py` verifies the same real object properties with a local runnable weather first-level skill, a persisted second-level definition, actual first-level engine invocation, and queryable artifact/audit refs.

## Boundary Checks

- Multiple `first_level_skill_ids` must fail.
- Missing required input keys must fail before first-level execution.
- No quickstart step performs second-level retrieval, Market search, Scheduler setup, or multi-skill orchestration.
