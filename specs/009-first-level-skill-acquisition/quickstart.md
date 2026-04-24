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
10. Remote install usability gate returns `remote_install` only after dependency readiness and minimum execution verification.
11. Missing allowlisted dependencies return `dependency_confirmation_required`; rejected dependency installation falls back or fails safely.

Observed on 2026-04-24:

- `.venv/bin/pytest tests/skill_library/test_skill_acquisition.py -q` -> 15 passed.
- `.venv/bin/pytest tests/skill_library/test_creation_framework.py tests/skill_library/test_skill_sources.py tests/skill_library/test_skill_acquisition.py -q` -> 28 passed.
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
  - remote install usability gate proved:
    - missing `agent-browser` returned `dependency_confirmation_required` and did not return `remote_install`.
    - dependency reject entered `dependency_install_rejected -> local_create_fallback` when fallback was enabled.
    - dependency confirm executed only allowlisted install commands and then returned `execution_verification -> remote_install`.
    - bash document skill selected one safe minimum command and ignored an unrelated missing optional example binary.
    - execution verification failure returned bounded `failed` when creation was disabled, or `local_create_fallback` when enabled.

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
  - remote-only confirmed after the source-ref selection fix: `remote_install`, stages `remote_install`, skill `weather_forecast_weather`, runnable true. Direct execution of the weather command from the installed/candidate `SKILL.md` returned Open-Meteo daily forecast data with `temperature_2m_max`, `temperature_2m_min`, `time`, and `weather_code`.
  - remote usability gate rerun exposed and fixed an additional library injection bug: remote sources wrote into the global `skill_library`, while acquisition validated against the injected library. The fix passes `target_library=self.library` into remote installs and updates SkillsMP/GitHub/SkillHub source installers to honor it.
  - remote-only confirmed after the usability gate fix: `remote_install`, stages `execution_verification -> remote_install`, skill `weather_forecast_weather`, runnable true. Verification selected the `forecast_days=3` Open-Meteo command and wrote `skill_runs/f959fe732dd0/report.json`.
  - Full generic `skill_engine_execute` over the remote `SKILL.md` still fails after the useful forecast command because the parser executes every bash example and later examples depend on local CLI tooling such as `jq`. This is recorded as a skill-runtime CLI-example limitation, not a P2-2 retrieval/acquisition failure.
  - create-only: `local_create_fallback`, stages `local_disabled -> remote_disabled -> local_create_fallback`, skill `weather_forecast_controlled-weather-forecast-skill`, runnable true, execution success true.
  - local+create pair: `local_create_fallback`, stages `local_miss -> remote_disabled -> local_create_fallback`, skill `weather_forecast_controlled-weather-forecast-skill`, runnable true, execution success true.
  - all-enabled: `local_hit`, stages `local_hit`, skill `weather_forecast_real-validation-local-weather`, proving local short-circuit before remote/create.

## Remote Usability Gate Validation

Remote install validation must prove direct usability:

1. Confirmed remote install passes local eligibility.
2. Dependency analysis extracts external command dependencies from front matter,
   `allowed-tools`, JSON steps, and bash examples.
3. Missing allowlisted dependencies return `dependency_confirmation_required`
   before any dependency install.
4. Dependency confirmation `confirm` installs only allowlisted dependencies.
5. Minimum execution verification passes before `remote_install`.
6. Verification failure returns bounded failure or controlled creation fallback.

Required deterministic scenarios:

- remote install with all dependencies available -> `execution_verification` -> `remote_install`.
- remote install missing `agent-browser` -> `dependency_confirmation_required`, no fake success.
- dependency rejection with create fallback enabled -> `dependency_install_rejected` -> `local_create_fallback`.
- dependency rejection with create fallback disabled -> bounded `failed`.
- bash document skill with multiple examples -> one selected safe verification command is executed.
- execution verification failure -> no `remote_install`.

Live validation should include:

- SkillsMP weather installs `weather_forecast_weather` and verifies the selected
  Open-Meteo forecast command.
- agent-browser style skill reports missing `agent-browser` as a dependency gate
  when the CLI is absent; after explicit dependency confirmation, smoke check
  must at least prove `agent-browser --version` and browser install readiness.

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
  - first confirmed install after adding the usability gate exposed a P2-2 library injection bug: the remote source wrote into the global library, so the temporary validation library could not prove local eligibility.
  - fix applied: acquisition passes `target_library=self.library`; SkillsMP, GitHub, and SkillHub installers honor the injected target library.
  - confirmed install result after fix: `remote_install`
  - install stages: `execution_verification -> remote_install`
  - installed skill id after source-ref selection fix: `weather_forecast_weather`
  - usability verification:
    - dependency_ready: true
    - execution_verified: true
    - selected command: `curl -s "https://api.open-meteo.com/v1/forecast?latitude=23.1291&longitude=113.2644&daily=weather_code,temperature_2m_max,temperature_2m_min&timezone=auto&forecast_days=3"`
    - report path: `skill_runs/f959fe732dd0/report.json`
  - runnable check: true via the same temporary local library.
- Agent-browser/browser dependency gate live attempt:
  - `agent-browser` CLI was absent before validation.
  - SkillsMP search for `用浏览器操作网页并获取页面数据 agent-browser` returned no selected installable browser/agent-browser candidate on the final rerun, so live provider validation for that specific candidate is recorded as provider candidate unavailable.
  - Deterministic acceptance coverage still proves the dependency gate: a remote agent-browser-style skill with `Bash(agent-browser:*)` returns `dependency_confirmation_required` and never returns `remote_install` while the CLI is missing.
- The temporary library was under `/var/folders/vq/rvq9vvw12ds50vltn0g4rcqc0000gn/T/openuniflo_p22_usability_live_4nxankc8`; no `.env` or API key was written to docs or committed.

## Explicit Non-goals

This validation must not exercise:

- second-level skill assembly or execution
- second-level retrieval
- save-to-personal-space or asset lifecycle
- Market publish/browse expansion
- Scheduler
- memory, recommendation, feedback, or learning
