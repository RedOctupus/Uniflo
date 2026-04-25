# Quickstart: P2-10 Remote Skill Install And Dependency Execution Closeout

## Automated Validation

```bash
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py -q
.venv/bin/pytest tests/skill_library/test_skill_sources.py -q
.venv/bin/pytest tests/skill_library/test_auto_composition.py -q
.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q
.venv/bin/pytest tests/service/test_api_startup_import.py tests/data_ingest/test_service.py -q
.venv/bin/pytest tests/task_triggers tests/service/test_task_trigger_api.py tests/personal_space -q
git diff --check
```

## Real Validation Setup

Load `.env` and use real network, real LLM, and real SkillsMP settings:

- `SKILLSMP_API_KEY`
- `SKILLSMP_API_BASE`
- `SKILLSMP_AUTH_SCHEME`
- current real LLM configuration

If sandboxed network or credentials block validation, rerun with escalated execution in the real local environment.

## Real Scenarios To Record

1. Remote search hit -> user confirm -> install -> identity match -> execution verification -> `remote_install` with `execution_verified=true` -> one subsequent usable call.
2. Remote search hit but installed mismatch -> `installed_skill_mismatch` and no success registration.
3. Dependency confirmation -> ambiguous reply does not install -> reject cancels -> confirm installs dependencies -> verification resumes.
4. `/api/chat` natural first-level route -> remote confirmation -> install/dependency/verification -> user-visible success or structured failure.
5. P2-5/P2-8 complex fallback -> remote/dependency pending -> resume remaining acquisition/assembly/candidate confirmation or structured failure.
6. P2-9 regressions: chat-only, Tianjin Open-Meteo weather, clarification continuation, saved asset trigger manual fire.

## 2026-04-25 Validation Outcome

- Real SkillsMP and real DeepSeek LLM validation completed with elevated network after sandbox networking blocked the first attempt.
- Real successful remote install: `https://github.com/tnez/dot-agents/tree/main/skills/examples/get-weather` installed as `weather_forecast_get-weather`, passed identity matching and execution verification, and completed one subsequent real invocation.
- Real failed candidates were preserved as structured failures: `remote_install_failed`, `skills_add_failed`, `execution_verification_failed`, and `command_not_found`.
- Dependency flow has deterministic automated coverage. Real SkillsMP dependency searches found browser/agent-browser candidates, but no safe dependency success case was claimed.
- Validation-created user skills were removed before commit.

## Validation Report Required Fields

- user input
- route type, pending state, status
- classifier source and whether LLM was actually called
- remote source, source_ref, package, selected command
- dependency need, confirmation, install result
- installed skill id, manifest, identity match result
- verification command and bounded output summary
- `execution_verified`
- mock/demo/help/placeholder/unrelated output assessment
- error code and recoverability
- cleanup performed
- non-blocker follow-ups and why they are outside P2-10
