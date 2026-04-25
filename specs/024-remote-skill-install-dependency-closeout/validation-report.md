# Validation Report: P2-10 Remote Skill Install And Dependency Execution Closeout

Date: 2026-04-25  
Branch: `024-remote-skill-install-dependency-closeout`

## Automated Validation

All required automated commands passed after the final code changes:

```bash
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py -q
# 33 passed
.venv/bin/pytest tests/skill_library/test_skill_sources.py -q
# 10 passed
.venv/bin/pytest tests/skill_library/test_auto_composition.py -q
# 12 passed
.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q
# 51 passed
.venv/bin/pytest tests/service/test_api_startup_import.py tests/data_ingest/test_service.py -q
# 11 passed
.venv/bin/pytest tests/task_triggers tests/service/test_task_trigger_api.py tests/personal_space -q
# 28 passed
git diff --check
# passed
```

Regression coverage includes P2-9 chat-only routing, Open-Meteo weather execution, clarification pending preservation, and saved asset trigger manual fire.

## Real Environment

- `.env` loaded.
- `SKILLSMP_API_KEY`: present.
- `SKILLSMP_API_BASE`: `https://skillsmp.com`.
- `SKILLSMP_AUTH_SCHEME`: `Bearer`.
- LLM: real DeepSeek config from `config/config.toml` and `.env`; validation call returned `p2-10-llm-ok`.
- Network: sandboxed network was blocked first; validation was rerun with elevated real network.

## Scenario 1: Real Remote Success

- User input: `weather forecast for San Diego tomorrow`.
- Route type: first-level acquisition, remote-only validation path.
- Pending state: remote confirmation was represented by explicit `remote_confirmation=confirm`.
- Remote source: SkillsMP.
- Successful candidate:
  - `source_ref`: `https://github.com/tnez/dot-agents/tree/main/skills/examples/get-weather`
  - installed skill id: `weather_forecast_get-weather`
  - identity result: matched concrete source child and installed manifest/parsed skill.
  - selected command: command-backed `wttr.in` weather command from installed `SKILL.md`.
  - verification output summary: JSON weather payload with `current_condition` from wttr.in.
  - status: `remote_install`
  - execution verified: true
  - mock/demo/help/placeholder/unrelated output: not detected.
- Subsequent invocation:
  - inputs: `query=weather forecast for San Diego tomorrow`, `city=San Diego`
  - result: success, status `completed`, returned real wttr.in weather data.
- Cleanup: removed `skills/user/weather_forecast_get-weather`.

## Scenario 2: Real Structured Failures

The same real SkillsMP source was used to verify that bad candidates do not become successful capabilities:

- `https://github.com/archibate/dotfiles-opencode/tree/main/skills/weather`
  - status: `failed`
  - error_code: `remote_install_failed`
  - reason: no concrete source-ref child matched an importable executable skill after tightened child selection.
- `https://github.com/e3python/wiggum-sandbox/tree/main/.github/skills/weather-fetch`
  - status: `failed`
  - error_code: `skills_add_failed` in the final run; earlier runs also showed `semantic_mismatch` when fixed San Diego output was used for a Shanghai request.
  - result: not registered as `remote_install`.
- `https://github.com/adamrdrew/claude-code-patterns/tree/master/skill-discovery/.claude/skills/get-local-weather`
  - installed skill id: `weather_forecast_get-local-weather`
  - status: `failed`
  - error_code: `execution_verification_failed`
  - output summary: structured JSON with `"error": true` and data corruption reason.
  - result: not registered as `remote_install`.
- `https://github.com/amkessler/nicar2026_skills_in_codex_claude/tree/main/.claude/skills/weather-forecast`
  - installed skill id: `weather_forecast_weather-forecast`
  - status: `failed`
  - error_code: `command_not_found`
  - result: not registered as `remote_install`.

## Installed Mismatch

The live validation exposed a real mismatch class before the final fix: a broad weather source path could select a different child skill such as `weather-fetch`. The final implementation now requires concrete GitHub tree child-path matching before ranking semantic terms. Deterministic automated coverage verifies that `weather_forecast` cannot select `weather-fetch`, and mismatches return `installed_skill_mismatch` or bounded install failure instead of `remote_install`.

## Dependency Flow

Automated coverage passed for:

- `dependency_confirmation_required` pending.
- ambiguous reply preserving pending state.
- rejection returning structured cancellation/failure.
- dependency install failure returning `dependency_install_failed`.
- confirmed dependency installation resuming verification.
- `/api/chat` streaming and non-streaming not bypassing dependency confirmation.
- P2-5/P2-8 continuation preserving remote/dependency failure evidence.

Real dependency search used SkillsMP queries:

- `agent-browser browser automation`
- `browser data acquisition`
- `playwright browser skill`

Real candidates found included `agent-browser`, `vercel-browser-agent-browser`, `data-acquisition`, `browser-import`, `qa-browser-data-collector`, and `playwright-skill`. No safe real dependency success was claimed: live candidates either described workflow/reference skills or required broader toolchain/browser setup beyond the P2-10 allowlisted dependency gate. This remains covered by deterministic automated tests.

## Chat And Continuation

Automated tests validate `/api/chat` first-level route, streaming route, remote confirmation continuation, dependency confirmation continuation, auto-compose continuation, and P2-8 complex fallback failure evidence. The live remote validation used the same acquisition public API and real provider/LLM/network path; no mock remote source was used for final remote-provider acceptance.

## Closeout Revalidation: Documentation-Style CLI Placeholder

The post-submit real reuse check exposed one P2-10 blocker: the installed `get-weather` skill used documentation-style bash `LOCATION` in `curl "wttr.in/LOCATION?format=j1"`. The first verification accepted it because the execution report echoed `city=San Diego`, even though the command output was not location-specific. The closeout fix now:

- substitutes bounded CLI placeholders such as `LOCATION`, `CITY`, `DESTINATION`, `QUERY`, and `KEYWORD` from confirmed execution inputs before invoking command-backed skills;
- treats unresolved uppercase CLI placeholders as verification failures when they cannot be substituted;
- validates required location semantics against actual step output instead of report input echo.

Revalidation with real network after the fix:

- acquisition status: `remote_install`
- installed skill: `weather_forecast_get-weather`
- selected command: `curl "wttr.in/San+Diego?format=j1"`
- execution verified: true
- identity match: true
- output: real wttr.in JSON with `nearest_area.areaName=San Diego`
- direct subsequent invocation: completed successfully, `LOCATION` no longer appears in the execution report.

## Cleanup

Removed validation-created user skills:

- `skills/user/weather_forecast_get-weather`
- `skills/user/weather_forecast_get-local-weather`
- `skills/user/weather_forecast_weather-fetch`
- `skills/user/weather_forecast_weather-forecast`
- `skills/user/weather_forecast_controlled-weather-forecast-skill`

No `.env`, logs, workspace runtime artifacts, temporary remote skills, or mock skills are staged for commit.

## Non-Blocker Follow-Ups

- Broader remote provider/package quality governance belongs to P4 identity/Market governance because it requires trust, review, scoring, and provider policy outside this P2-10 runtime gate.
- Real dependency marketplace success remains source-dependent; P2-10 now enforces confirmation/install/resume semantics and documents the live search results without claiming a fabricated success.
