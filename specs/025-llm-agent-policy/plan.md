# Implementation Plan: P2-11 Closeout Continuation - Clean-Env Weather + Recoverable Auto-Compose Failure

**Branch**: `025-llm-agent-policy` | **Date**: 2026-04-26 | **Spec**: [spec.md](./spec.md)
**Input**: Continuation closeout bugfix for `/specs/025-llm-agent-policy/spec.md`

## Summary

This continuation fixes two P2-11 closeout blockers found during clean-environment real validation. First, a weather request with empty `skills/user` must still use the unified first-level route and hit a stable provider-backed Open-Meteo local/default Skill rather than entering remote install confirmation. Second, P2-5 `FIRST_LEVEL_ACQUISITION_FAILED` must retain structured evidence through routing so `/api/chat` can return recoverable `auto_compose_capability_choice` pending instead of terminal failure with no pending state.

## Technical Context

**Language/Version**: Python 3.12+, Markdown
**Primary Dependencies**: FastAPI, Pydantic, pytest, existing LLM runtime, chat service, Skill lifecycle, Skill registry, Skill execution engine, data-ingest, Open-Meteo connector, task-trigger, personal-space
**Storage**: Existing local Skill registry roots (`skills/default`, `skills/user`), `skills/second_level`, chat session metadata, personal-space/task-trigger SQLite stores, ignored runtime logs/artifacts
**Testing**: pytest service, skill-library, data-ingest, task-trigger, personal-space, startup regressions, `git diff --check`, real `/api/chat` validation with `.env`
**Target Platform**: Local OpenUniflo backend/runtime environment
**Project Type**: Layered Python backend service with existing frontend untouched
**Performance Goals**: Preserve existing first-level/auto-compose timeout behavior and avoid extra LLM/provider calls beyond the existing unified policy/acquisition/execution path
**Constraints**: No new `026-*` spec, no P2-12 dataflow linkage, no P2-13 renderer Skill, no P3/P4 scope, no chat-service weather branch, no prompt/city-specific hacks, no mock/demo success
**Scale/Scope**: Two blocker fixes plus docs/tests/real validation/cleanup only

## Constitution Check

- **Product positioning**: Pass. The fix preserves Uniflo's natural-language Skill orchestration and real provider result path.
- **Reference boundary**: Pass. No external implementation blueprint is copied; Spec Kit remains workflow governance only.
- **Spec readiness**: Pass. Existing P2-11 spec covers policy, evidence, provider honesty, and P2 regression requirements; this plan narrows to closeout blocker continuation.
- **Governance-sensitive scope**: Pass. Changes affect Skill acquisition, routing failure recovery, metadata evidence, and real validation, with explicit tests.
- **Incremental delivery**: Pass. Work is limited to stable default weather capability, recoverable P2-5 failure propagation, docs, validation, cleanup, and commit.
- **Validation**: Pass. Required automated and real validation commands are listed.

## Project Structure

```text
skills/default/
├── meituan-travel/
└── open-meteo-weather/        # new stable provider-backed first-level Skill

modules/skill_lifecycle/skill_registry/
└── natural_language_routing_service.py

modules/orchestration/api/
└── chat_service.py

tests/
├── service/
└── skill_library/
```

**Structure Decision**: Put the stable weather capability in `skills/default` so P2-2 local registry/acquisition can find it in a clean user-skill environment. Keep `/api/chat` generic and route all first-level execution through acquisition/execution.

## Complexity Tracking

No constitution violations are introduced.

## Phase 0: Research

Existing inspection confirmed:

- `skills/default` only contains `meituan-travel`; clean `skills/user` has no weather local hit.
- `acquire_first_level_skill()` searches local, then remote, then create fallback; a remote weather candidate can preempt create fallback and trigger remote confirmation.
- `SkillFactory`/`SkillCreationService` already generate valid Open-Meteo first-level Skills through `data_ingest_fetch`, so a checked-in default Skill can use the same generic runtime contract.
- Natural-language routing currently converts `SecondLevelAutoCompositionFailure` into `NaturalLanguageRouteFailure`, preserving only `stage/details` and losing full `plan/acquisition_results` before chat can create recoverable pending.

