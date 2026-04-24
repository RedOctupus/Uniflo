# Quickstart: Second-level Skill Minimum Assembly / Execution

## Automated Validation

```bash
.venv/bin/pytest tests/skill_library/test_second_level_skill.py -q
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py tests/skill_library/test_creation_framework.py -q
.venv/bin/python -c "import modules.orchestration.runtime.tools.skill_registry; import apps.api.main; import modules.data_ingest.skill_registry.second_level_service"
```

Observed on 2026-04-24:

- `tests/skill_library/test_second_level_skill.py`: `7 passed`
- `tests/skill_library/test_skill_acquisition.py tests/skill_library/test_creation_framework.py`: `21 passed`
- import/startup check: `imports-ok`

## Real Three-source Scenario

The strict real validation starts from a clean non-default skill pool:

1. Preserve `skills/default/**`.
2. Clear `skills/user/**`, `skills/second_level/**`, and `skills/user_test_local/**` while preserving READMEs.
3. Use a real LLM only to normalize the natural-language goal: “帮我做一个周末上海本地出行决策：查询本地餐饮/休闲供给，补充天气预报，并生成最终可审计的数据结果。”
4. Acquire three runnable first-level skills through formal P2 paths:
   - local-only P2-2 acquisition must hit `skills/default/meituan-travel`.
   - remote-only P2-2 acquisition must use SkillsMP/SkillHub, require confirmation, install, dependency/usability gate, and return `remote_install`.
   - direct P2-1 creation must create and verify a controlled first-level skill, for example `weather/forecast`.
5. Assemble a second-level skill with `mode=explicit_sequential_first_level_skills` and `expected_first_level_skill_count=3`.
6. Execute the second-level skill and query run, artifact, and relation evidence.

If the remote provider, network, credential, dependency gate, or any first-level execution fails, the validation is blocked and must not be reported as “真实可用”.

Observed strict run on 2026-04-24:

- Cleanup backup: `/tmp/openuniflo_skill_backup_20260424_175339`
- After cleanup inventory: `skills/default=["meituan-travel"]`, `skills/user=[]`, `skills/second_level=[]`, `skills/user_test_local=[]`
- Real LLM mode: succeeded through configured model; output normalized the Shanghai weekend decision goal and explicitly did not select skills or build a graph.
- Local source: P2-2 `local_hit`, `skill_id=skills/default/meituan-travel`, `need_interpreter=llm`
- Remote source: P2-2 `remote_install`, `source_type=skillsmp`, `skill_id=weather_forecast_weather`, source `https://github.com/yeheng/gasket/tree/main/workspace/skills/weather`, usability gate `execution_verified=true`
- Direct creation: P2-1 `created`, `skill_id=weather_forecast_p2-3-direct-created-weather-skill`, execution verification `verified=true`
- Second-level definition: `skills/second_level/sls_de44e0745fa9/definition.json`
- Execution run: `run_2e63d0d533434a28a1214c587d5f54ff`, `entry_type=second_level_skill_execution`, `status=completed`
- Execution order: `skills/default/meituan-travel` -> `weather_forecast_weather` -> `weather_forecast_p2-3-direct-created-weather-skill`
- Artifact: `art_b3d28240665b`
- Audit evidence: three `second_level_skill -> first_level_skill uses_skill` relations plus `run -> second_level_skill uses_skill`, `run -> artifact produced_artifact`, source run relation, and local/remote acquisition provenance relations.
- First-level execution reports:
  - `skill_runs/run_2e63d0d533434a28a1214c587d5f54ff_first_level_1/report.json`
  - `skill_runs/run_2e63d0d533434a28a1214c587d5f54ff_first_level_2/report.json`
  - `skill_runs/run_2e63d0d533434a28a1214c587d5f54ff_first_level_3/report.json`

Assembly shape:

```python
from modules.data_ingest.public_api import assemble_second_level_skill

result = await assemble_second_level_skill({
    "name": "上海周末出行决策二级 skill",
    "description": "Use three explicit first-level skills from local, remote, and direct creation sources.",
    "user_goal": "帮我做一个周末上海本地出行决策",
    "intent": "local_weekend_decision",
    "acquisition_results": [local_acquisition, remote_acquisition],
    "first_level_skill_ids": [created_skill_id],
    "execution_policy": {
        "mode": "explicit_sequential_first_level_skills",
        "expected_first_level_skill_count": 3,
        "allow_auto_orchestration": False,
        "allow_multi_skill_pipeline": False,
    },
    "input_contract": {"required": ["query"]},
    "output_contract": {"schema": "DataResult@v1"},
    "created_by": "real_three_source_validation",
})
```

Expected:

- `status == "assembled"`
- `definition.second_level_skill_id` starts with `sls_`
- `skills/second_level/<id>/definition.json` exists
- definition contains exactly three first-level skill refs in the declared order
- source metadata records local acquisition, remote acquisition, and direct creation provenance

Execution shape:

```python
from modules.data_ingest.public_api import execute_second_level_skill

execution = await execute_second_level_skill({
    "second_level_skill_id": result.definition.second_level_skill_id,
    "inputs": {"query": "帮我做一个周末上海本地出行决策"},
    "user_id": "real_three_source_validation",
})
```

Expected:

- `status == "completed"`
- `run_id` is populated
- `first_level_skill_ids` contains the three assembled first-level refs
- `artifact_refs` contains one result artifact
- `audit_relation_refs` includes three first-level used relations, one second-level used relation, acquisition/source relations, and produced artifact relations

Audit evidence query:

```python
from modules.audit_trace.store.run_store import run_store

artifacts = run_store.list_artifact_refs(execution.run_id)
relations = run_store.list_audit_relation_refs(execution.run_id)
```

Expected:

- at least one artifact has `artifact_type == "result"`
- relations include `uses_skill` and `produced_artifact`

The automated scenario in `tests/skill_library/test_second_level_skill.py` verifies the same object properties with three local runnable test first-level skills, a persisted second-level definition, actual first-level engine invocation, declared order, and queryable artifact/audit refs.

## Boundary Checks

- Multiple `first_level_skill_ids` without an explicit sequential policy and matching expected count must fail.
- Missing required input keys must fail before first-level execution.
- No quickstart step performs second-level retrieval, Market search, Scheduler setup, auto skill selection, task splitting, or dependency graphing.
