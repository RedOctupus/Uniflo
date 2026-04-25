# Validation Report: P2-11 LLM-Agent Dialog + Tool Argument Policy

Date: 2026-04-26  
Branch: `025-llm-agent-policy`

## Closeout Scope

This closeout removed the residual `/api/chat` weather-specific first-level shortcut. After the closeout, first-level weather, local-life, default local Skills, remote candidates, and create-fallback acquisitions all enter the same path:

1. natural-language route decision;
2. LLM-agent policy argument normalization or honest fallback evidence;
3. P2-2 `acquire_first_level_skill()`;
4. runnable Skill execution through `SkillEngineExecuteTool`;
5. provider/tool guardrail checks;
6. structured rendering and audit metadata.

Open-Meteo remains a provider-backed local Skill/source. It is not a chat-service branch. `skills/default/meituan-travel` remains a preset Skill and is reached only through registry/acquisition data.

## Closeout Continuation Blockers

Clean-environment validation after the first closeout exposed two blockers:

1. **Clean-env weather local hit**: after removing validation-created `skills/user/weather_forecast_controlled-weather-forecast-skill`, `查一下上海明天天气` could enter remote `weather-forecast` install confirmation because there was no stable default weather Skill.
2. **Recoverable auto-compose failure**: a complex Suzhou family-trip request could return terminal `FIRST_LEVEL_ACQUISITION_FAILED` with no pending state because routing converted P2-5 failures into route failures and dropped full `plan/acquisition_results`.

Fixes:

- Added `skills/default/open-meteo-weather`, a stable provider-backed default Skill using `data_ingest_fetch` with `adapter_name=open_meteo`.
- Preserved `SecondLevelAutoCompositionFailure` as `NaturalLanguageRouteResult.fallback_result` and routed failed fallback results back through `/api/chat` recovery handling.
- Hardened missing-capability evidence construction for partial P2-5 failure payloads.

## Automated Validation

Required closeout commands:

```bash
.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q
# 58 passed

.venv/bin/pytest tests/service/test_data_ingest_fetch_tool.py tests/service/test_skill_runtime_input_normalization.py -q
# 8 passed

.venv/bin/pytest tests/data_ingest/test_service.py -q
# 11 passed

.venv/bin/pytest tests/skill_library/test_skill_acquisition.py -q
# 37 passed

.venv/bin/pytest tests/skill_library/test_auto_composition.py -q
# 12 passed

.venv/bin/pytest tests/skill_library/test_natural_language_routing.py tests/skill_library/test_second_level_skill.py -q
# 28 passed

.venv/bin/pytest tests/task_triggers tests/service/test_task_trigger_api.py tests/personal_space -q
# 28 passed

.venv/bin/pytest tests/service/test_api_startup_import.py -q
# 3 passed
```

Final `git diff --check` is recorded in the commit checklist.

## Real Validation

API was started with real `.env`, real LLM, real provider/network:

```bash
set -a
source .env
set +a
PYTHONPATH=. .venv/bin/python apps/api/main.py --host 127.0.0.1 --port 8002
```

Port `8001` was already occupied during the continuation run, so the validation server used `8002`. All requests still exercised `/api/chat`.

### A. Chat-only

Input: `你好，用一句话说明你能帮我做什么。`

Result: `status=success`, no Skill execution. Response did not identify as OpenManus. Metadata included `policy_evidence.policy_source=deterministic_guardrail`, `normalized_inputs.route_type=chat_only`, `fallback_reason=chat_only_agent_path`.

Conclusion: passed.

### B. First-level Weather

Input: `查一下上海明天天气`

Continuation result: `status=success`, `route_type=first_level_route`, no `remote_confirmation`. Acquisition returned `local_hit` for the stable default/provider-backed local source `skills/default/open-meteo-weather`. Execution ran `SkillEngineExecuteTool` with `data_ingest_fetch` and returned real Open-Meteo records for Shanghai.

Evidence summary:

