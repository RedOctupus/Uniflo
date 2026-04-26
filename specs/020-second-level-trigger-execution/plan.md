# Implementation Plan: P2-7 Second-Level Trigger Execution

**Branch**: `020-second-level-trigger-execution` | **Date**: 2026-04-25 | **Spec**: [spec.md](./spec.md)  
**Input**: Feature specification from `/specs/020-second-level-trigger-execution/spec.md`

## Summary

Implement P2-7 as a bounded local trigger system for already saved personal-space second-level skill assets. The implementation adds a task-trigger schema, a dedicated `modules/task_triggers` service and SQLite store, API and runtime-tool adapters, and a minimal `/api/chat` confirmation flow. Trigger firing delegates to the existing P2-4 personal-space execution API, which in turn delegates to the P2-3 second-level skill execution path.

## Technical Context

**Language/Version**: Python 3.12+, Markdown  
**Primary Dependencies**: Pydantic, pytest, FastAPI, SQLite, existing P2-3 `execute_second_level_skill`, existing P2-4 `execute_second_level_skill_asset`, existing P2-6D chat pending-state helpers  
**Storage**: Local SQLite trigger store under `workspace/`; existing personal-space SQLite store; existing second-level run/artifact stores  
**Testing**: pytest unit, service, API, personal-space, skill-library, startup regressions; real `/api/chat` validation with real LLM/network/provider attempt  
**Target Platform**: Local OpenUniflo backend/runtime environment  
**Project Type**: Layered Python backend service with FastAPI adapters and runtime tools  
**Performance Goals**: Deterministic tick processes due triggers in bounded batches; lifecycle operations avoid LLM calls; chat trigger parsing remains lightweight and confirmation-gated  
**Constraints**: Preserve P2-1 through P2-6D behavior; no P3 memory/recommendation/learning, no Market/identity, no remote second-level retrieval, no distributed scheduler, no full event condition engine, no formal first-level renderer skill, no mock validation success  
**Scale/Scope**: Shared schemas, `modules/task_triggers`, API routes, runtime tools, minimal chat integration, tests, docs/spec artifacts, and validation evidence

## Constitution Check

- **Product positioning**: Pass. The feature turns saved user capability into controlled automatic execution while preserving skill execution chains, traceability, and governance.
- **Reference boundary**: Pass. No external project behavior is copied.
- **Spec readiness**: Pass. Scope, non-goals, workflows, state transitions, dependencies, failure behavior, and measurable outcomes are defined.
- **Governance-sensitive scope**: Pass. This affects long-running execution and skill orchestration; the spec quality checklist is complete and explicit confirmation/control states are required.
- **Incremental delivery**: Pass. Work splits into trigger contracts/store/service, API lifecycle, due execution, runtime tools, chat integration, docs, and validation.
- **Validation**: Pass. Automated and real validation cover trigger lifecycle, execution, structured failures, chat confirmation, regressions, and mock pollution.

## Project Structure

### Documentation (this feature)

```text
specs/020-second-level-trigger-execution/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── task-triggers.md
├── checklists/
│   └── requirements.md
└── tasks.md
```

### Source Code (repository root)

```text
shared/schemas/
└── task_triggers.py

modules/
├── task_triggers/
│   ├── __init__.py
│   ├── public_api.py
│   ├── service.py
│   └── store.py
└── orchestration/
    ├── api/
    │   ├── api.py
    │   └── chat_service.py
    └── runtime/tools/
        └── skill_registry.py

tests/
├── task_triggers/
│   └── test_task_trigger_service.py
└── service/
    ├── test_task_trigger_api.py
    └── test_chat_natural_language_continuation.py
```

**Structure Decision**: Put trigger business logic in `modules/task_triggers` because it owns trigger lifecycle and scheduler tick semantics. Keep personal space as the asset owner, skill lifecycle as the executor, and orchestration as API/chat/runtime adapters only.

## Complexity Tracking

No constitution violations are introduced.

## Phase 0: Research

See [research.md](./research.md).

Key decisions:

- Use a dedicated local trigger module instead of extending legacy background jobs.
- Store triggers in a local SQLite table under `workspace/`.
- Implement deterministic one-shot/daily/weekly next-run calculation only.
- Delegate execution to `execute_second_level_skill_asset`.
- Keep natural-language trigger management small, stateful, and confirmation-gated.

## Phase 1: Design & Contracts

See [data-model.md](./data-model.md), [contracts/task-triggers.md](./contracts/task-triggers.md), and [quickstart.md](./quickstart.md).

Design outputs:

- Trigger schema and failure/result contracts.
- Lifecycle and due-run API contract.
- Runtime tool input/output contract.
- Minimal chat pending-state contract for trigger create/control confirmation.
- Real validation scenarios for Open-Meteo personal-space trigger execution.

Agent context update:

- Update `AGENTS.md` spec-kit pointer to `specs/020-second-level-trigger-execution/plan.md`.
- Keep `.specify/feature.json` aligned with `specs/020-second-level-trigger-execution`.

## Implementation Strategy

### Increment 1: Trigger Contracts And Store

- Add shared trigger schemas, status enums, schedule models, execution result models, and failure models.
- Add SQLite persistence with list/detail/create/update/delete and due-trigger queries.

### Increment 2: Trigger Service And Execution

- Implement validation, next-run calculation, lifecycle operations, manual fire, and `run_due_triggers`.
- Execute through personal-space public API and persist run id, artifacts, summary, last run time, next run time, and errors.

### Increment 3: API And Runtime Tools

- Add `/task-triggers` routes as thin adapters over `modules.task_triggers.public_api`.
- Add runtime tools in the existing skill registry tool collection for agent/API use.

### Increment 4: Chat Integration

- Add minimal deterministic trigger intent detection in `/api/chat`.
- Store trigger confirmation pending state and require explicit confirmation before create/pause/resume/disable.
- Ask for missing or ambiguous asset, time, frequency, trigger, or inputs instead of guessing.

### Increment 5: Tests, Docs, And Validation

- Add focused trigger service/API/chat tests.
- Update roadmap, capability matrices, and architecture closeout.
- Run required regressions, mock pollution check, and real Open-Meteo validation or record blockers after escalated retry.

## Validation Plan

Automated:

```bash
.venv/bin/pytest tests/task_triggers tests/service/test_task_trigger_api.py -q
.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q
.venv/bin/pytest tests/personal_space -q
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py tests/skill_library/test_second_level_skill.py tests/skill_library/test_auto_composition.py tests/skill_library/test_natural_language_routing.py -q
.venv/bin/pytest tests/service/test_api_startup_import.py -q
rg -n '"adapter_name"\s*:\s*"mock"|mock-weather|mock weather' skills/user skills/second_level
```

Real validation:

1. Start the local API with `.env` loaded.
2. Use real `/api/chat` and real LLM to create or hit a Shanghai weather second-level skill and save it to personal space.
3. Create a one-shot trigger by API or confirmed natural language.
4. Manual fire or run due triggers.
5. Verify execution goes through personal-space/P2-3 path and records run id, summary, artifact refs, and `provider=open_meteo`.
6. Verify `last_run_at`, `next_run_at`, `last_result_summary`, pause/resume behavior, disabled asset failure, and streaming `/api/chat stream:true` P2-6D regression.
7. If real LLM/network/Open-Meteo fails, request escalated retry and record the concrete blocker instead of substituting mock success.

### Re-check Constitution After Design

Pass. The design stays inside P2, preserves personal-space and skill-lifecycle ownership, keeps automatic execution user-controlled and traceable, and excludes P3, Market, remote second-level retrieval, distributed scheduler, and mock validation success.
