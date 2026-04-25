# P2-9 Validation Report

Validation date: 2026-04-25  
API: `apps/api/main.py --host 127.0.0.1 --port 8001` with `.env` loaded  
LLM: real configured default LLM; classifier_source was `llm` where route classification metadata was present  
Providers: Open-Meteo (`open-meteo`) and local preset `skills/default/meituan-travel`; no explicit development mock was used
Input normalization: generic LLM tool-argument normalization, not provider-specific city aliases

## Automated Validation

- `.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q`
- `.venv/bin/pytest tests/task_triggers tests/service/test_task_trigger_api.py -q`
- `.venv/bin/pytest tests/personal_space -q`
- `.venv/bin/pytest tests/skill_library/test_auto_composition.py tests/skill_library/test_second_level_skill.py tests/skill_library/test_natural_language_routing.py tests/skill_library/test_skill_acquisition.py -q`
- `.venv/bin/pytest tests/service/test_api_startup_import.py tests/data_ingest/test_service.py -q`
- `git diff --check`

Final command output is recorded in the implementation handoff and all commands passed.

## Real Scenario Results

| Scenario | User input | route_type / pending_state / status | LLM / classifier | Provider/source | IDs | Acceptance |
| --- | --- | --- | --- | --- | --- | --- |
| chat_only | `你好，今天聊两句就好。` | route_type none, pending none, status `success` | No skill classifier metadata; direct chat path | none | run `run_cb377d72f7b84dfaa39bf90705bf49e8` | Passed: no skill route, no trigger, no acquisition |
| first_level_route | `查一下天津明天天气` | `first_level_route`, pending none, status `success` | real LLM, classifier_source `llm` | Open-Meteo; rendered source `数据源：open-meteo` | run `run_a71635fa680d414aa9f943385b989190` | Passed: real provider result, no mock-weather |
| clarification_required | `帮我安排一下` then `我下周末想去天津玩两天，带一个孩子` | initial `clarification_required` with pending `clarification`; continuation `second_level_route` with pending `candidate_confirmation`, status `waiting_input` | real LLM, classifier_source `llm` | auto-composed candidate, no mock success | session `run_8f2c2e70d27848e6a42fcfb417e31958` | Passed: pending persisted and continued mainline |
| complex tourism fallback | `我下周末想去天津玩两天，带一个孩子，帮我安排一下吃住玩和天气注意事项。` | initial `second_level_route`, pending `candidate_confirmation`; after confirmation status `completed`; post execution pending `post_execution_review` | real LLM, classifier_source `llm` | auto-composed source `open_meteo`; execution used Open-Meteo and `skills/default/meituan-travel` | second-level skill `sls_23f9338d90c9`, run `run_ad3479affd184ccea8243ce396aeee73` | Passed: clean run used auto-compose fallback, not a polluted historical candidate |
| save and trigger | `保存`, `每天早上 8 点更新`, `确认`, manual fire | save status `success`; trigger confirmation pending before create; create status `success`; manual fire `success` | chat continuation, no classifier bypass | trigger provider `open-meteo`; downstream also used Meituan preset | asset `psa_7b7253a6e81f`, trigger `trg_109c8faebad6`, fire run `run_8babed197d814293adaf2739a67cb459`, artifact `art_8664f8a6a8fb` | Passed: inherited city/destination/location/trip_dates/date_range/travelers; control text did not pollute query; downstream statuses reported |
| non-tourism complex task | `我下周要准备一次产品发布会，帮我整理会议准备、任务分工和后续跟进。` | route failure `FIRST_LEVEL_ACQUISITION_FAILED`, status `failed`, no generic chat fallback | real LLM path with structured route failure | no provider; no mock | run `run_ed9351a89a7b4bbdaa6c190680db362c` | Passed: no tourism/weather candidate, no mock success |

## Trigger Manual Fire Evidence

Manual fire for `trg_109c8faebad6` returned:

- status: `success`
- run_id: `run_8babed197d814293adaf2739a67cb459`
- artifact_refs: `["art_8664f8a6a8fb"]`
- provider: `open-meteo`
- failed_step: `{}`
- downstream_statuses:
  - second_level `completed`
  - first_level order 1 `completed`, skill `weather_forecast_controlled-weather-forecast-skill`
  - first_level order 2 `completed`, skill `skills/default/meituan-travel`

Automated tests separately cover failed, partial, empty provider, provider error, and missing-input trigger fire paths.

## Generic Skill Input Normalization Evidence

After review, the Open-Meteo-specific Chinese city alias patch was replaced with a generic skill/tool input normalization layer:

- `SkillExecutionEngine` calls LLM input normalization before invoking any skill step tool.
- `data_ingest_fetch` also normalizes direct tool calls and merges normalized provider-mode constraints into `adapter_config`.
- The normalizer sees the current tool args, skill context, and user inputs; it returns normalized tool arguments rather than code-level provider aliases.

Real validation with `.env` and real network:

- Input: `data_ingest_fetch(platform="weather", category="forecast", query="查一下天津明天天气", adapter_name="open_meteo")`
- LLM-normalized args included `adapter_config.location = "Tianjin"` while preserving the original query.
- Open-Meteo returned `total=3`, first record location `天津市, 中国`, provider `open-meteo`, errors `[]`.

## Mock And Cleanup

No mock provider was accepted as a real success during validation. Earlier failed validation attempts created temporary second-level skills and personal-space runtime objects; exact generated IDs were deleted before the final clean validation pass. After validation, the final generated skill directory `skills/second_level/sls_23f9338d90c9`, asset `psa_7b7253a6e81f`, and trigger `trg_109c8faebad6` were deleted. No validation mock skill, `.env`, log, or runtime artifact is intended for commit.
