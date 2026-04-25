# Implementation Plan: P2-11 Closeout Bugfix - Unified First-Level Skill Policy Path

**Branch**: `025-llm-agent-policy` | **Date**: 2026-04-26 | **Spec**: [spec.md](./spec.md)  
**Input**: Closeout bugfix for `/specs/025-llm-agent-policy/spec.md`

## Summary

This closeout removes the remaining `/api/chat` weather-specific first-level shortcut and makes every first-level route use one path: LLM-agent policy normalization, P2-2 acquisition, runnable Skill verification, generic Skill execution, structured rendering, and policy/provider evidence. It also makes complex second-level missing-capability failures recoverable instead of terminal, while preserving provider safety guardrails and P2-10 remote/dependency confirmation semantics.

## Technical Context

**Language/Version**: Python 3.12+, Markdown  
**Primary Dependencies**: FastAPI, Pydantic, pytest, existing LLM runtime, chat service, Skill lifecycle, Skill execution engine, data-ingest, task-trigger, personal-space, and remote Skill acquisition services
**Storage**: Existing chat session metadata, local Skill registry files, personal-space SQLite store, task-trigger SQLite store, execution artifacts, and validation report files  
**Testing**: pytest service, skill-library, data-ingest, task-trigger, personal-space, startup regressions, `git diff --check`, real API/LLM/provider validation  
**Target Platform**: Local OpenUniflo backend/runtime environment  
**Project Type**: Layered Python backend service with React/Vite frontend present but not materially changed  
**Performance Goals**: Keep policy and execution calls bounded by existing timeouts; preserve deterministic guardrails when LLM/provider is unavailable
**Constraints**: No new `026-*` spec, P2-12 dataflow, P2-13 renderer Skill, P3 memory/recommendation/learning, P4 identity/Market, full provider rewrite, or hardcoded validation prompts/cities/providers
**Scale/Scope**: Closeout only for P2-11 mainline first-level policy execution, evidence, second-level recoverable failure, docs, tests, real validation, and cleanup

## Constitution Check

- **Product positioning**: Pass. The closeout improves Uniflo's natural-language intent-to-usable-result path through Skills, data access, traceability, and governance.
- **Reference boundary**: Pass. Spec Kit remains workflow governance only; no external implementation is copied.
- **Spec readiness**: Pass. The existing P2-11 spec covers policy behavior; this plan narrows the bugfix to residual first-level and recoverable second-level gaps.
- **Governance-sensitive scope**: Pass. The change affects Skill orchestration, provider/tool execution, mutation gates, provenance, and auditability; tests and real validation are defined.
- **Incremental delivery**: Pass. Work splits into spec artifact updates, first-level execution unification, evidence coverage, second-level recoverable pending, tests, validation, cleanup, and commit.
- **Validation**: Pass. Required automated and real validations cover each affected route and failure mode.

## Project Structure

### Documentation (this feature)

```text
specs/025-llm-agent-policy/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── validation-report.md
├── contracts/
│   └── llm-agent-policy.md
├── checklists/
│   └── requirements.md
└── tasks.md
```

### Source Code (repository root)

```text
modules/
├── orchestration/
│   ├── api/chat_service.py
│   └── skill_runtime/
│       ├── input_normalization.py
│       ├── llm_agent_policy.py
│       └── tools.py
├── skill_lifecycle/skill_registry/
│   ├── acquisition_service.py
│   └── auto_composition_service.py
└── data_ingest/core/connectors.py

tests/
├── service/
├── skill_library/
├── data_ingest/
├── task_triggers/
└── personal_space/
```

**Structure Decision**: Keep the policy service and Skill execution ownership in existing orchestration and Skill lifecycle modules. Do not add a new slice, package, renderer, Market, memory, or recommendation subsystem.

## Complexity Tracking

No constitution violations are introduced.

## Phase 0: Research

See [research.md](./research.md). Existing decisions remain valid:

- Treat LLM-agent output as an untrusted structured proposal.
- Use policy evidence for both successful decisions and guardrail fallback.
- Keep deterministic code as guardrails and provider safety, not as main business understanding.

Closeout-specific decision:

- First-level weather, local-life, travel, local Skills, remote Skills, and P2-1-created Skills all enter the same P2-2 acquisition and generic Skill execution path. Open-Meteo is a provider-backed local Skill/source, not a chat-service branch.

## Phase 1: Design & Contracts

See [data-model.md](./data-model.md), [contracts/llm-agent-policy.md](./contracts/llm-agent-policy.md), and [quickstart.md](./quickstart.md).

Closeout additions:

- `/api/chat` first-level responses must include acquisition, execution, rendered result, and policy evidence for every runnable acquisition status.
- P2-5 missing first-level capability failures must produce a recoverable pending state with required, covered, and missing capability areas plus continuation choices.
- Metadata must honestly identify `llm_agent`, `fallback`, or `deterministic_guardrail`; no path may claim LLM success when it used fallback.

### Re-check Constitution After Design

Pass. The closeout remains within P2-11, removes residual hardcoded first-level mainline behavior, keeps mutation gates explicit, preserves provenance, and excludes P2-12/P2-13/P3/P4 scope.

## Implementation Strategy

### Increment 1: Spec Artifacts

- Update this plan, tasks, quickstart, validation report, and any relevant follow-up docs for the closeout.
- Do not create a new feature directory.

### Increment 2: Unified First-Level Execution

- Remove the `_is_weather_data_request()` -> `_execute_first_level_weather()` mainline branch.
- Have `_start_first_level_acquisition()` always call P2-2 acquisition with policy-normalized verification inputs.
- Add a generic post-acquisition execution helper that loads the acquired Skill by `skill_id`, maps inputs through policy using the manifest/input schema, executes through `SkillEngineExecuteTool`, applies provider/tool safety checks, and renders with existing structured rendering.
- Preserve remote/dependency pending confirmation before any install, dependency action, or execution.

### Increment 3: Evidence And Recoverability

- Add policy evidence to chat-only, first-level local/remote/create/failure, second-level candidate, P2-5 fallback failure, and trigger clarification/confirmation metadata.
- Add recoverable second-level missing-capability pending with continuation choices: continue remote search, use covered capabilities in degraded mode, or cancel.

### Increment 4: Tests, Real Validation, Cleanup

- Add mechanism-based tests for unified first-level routing, no weather shortcut, generic non-weather Skill path, recoverable second-level failure, and evidence coverage.
- Run all required automated validations.
- Run real `.env` `/api/chat` validation with real LLM and provider/network; record scenario inputs, metadata/evidence summary, and conclusions.
- Remove validation-created user Skills, second-level Skills, personal assets, triggers, logs, and runtime artifacts before `speckit-git-commit`.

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

1. Load `.env` and start `/api/chat` with real LLM/provider settings.
2. Validate chat-only, first-level weather, first-level local-life/travel, complex second-level/P2-5 missing capability, trigger clarification/confirmation, and cleanup checks using natural language.
3. Confirm weather and Meituan/default capabilities are reached through acquisition/execution evidence, not chat-service hardcoded branches.
4. Record policy source, model/provider, confidence, normalized inputs, safety blocks, fallback reason, acquisition/execution evidence, pending states, provider/source evidence, and cleanup outcome.
