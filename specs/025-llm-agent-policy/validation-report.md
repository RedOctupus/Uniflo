# Validation Report: P2-11 LLM-Agent Dialog + Tool Argument Policy

Date: 2026-04-26  
Branch: `025-llm-agent-policy`

## Automated Validation

Targeted validation completed during implementation:

```bash
.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py tests/service/test_data_ingest_fetch_tool.py -q
# 61 passed

.venv/bin/pytest tests/skill_library/test_skill_acquisition.py::test_acquisition_verification_inputs_use_policy_mapping -q
# 1 passed
```

Additional closeout validation:

```bash
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py tests/skill_library/test_auto_composition.py tests/skill_library/test_natural_language_routing.py tests/skill_library/test_second_level_skill.py -q
# 75 passed

.venv/bin/pytest tests/task_triggers tests/service/test_task_trigger_api.py tests/personal_space -q
# 28 passed

.venv/bin/pytest tests/service/test_api_startup_import.py tests/data_ingest/test_service.py -q
# 13 passed

.venv/bin/pytest tests/data_ingest/test_service.py tests/service/test_data_ingest_fetch_tool.py -q
# 17 passed

.venv/bin/pytest tests -q
# Blocked during collection by pre-existing Phase 4 import:
# tests/test_run_kernel_phase_4.py imports removed extract_dependencies_from_traces.
```

## Policy Evidence Coverage

Implemented evidence fields include:

- `policy_source`
- `model_provider`
- `confidence`
- `normalized_inputs`
- `field_sources`
- `schema_errors`
- `fallback_reason`
- `safety_blocks`
- `allowed_action`
- `next_mutation`
- `risk`

Automated tests distinguish deterministic fake policy from real validation. Test fakes are used only for schema, allowed-action, and mapping coverage.

## Real Validation Results

Real validation used `.env`, the running API at `http://127.0.0.1:8001`, real LLM routing/policy calls, and real open-meteo provider calls through `/api/chat`.

- Chat-only: `你好，用一句话说明你能帮我做什么。` returned a normal chat-only response.
- First-level weather without `query:`: `查一下上海明天的天气。` returned real open-meteo data for Shanghai with coordinates `31.22222,121.45806`.
- Wrong-location guardrail: `帮我查一下杭州明天下午的天气...` no longer succeeded when open-meteo geocoding only returned a low-confidence non-Hangzhou administrative result; it returned structured provider failure instead.
- Local travel/local-life acquisition: `帮我找北京故宫门票信息。` resolved the repository default `meituan-travel` first-level capability without creating a mock skill.
- Second-level/P2-5 fallback: a complex Shanghai-to-Suzhou family trip request routed through LLM classifier to second-level/P2-5 fallback and failed safely with `FIRST_LEVEL_EXECUTION_FAILED` instead of returning mock or mismatched output.
- Candidate/pending state policy: a direct-conclusion weather request exercised candidate confirmation and exposed real LLM schema edge cases (`fallback_reason: null`, object `next_mutation`), both fixed by policy payload sanitization while retaining schema evidence.
- Trigger intent: `每天早上 8 点帮我运行这个上海天气能力。` entered trigger clarification with missing personal-space asset evidence and did not create a trigger without confirmation.

Real validation also confirmed that fake LLM/test fakes were not used for acceptance evidence. Remote/dependency install was not triggered by these real scenarios, so P2-10 semantics remain covered by automated regression tests.

## Cleanup Status

Removed validation-created directories:

- `skills/user/weather_forecast_controlled-weather-forecast-skill`
- `skills/second_level/sls_16d2e75077c6`
- `skills/second_level/sls_97c12f390cca`
- `skills/second_level/sls_80538bf21f52`
- `skills/second_level/sls_5008b06cb8ec`

Post-cleanup checks show only the preset `skills/user` and `skills/second_level` roots remain. No `.env`, generated skill directories, or runtime artifacts are staged.
