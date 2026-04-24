# Quickstart: First-level Skill Retrieval And Acquisition

## Automated Validation

Run the focused regression suite:

```bash
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py -q
.venv/bin/pytest tests/skill_library/test_creation_framework.py tests/skill_library/test_skill_sources.py -q
```

Run import/startup checks:

```bash
.venv/bin/python -c "import modules.orchestration.runtime.tools.skill_registry"
.venv/bin/python -c "import apps.api.main"
```

## Deterministic Branch Validation

Required automated observations:

1. Local-only natural-language request returns an existing local skill and explanation includes `local_hit`; remote and creation call counts remain zero.
2. Remote-only request records `local_disabled`, returns `remote_confirmation_required` with no install call, then confirmation returns `remote_install` with local runnable verification.
3. Create-only request records `local_disabled` and `remote_disabled`, calls P2-1 controlled creation, and returns `local_create_fallback`.
4. Local+remote request records `local_miss`, remote pending confirmation, then confirmed install.
5. Local+create request records `local_miss`, `remote_disabled`, and `local_create_fallback`.
6. Remote+create request handles remote miss/reject/install failure into controlled creation when fallback is enabled.
7. All-enabled request proves ordering and short-circuiting: local hit stops remote/create; otherwise local miss -> remote pending/miss/reject/fail -> create when enabled.
8. Disabled paths are proved by spy/fake call counts.
9. Bounded failure returns `failed` without raw payloads, secrets, stack traces, or unrestricted paths.

Observed on 2026-04-24:

- `.venv/bin/pytest tests/skill_library/test_skill_acquisition.py -q` -> 10 passed.
- `.venv/bin/pytest tests/skill_library/test_creation_framework.py tests/skill_library/test_skill_sources.py -q` -> 12 passed.
- Import/startup check for `modules.orchestration.runtime.tools.skill_registry` and `apps.api.main` passed.
- Automated matrix covered:
  - local-only natural-language hit: `local_hit`, remote/create call counts remained zero.
  - remote-only: `local_disabled -> remote_hit -> remote_confirmation_required`, install count zero before confirmation; confirmed call returned `remote_install`.
  - create-only: `local_disabled -> remote_disabled -> local_create_fallback`.
  - local+remote: `local_miss -> remote_hit -> remote_confirmation_required`, then confirmed `remote_install`.
  - local+create: `local_miss -> remote_disabled -> local_create_fallback`.
  - remote+create: remote miss/reject/install failure entered `local_create_fallback` only when enabled.
  - all-enabled local hit short-circuited remote/create.
  - all-disabled returned `local_disabled -> remote_disabled -> create_disabled -> failure`.

## Real LLM Natural-language Validation

Use a real configured LLM with a request such as:

```text
我想查询某个城市未来几天的天气预报
```

Record for each run:

- mode and enabled switches
- result status
- explanation stages
- skill_id
- whether the skill is runnable
- minimum execution/verification result when a skill is produced

Required live scenarios:

- local-only
- remote-only pending confirmation then confirmed install
- create-only
- at least one pair combination
- all three switches enabled

Observed on 2026-04-24:

- `.env` was loaded before runtime initialization. `DEEPSEEK_API_KEY` and `DEEPSEEK_BASE_URL` were present; the key value was not printed.
- Normal sandbox attempt failed at provider connection through local proxy `127.0.0.1:7890`.
- Escalated retry succeeded against DeepSeek with `OPENUNIFLO_SKILL_ACQUISITION_USE_LLM=1`.
- Real LLM interpretation produced:
  - `interpreter=llm`
  - `normalized_query=查询城市天气预报`
  - `platform=weather`
  - `category=forecast`
  - `search_terms=["weather forecast", "forecast", "weather", "我想查询某个城市未来几天的天气预报", "查询城市天气预报", "天气预报", "城市", "未来几天"]`
- Full real-scene matrix result:
  - local-only: `local_hit`, stages `local_hit`, skill `weather_forecast_real-validation-local-weather`, runnable true, execution success true.
  - remote-only pending: `remote_confirmation_required`, stages `local_disabled -> remote_hit -> remote_confirmation_required`, candidate `weather` from SkillsMP.
  - remote-only confirmed initially exposed a bug: SkillsMP package install imported `agent-browser` before the requested `weather` folder. The install ordering was fixed so `source_ref=.../workspace/skills/weather` imports `weather_forecast_weather`.
  - remote-only confirmed after the fix: `remote_install`, stages `remote_install`, skill `weather_forecast_weather`, runnable true. Direct execution of the weather command from the installed/candidate `SKILL.md` returned Open-Meteo daily forecast data with `temperature_2m_max`, `temperature_2m_min`, `time`, and `weather_code`.
  - Full generic `skill_engine_execute` over the remote `SKILL.md` still fails after the useful forecast command because the parser executes every bash example and later examples depend on local CLI tooling such as `jq`. This is recorded as a skill-runtime CLI-example limitation, not a P2-2 retrieval/acquisition failure.
  - create-only: `local_create_fallback`, stages `local_disabled -> remote_disabled -> local_create_fallback`, skill `weather_forecast_controlled-weather-forecast-skill`, runnable true, execution success true.
  - local+create pair: `local_create_fallback`, stages `local_miss -> remote_disabled -> local_create_fallback`, skill `weather_forecast_controlled-weather-forecast-skill`, runnable true, execution success true.
  - all-enabled: `local_hit`, stages `local_hit`, skill `weather_forecast_real-validation-local-weather`, proving local short-circuit before remote/create.

## Live SkillsMP Validation

Before declaring remote provider unavailable:

1. Confirm `.env`/environment contains `SKILLSMP_API_KEY`, `SKILLSMP_API_BASE`, and `SKILLSMP_AUTH_SCHEME` without printing the key.
2. Attempt real SkillsMP remote search/acquisition.
3. If the first attempt fails due to sandbox/network/DNS/TLS/connection behavior, request escalation and retry.
4. If still blocked, record:
   - source type
   - whether base URL was read
   - whether auth scheme was read
   - failure stage
   - error category
   - whether escalated retry was attempted
   - why this is provider/environment blocked rather than a P2-2 implementation failure

Deterministic fake remote validation remains required and does not replace the live SkillsMP attempt.

Observed on 2026-04-24:

- Environment read check:
  - `source_type=skillsmp`
  - `base_url_read=true`
  - `auth_scheme_read=true`
  - `api_key_present=true` (value not printed)
- First real SkillsMP search attempt failed in sandbox:
  - `failure_stage=search`
  - `error_category=URLError`
  - `error_preview=<urlopen error [Errno 1] Operation not permitted>`
- Escalated retry succeeded:
  - `escalated_retry=true`
  - `candidate_count=14`
- Real remote acquisition with temporary local library:
  - pending result: `remote_confirmation_required`
  - pending stages: `local_disabled -> remote_hit -> remote_confirmation_required`
  - candidate: `weather`
  - confirmed install result: `remote_install`
  - install stages: `remote_install`
  - installed skill id after source-ref selection fix: `weather_forecast_weather`
  - usability check: selected the `forecast_days=3` Open-Meteo command from the `weather` skill and received daily forecast JSON.
- The temporary library was under `/tmp/openuniflo_p22_live_skillsmp`; no `.env` or API key was written to docs or committed.

## Explicit Non-goals

This validation must not exercise:

- second-level skill assembly or execution
- second-level retrieval
- save-to-personal-space or asset lifecycle
- Market publish/browse expansion
- Scheduler
- memory, recommendation, feedback, or learning