Closeout continuation decisions:

- Use a checked-in default Open-Meteo Skill instead of changing `/api/chat` or making remote ordering special for weather.
- Preserve P2-5 failure payload via `NaturalLanguageRouteResult.fallback_result`, then let chat's existing `_handle_auto_compose_chat_result()` build pending recovery.

## Phase 1: Design & Contracts

- Add `skills/default/open-meteo-weather` as a local default Skill:
  - `platform=weather`, `category=forecast`, `adapter_name=open_meteo`.
  - `capabilities.domains=["weather"]`, `resources=["forecast"]`, `intents=["search"]`, `executable_modes=["single_skill_run"]`.
  - `skill.json` calls `data_ingest_fetch` with `platform=weather`, `category=forecast`, `query={{query}}`, `adapter_name=open_meteo`, and no mock config.
- Update natural-language routing fallback failure handling:
  - Return a `NaturalLanguageRouteResult` with `route_type=second_level_route`, `fallback_result=<SecondLevelAutoCompositionFailure>`, and existing classification/evidence when P2-5 fails.
  - Preserve `plan`, `acquisition_results`, `definition`, `validation`, and `explanation` through `fallback_result`.
- Update chat route handling:
  - If route result has failed `fallback_result`, call `_handle_auto_compose_chat_result()` instead of terminal route failure.
  - Strengthen `_auto_compose_missing_capability_choice_pending()` to build minimal required/covered/missing capability evidence from `plan`, `acquisition_results`, `details`, `explanation`, and original user input.

### Re-check Constitution After Design

Pass. The continuation stays inside P2-11, removes clean-env validation blockers, preserves confirmation gates and evidence, and does not introduce P2-12/P2-13/P3/P4 scope.

## Implementation Strategy

1. Update Spec Kit artifacts for this continuation.
2. Add mechanism tests for clean-env default weather acquisition and recoverable auto-compose failure propagation.
3. Add stable `skills/default/open-meteo-weather`.
4. Preserve P2-5 failure payload through natural-language routing and route it to chat's recoverable pending handler.
5. Harden missing-capability metadata construction for partial payloads.
6. Run automated validation, real `.env` validation, cleanup, `git diff --check`, and commit through `speckit-git-commit`.

## Validation Plan

Automated:

```bash
.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q
.venv/bin/pytest tests/service/test_data_ingest_fetch_tool.py tests/service/test_skill_runtime_input_normalization.py -q
.venv/bin/pytest tests/data_ingest/test_service.py -q
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py -q
.venv/bin/pytest tests/skill_library/test_auto_composition.py -q
.venv/bin/pytest tests/skill_library/test_natural_language_routing.py tests/skill_library/test_second_level_skill.py -q
.venv/bin/pytest tests/task_triggers tests/service/test_task_trigger_api.py tests/personal_space -q
.venv/bin/pytest tests/service/test_api_startup_import.py -q
git diff --check
```

Real validation:

1. Confirm `skills/user` and `skills/second_level` contain no temporary validation Skills.
2. Start `/api/chat` with real `.env`, real LLM, and real provider/network.
3. Validate:
   - `查一下上海明天天气` returns success through first-level acquisition/execution, not remote confirmation.
   - `我下个月想带孩子去苏州玩两天，帮我安排一个包含天气、景点门票、餐饮和住宿建议的行程。` either enters candidate/parameter/execution path or `auto_compose_capability_choice` pending; never terminal failed/null pending.
   - `帮我找北京故宫附近适合带孩子吃饭和玩的地方` hits `skills/default/meituan-travel` through acquisition/execution.
   - `每天早上8点帮我运行这个上海天气能力` enters trigger clarification, persists pending, and does not mutate.
4. Clean validation-created Skills, second-level Skills, personal assets, triggers, and runtime artifacts before commit.
