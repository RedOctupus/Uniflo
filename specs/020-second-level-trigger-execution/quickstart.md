# Quickstart: P2-7 Second-Level Trigger Execution

## Automated Validation

```bash
.venv/bin/pytest tests/task_triggers tests/service/test_task_trigger_api.py -q
.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q
.venv/bin/pytest tests/personal_space -q
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py tests/skill_library/test_second_level_skill.py tests/skill_library/test_auto_composition.py tests/skill_library/test_natural_language_routing.py -q
.venv/bin/pytest tests/service/test_api_startup_import.py -q
rg -n '"adapter_name"\s*:\s*"mock"|mock-weather|mock weather' skills/user skills/second_level
```

## API Scenario

1. Ensure a personal-space asset exists for an active second-level skill.
2. Create a one-shot trigger:

```bash
curl -s -X POST http://127.0.0.1:8001/task-triggers \
  -H 'content-type: application/json' \
  -d '{"user_id":"default_user","asset_id":"psa_example","trigger_type":"one_shot","schedule":{"run_at":"2026-04-26T00:00:00Z"},"timezone":"Asia/Shanghai","input_values":{"query":"上海明天天气"}}'
```

3. Fire it manually:

```bash
curl -s -X POST http://127.0.0.1:8001/task-triggers/default_user/<trigger_id>/fire
```

4. Inspect trigger detail and verify `last_run_at`, `last_run_id`, `last_result_summary`, `last_artifact_refs`, and disabled one-shot status.

## Real Validation Boundary

Real validation must use `.env`, real `/api/chat`, real LLM, and real Open-Meteo provider. If network, LLM, or provider access fails, retry with escalated permissions and record the exact blocker. Do not replace this validation with mock skill success.

## Closeout Clarification Continuation

P2-7 trigger clarification is persisted as a real `trigger_clarification` pending state. When `/api/chat` cannot identify the saved asset, schedule, or target trigger, the next message in the same session resumes the trigger flow, merges the supplement with the original request, and moves to `trigger_confirmation` only after the missing information is complete. Create, pause, resume, and disable operations still require an explicit later confirmation and are never executed from the clarification turn.

Validation flow:

1. Send `帮我定时运行这个上海天气能力`.
2. Verify `/api/chat` returns `requires_input` with `pending_state=trigger_clarification` and missing schedule metadata.
3. Continue the same session with `每天早上8点`.
4. Verify `/api/chat` returns `requires_input` with `pending_state=trigger_confirmation` and no trigger has been created yet.
5. Reply `确认` to create the trigger.
6. Repeat the same shape for `暂停这个定时任务` followed by a `trigger_id`, then `确认`.
7. Verify `stream:true` returns the same clarification and confirmation states without bypassing pending continuation.

## Validation Evidence 2026-04-25

Automated validation:

- `tests/task_triggers tests/service/test_task_trigger_api.py -q`: 11 passed.
- `tests/service/test_chat_natural_language_continuation.py -q`: 35 passed after the closeout clarification continuation fix.
- `tests/personal_space -q`: 10 passed.
- `tests/skill_library/test_skill_acquisition.py tests/skill_library/test_second_level_skill.py tests/skill_library/test_auto_composition.py tests/skill_library/test_natural_language_routing.py -q`: 50 passed.
- `tests/service/test_api_startup_import.py -q`: 3 passed.
- Mock pollution check: no matches for mock weather adapter patterns in `skills/user` or `skills/second_level`.

Real validation:

- Started API on `127.0.0.1:8002` with `.env`; `/api/health` returned healthy and `agent_initialized=true`.
- Real `/api/chat` routed Shanghai weather request to a personal-space weather asset with `provider=open_meteo`.
- Confirmed candidate and execution; execution returned Open-Meteo weather records for Shanghai with run id `run_ef37e1331ff6414eb6f09a07a16251c2`.
- Created one-shot trigger `trg_fb169d29f4bf` for personal-space asset `psa_7a6c13447f63`.
- Manual fire executed through the personal-space/P2-3 path and returned run id `run_b1fd7d79bb7a48a0a52de9fe18e23361`, artifact `art_d9b87f82c640`, and Open-Meteo provider evidence in `last_result_summary`.
- Trigger detail updated `last_run_at`, `last_run_id`, `last_result_summary`, `last_artifact_refs`, and disabled the one-shot trigger with `next_run_at=null`.
- Pause validation: paused trigger `trg_adada8ef0b77`; run-due returned no attempted executions.
- Resume validation: resumed and manually fired `trg_adada8ef0b77`; execution succeeded with Open-Meteo-backed result.
- Disabled asset validation: disabled asset `psa_6d358e9859eb`; trigger `trg_479909b83c36` fire returned structured `PERSONAL_ASSET_DISABLED` failure and no run id.
- Streaming `/api/chat stream:true` returned `start` and `requires_input` SSE events for the P2-6D candidate-confirmation path with provider metadata intact.
