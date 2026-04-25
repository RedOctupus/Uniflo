# Quickstart: P2-8 Complex Mainline Closeout

## Automated Validation Commands

```bash
.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q
.venv/bin/pytest tests/task_triggers tests/service/test_task_trigger_api.py -q
.venv/bin/pytest tests/personal_space -q
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py tests/skill_library/test_auto_composition.py tests/skill_library/test_natural_language_routing.py tests/skill_library/test_second_level_skill.py -q
.venv/bin/pytest tests/service/test_api_startup_import.py tests/data_ingest/test_service.py -q
rg -n '"adapter_name"\s*:\s*"mock"|mock-weather|mock weather' skills/user skills/second_level
git diff --check
```

## Real Validation Scenario

1. Start the API with `.env` loaded:

```bash
set -a
source .env
set +a
PYTHONPATH=. .venv/bin/python apps/api/main.py --host 127.0.0.1 --port 8001
```

2. Send the complex prompt to `/api/chat`:

```text
我下周末想带孩子去上海玩两天，住得方便一点，想看看外滩、南京路、城隍庙和东方明珠。帮我安排一个完整行程，顺便考虑天气、吃饭、酒店和每天路线，之后我可能还会反复用这个安排方式。
```

3. Verify:

- Weather-only candidates are not accepted as complete coverage.
- Coverage-insufficient rejection continues to auto-compose fallback.
- Local first-level matching ranks a runnable local-life/travel capability under current manifests.
- Weather provider metadata is real, not mock.
- Remote candidates require confirmation and failed semantic verification is rejected.
- Candidate confirmation and parameter confirmation occur before execution.
- Execution metadata includes run id, first-level skill ids, artifact refs, provider/source metadata, and mock status.
- Post-execution review asks whether to save.
- Natural-language save creates a personal-space asset.
- Daily 08:00 trigger request enters P2-7 confirmation and manual fire succeeds or records honest provider failure.

## Validation Results

- Automated validation: passed on 2026-04-25 after trigger input inheritance closeout.
  - `.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q`: `39 passed`
  - `.venv/bin/pytest tests/task_triggers tests/service/test_task_trigger_api.py -q`: `12 passed`
  - `.venv/bin/pytest tests/personal_space -q`: `11 passed`
  - `.venv/bin/pytest tests/skill_library/test_auto_composition.py tests/skill_library/test_second_level_skill.py tests/skill_library/test_natural_language_routing.py tests/skill_library/test_skill_acquisition.py -q`: `56 passed`
  - `.venv/bin/pytest tests/service/test_api_startup_import.py tests/data_ingest/test_service.py -q`: `7 passed`
  - `git diff --check`: passed
- Mock pollution check: `rg -n '"adapter_name"\s*:\s*"mock"|mock-weather|mock weather' skills/user skills/second_level` returned no matches.
- Real LLM/API validation: API started with `.env` on `127.0.0.1:8001`; `/api/chat` used the exact Shanghai family-trip prompt.
- Coverage validation: the final route did not present a weather-only candidate as complete. It selected a reusable Shanghai family-trip candidate whose metadata reported required and covered capability areas `local_life_travel_data`, `weather_forecast`, and `itinerary_route_planning`, with no missing areas.
- Auto-compose fallback validation: initial real attempts exposed two P2-8 gaps and were fixed during implementation:
  - local default Meituan capability was found by search but lost manifest capability metadata before matching; fixed by enriching local candidates from manifest capabilities
  - duplicate acquired first-level skills caused assembly policy count mismatch; fixed by deriving the assembly policy from unique runnable first-level refs
- Local-life/travel provider validation: execution used `skills/default/meituan-travel` as a local capability match by manifest capabilities, not by hardcoded skill id. `mttravel` executed with city `上海`, not the adapter default `北京`.
- Weather provider validation: execution used Open-Meteo metadata and returned Shanghai weather records with provider `open-meteo`; no mock weather provider was used.
- Remote/SkillsMP validation: the representative run did not require a remote candidate after local capability matching and local factory weather were available. Remote continuation and semantic mismatch paths are covered by automated tests; no remote success was fabricated.
- Execution evidence from the trigger-input closeout rerun:
  - candidate/session run: `run_3c1c0bf22ad94d138a9d3c62d96b80dc`
  - execution run: `run_f4d8aa21500241d59bbc70212ae05f59`
  - first-level skill ids: `weather_forecast_controlled-weather-forecast-skill`, `skills/default/meituan-travel`
  - artifact refs include `skill_runs/run_f4d8aa21500241d59bbc70212ae05f59_first_level_1/report.json` and `skill_runs/run_f4d8aa21500241d59bbc70212ae05f59_first_level_2/report.json`
- Save validation: natural-language save phrase `这个安排不错，帮我存起来，下次还能继续用。` created personal-space asset `psa_44f5436d5870`.
- Saved asset input validation: the saved asset included `default_inputs` and `last_successful_inputs` with `trip_dates: 下周末`, `city: 上海`, `destination: 上海`, `location: 上海`, `date_range: next_weekend`, and the original reusable trip query.
- Trigger clarification validation: because previous real validation assets still existed locally, the request `以后每天早上 8 点帮我更新一下这个上海出行安排。` correctly entered `trigger_clarification` for the target asset instead of mutating. The follow-up `使用 psa_44f5436d5870` resumed the same session and entered `trigger_confirmation`.
- Trigger inheritance validation: trigger confirmation displayed inherited `input_values` including `trip_dates: 下周末`; the scheduling phrase did not replace the business query.
- Trigger creation validation: confirmation created daily trigger `trg_0213cc4c04e1` at `08:00` Asia/Shanghai with inherited `input_values`.
- Manual fire validation: manual fire of `trg_0213cc4c04e1` succeeded with run `run_2b634b1162614649ae5d5d273c8d5a35`; it reused the persisted `trip_dates` and did not fail with missing input.
- Cleanup/evidence: validation-created personal asset `psa_44f5436d5870`, trigger `trg_0213cc4c04e1`, runtime run records, and skill run artifacts remain as local runtime evidence and are not staged for commit. No mock or failed debug skill artifact is staged.