- `acquisition.status=local_hit`
- `acquisition.skill_id=skills/default/open-meteo-weather`
- `manifest.source_type=local_default`
- `execution.inputs.query=查一下上海明天天气`
- `execution.report.steps[0].tool=data_ingest_fetch`
- `execution.report.steps[0].output.records` included Shanghai forecasts for 2026-04-26, 2026-04-27, and 2026-04-28 from `provider=open-meteo`
- `rendered_execution.data_source_summary=数据源：open-meteo`
- `provider_failure={}`
- `policy_evidence.policy_source=fallback` with schema mismatch fallback evidence; the fallback was not presented as LLM success.

Conclusion: passed. Weather did not bypass P2-2 acquisition/execution.

### C. First-level Local-life / Travel

Input: `帮我找北京故宫附近适合带孩子吃饭和玩的地方`

Result: `status=success`, `route_type=first_level_route`. Acquisition returned `local_hit` for `skills/default/meituan-travel`; execution ran through the generic first-level helper and returned real `mttravel` output with Meituan provider evidence.

Evidence summary:

- `acquisition.skill_id=skills/default/meituan-travel`
- `manifest.source_type=local_default`
- `execution.skill_id=skills/default/meituan-travel`
- `rendered_execution.data_source_summary=meituan`
- `provider_failure={}`
- policy argument mapping fallback recorded schema mismatch evidence rather than fabricating LLM success.

Conclusion: passed. Meituan was reached through acquisition metadata, not a chat-service special branch.

### D. Complex Second-level

Input: `我下个月想带孩子去苏州玩两天，帮我安排一个包含天气、景点门票、餐饮和住宿建议的行程。`

Result: `status=waiting_input`, `route_type=second_level_route`. The system searched the second-level path and presented an auto-composed candidate with required/covered capability areas and no missing areas for this environment.

Evidence summary:

- `pending_state=candidate_confirmation`
- `next_action=confirm_second_level_candidate`
- `candidate_presentation.source=auto_composed`
- `required_capability_areas=["local_life_travel_data","weather_forecast","itinerary_route_planning"]`
- `covered_capability_areas=["local_life_travel_data","weather_forecast","itinerary_route_planning"]`
- `missing_capability_areas=[]`
- `coverage_sufficient=true`
- `policy_evidence.policy_source=llm`

Closeout continuation behavior: if all required first-level capabilities are available, the request may proceed to candidate confirmation/parameter confirmation/execution. If any required first-level capability is missing, `FIRST_LEVEL_ACQUISITION_FAILED` now preserves the P2-5 failure as route `fallback_result` and `/api/chat` returns `pending_state=auto_compose_capability_choice` with required, covered, missing capability areas and choices to continue remote search, continue degraded, or cancel.

Conclusion: passed for real all-covered path; recoverable missing-capability path passed in automated validation.

### E. Trigger Clarification

Input: `每天早上8点帮我运行这个上海天气能力`

Result: `status=waiting_input`, `pending_state=trigger_clarification`. No trigger mutation occurred. Metadata recorded missing personal-space asset, partial normalized trigger proposal, and `policy_evidence.policy_source=deterministic_guardrail` with safety block `missing_trigger_inputs`.

Conclusion: passed.

### F. Cleanup / Pollution Check

Generated validation directories were removed:

- `skills/user/weather_forecast_controlled-weather-forecast-skill`
- `skills/second_level/sls_20929d7f18c5`
- `skills/second_level/sls_31db342ebc76`
- continuation validation `skills/second_level/sls_e93bafe4e50f`
- first-level validation report directories were not present in `git status` and no `skill_runs/` directory existed after cleanup

Continuation validation must also confirm `skills/default/open-meteo-weather` remains tracked as the stable preset capability and is not treated as validation pollution.

Post-cleanup checks:

```bash
find skills/user skills/second_level -mindepth 1 -maxdepth 2 -type d -print
# no output
```

`workspace/` and `logs/` remain ignored runtime roots and are not staged. No `.env`, generated Skill, second-level Skill, or mock/demo artifact is staged.

## Residual Scope

- Formal first-level renderer Skill remains P2-13, not part of this closeout.
- P2-12 dataflow linkage remains out of scope.
- Memory, recommendation, learning, Market, identity, and permission remain P3/P4 scope.
- Provider connector safety checks remain guardrails and are not treated as intent-understanding business logic.
