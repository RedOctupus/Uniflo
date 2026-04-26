# Quickstart: P2-5 Second-level Skill Automatic Composition And Save

## Automated Validation

```bash
.venv/bin/pytest tests/skill_library/test_auto_composition.py -q
.venv/bin/pytest tests/skill_library/test_creation_framework.py tests/skill_library/test_skill_acquisition.py tests/skill_library/test_skill_sources.py tests/skill_library/test_second_level_skill.py -q
.venv/bin/pytest tests/personal_space -q
.venv/bin/pytest tests/data_ingest/test_service.py tests/service/test_data_ingest_fetch_tool.py tests/service/test_api_startup_import.py -q
.venv/bin/python -c "import modules.skill_lifecycle.public_api; import modules.orchestration.runtime.tools.skill_registry; import apps.api.main"
```

## Local Closed-loop Scenario

1. Load `.env` and ensure the configured LLM can answer through the repository LLM path.
2. Submit a natural-language need that can be satisfied by an existing local first-level skill.
3. Confirm the result includes:
   - `status=completed`
   - an LLM-derived composition plan
   - `local_hit` in acquisition evidence
   - a persisted P2-3 second-level skill definition
   - completed P2-3 execution validation
   - `save_decision.status=saved`
   - a personal-space asset id
4. Verify personal-space list/detail returns the saved asset.
5. Execute the saved asset and verify it delegates to the referenced second-level skill.

## Remote Validation Scenario

1. Confirm environment variables are present without printing secrets:
   - `SKILLSMP_API_KEY`
   - `SKILLSMP_API_BASE`
   - `SKILLSMP_AUTH_SCHEME`
2. Trigger a need that requires remote first-level acquisition.
3. If sandbox/network/proxy blocks the request, rerun with elevated network permissions.
4. Record:
   - target base URL
   - auth scheme presence
   - failure stage
   - error category
   - escalation retry status
5. Do not mark remote validation as successful unless a real remote provider path succeeds.

## Failure Scenarios

- Missing/invalid LLM configuration returns `llm_unavailable` or `planning_failed`.
- Pending remote or dependency confirmation stops before assembly/save.
- P2-3 execution validation failure prevents personal-space save.
- Save failure returns `save_failed` with definition and validation evidence.

## Validation Evidence 2026-04-24

Automated validation:

- `tests/skill_library/test_auto_composition.py -q`: `8 passed`
- `tests/skill_library/test_creation_framework.py tests/skill_library/test_skill_acquisition.py tests/skill_library/test_skill_sources.py tests/skill_library/test_second_level_skill.py -q`: `42 passed`
- `tests/personal_space -q`: `9 passed`
- `tests/data_ingest/test_service.py tests/service/test_data_ingest_fetch_tool.py tests/service/test_api_startup_import.py -q`: `11 passed`
- Import/startup check for `modules.skill_lifecycle.public_api`, `modules.orchestration.runtime.tools.skill_registry`, and `apps.api.main`: passed

Real local-reuse validation:

- Real LLM call succeeded through configured repository LLM path.
- Natural-language need: "Create one reusable second-level skill using an existing local weather forecast skill for Shanghai weather forecast requests."
- Acquisition path: `local_hit`
- Acquired first-level skill: `weather_forecast_p2-3-direct-created-weather-skill`
- Generated second-level skill: `sls_4aa1035e396c`
- Execution validation: completed through P2-3 path
- Saved personal asset: `psa_0085cfce2e5e`
- Personal-space list/detail/execute verification: passed
- Delegated personal-space execution run: `run_7ba15f5406cd457c8bcbf4280ff65917`

Remote provider status:

- `SKILLSMP_API_KEY`: present
- `SKILLSMP_API_BASE`: present
- `SKILLSMP_AUTH_SCHEME`: `Bearer`
- Remote first-level acquisition was not required for the accepted P2-5 real closed-loop scenario because the required path was local first-level reuse. No remote success is claimed for this slice.
