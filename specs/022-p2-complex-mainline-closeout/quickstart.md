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

## Bugfix Closeout 2 Real Validation Scenarios

### Travel scenario

Use a first-time ordinary user request without reuse, skill, remote, or auto-compose terms:

```text
我5月2日到5月3日想带一个孩子去杭州玩两天，住得方便一点，想看看西湖、灵隐寺、河坊街和京杭大运河。帮我安排一个完整行程，顺便考虑天气、吃饭、酒店和每天路线。
```

Expected evidence:

- LLM constraint matcher does not accept an old Shanghai or otherwise mismatched candidate as the first sufficient candidate.
- The route either finds a matching candidate or enters P2-5 fallback.
- Natural input extraction captures destination/city, dates, and party/travelers without `dates:` or `travelers:` syntax.
- Recoverable missing inputs enter input-completion pending instead of final `SECOND_LEVEL_INPUT_MISMATCH`.
- Execution calls real Open-Meteo and Meituan/local-life equivalent capability when available.
- User-facing content includes the itinerary/local-life result as well as weather evidence.
- Save and daily 08:00 trigger inherit saved inputs and manual fire does not fail due to missing dates, party, or destination.

### Non-travel scenario

Use a non-tourism complex request to prove constraint matching and continuation are general:

```text
我想在下周给我们团队安排一次产品发布前的准备会，参会人有产品、研发、设计和市场同事。帮我整理会议议程、待确认事项、风险清单和会后跟进任务，最好能把每天要推进的事项也排一下。
```

Expected evidence:

- LLM constraint matcher does not accept travel, weather, old city, or unrelated saved candidates as sufficient.
- If no real meeting/task-management capability exists, the system enters fallback or returns structured honest failure rather than mock success.
- If a candidate is generated, presentation includes source, coverage, required inputs, and limitations.
- Missing time, participants, or meeting objective details are clarified naturally.
- A successful execution summary contains agenda, risks, follow-up tasks, and schedule items rather than a single unrelated first-level result.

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

## Bugfix Closeout 2 Validation Results

- Automated validation passed on 2026-04-25 after bugfix closeout 2:
  - `.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q`: `43 passed`
  - `.venv/bin/pytest tests/skill_library/test_natural_language_routing.py tests/skill_library/test_auto_composition.py tests/skill_library/test_skill_acquisition.py tests/skill_library/test_second_level_skill.py -q`: `58 passed`
  - `.venv/bin/pytest tests/task_triggers tests/service/test_task_trigger_api.py -q`: `12 passed`
  - `.venv/bin/pytest tests/personal_space -q`: `11 passed`
  - `.venv/bin/pytest tests/service/test_api_startup_import.py tests/data_ingest/test_service.py -q`: `7 passed`
  - `git diff --check`: passed
- Mock pollution check returned no matches for `adapter_name=mock`, `mock-weather`, or `mock weather` under `skills/user` and `skills/second_level`.
- Real travel validation used the first-time Hangzhou prompt without internal skill/reuse terms.
  - Route selected a matching personal-space Hangzhou candidate, not a mismatched Shanghai candidate.
  - Candidate metadata included `constraint_match.is_match=true`, confidence `0.98`, and matched constraints for task object, destination, dates, travelers, resources, and entities.
  - Candidate confirmation reply `可以，用第一个。` extracted `city=杭州`, `dates=5月2日到5月3日`, and `travelers=一个孩子` without developer-style input.
  - Execution run `run_b755ce9c9a3a4563b59e3215d34a7d63` succeeded with first-level skills `weather_forecast_controlled-weather-forecast-skill` and `skills/default/meituan-travel`.
  - Open-Meteo returned real Hangzhou weather records with provider `open-meteo`.
  - Meituan/local-life path executed command `mttravel 杭州 ...`; returned local-life itinerary, hotel, food, attraction, and route content.
  - User-facing content included weather plus the full itinerary/local-life result, not weather-only text.
  - Save reply `保存。` created personal-space asset `psa_f696de72e145` with default and last-successful inputs containing `city`, `destination`, `location`, `dates`, `trip_dates`, `travel_dates`, `date_range`, `travelers`, `people`, `party`, and the original query.
  - Trigger request `每天早上 8 点更新这个杭州行程。` entered trigger clarification because multiple local assets existed; follow-up `使用 psa_f696de72e145。` entered trigger confirmation.
  - Trigger confirmation displayed inherited `input_values`, including `dates`, `trip_dates`, `travelers`, and `city`.
  - Confirmation created trigger `trg_9eecc2a5c5ed`; manual fire succeeded with run `run_8222f2e551c14f40ae1304f29280c532` and did not fail from missing dates, travelers, or destination.
- Real non-travel validation used the product-release preparation meeting prompt.
  - LLM classified it as `second_level_route` with confidence `0.95`.
  - Existing personal-space and local definitions were searched but no travel/weather/old-city candidate was returned as sufficient.
  - P2-5 fallback attempted acquisition and returned structured recoverable failure `FIRST_LEVEL_ACQUISITION_FAILED` because no runnable meeting/task-management first-level skill could be acquired.
  - User-facing content now states the structured failure code, message, recoverability, and that no mismatched candidate or mock result was used as success.
  - This is an external/local capability boundary, not a P2-8 matcher or continuation failure; no mock success was fabricated.
- Validation-created runtime evidence remains local and unstaged: asset `psa_f696de72e145`, trigger `trg_9eecc2a5c5ed`, run records, and skill run reports.
