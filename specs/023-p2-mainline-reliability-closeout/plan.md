# Implementation Plan: P2-9 Mainline Reliability Closeout

**Branch**: `023-p2-mainline-reliability-closeout` | **Date**: 2026-04-25 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/023-p2-mainline-reliability-closeout/spec.md`

## Summary

Close the P2 reliability gaps found during P2-8 real complex mainline validation. The implementation adds provider evidence checks, persistent clarification continuation, trigger downstream status propagation, trigger input hygiene, and structured recovery for unsupported non-tourism complex tasks without expanding P2 capability boundaries.

## Technical Context

**Language/Version**: Python 3.12+, Markdown  
**Primary Dependencies**: FastAPI, Pydantic, pytest, existing P2 skill lifecycle, personal-space, task-trigger, routing, and chat services  
**Storage**: Existing chat session metadata, personal-space SQLite store, task-trigger SQLite store, run/audit/artifact stores, local skill registry files  
**Testing**: pytest service, task-trigger, personal-space, skill-library, data-ingest, startup regressions, `git diff --check`, real API/LLM/provider validation  
**Target Platform**: Local OpenUniflo backend/runtime environment  
**Project Type**: Layered Python backend service with React/Vite frontend present but not materially changed  
**Performance Goals**: Keep reliability gates local and bounded; no additional remote calls except existing provider/LLM validation paths  
**Constraints**: No P2-10 remote install closeout, P2-11 dataflow, P2-12 dialog policy, P2-13 renderer, P3 memory/learning, or P4 identity/Market work  
**Scale/Scope**: Cross-module reliability patch covering chat routing, result rendering, trigger execution, shared schemas, docs, tests, and real validation report

## Constitution Check

- **Product positioning**: Pass. The feature directly protects Uniflo's intent-to-usable-result path through truthful data access, skill orchestration, traceability, and governance.
- **Reference boundary**: Pass. Spec Kit is used only as workflow governance; provider behavior is expressed as Uniflo-specific requirements.
- **Spec readiness**: Pass. The spec defines goal, scope, non-goals, user scenarios, workflow, failure behavior, dependencies, and measurable acceptance.
- **Governance-sensitive scope**: Pass. This changes cross-module skill execution, provenance, triggers, and pending state. A requirements checklist is complete.
- **Incremental delivery**: Pass. Work splits into provider policy, pending continuation, trigger evidence, non-tourism recovery, docs, and validation.
- **Validation**: Pass. Automated and real validation requirements are defined for every scenario.

## Project Structure

### Documentation (this feature)

```text
specs/023-p2-mainline-reliability-closeout/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── mainline-reliability.md
├── checklists/
│   └── requirements.md
└── tasks.md
```

### Source Code (repository root)

```text
modules/
├── orchestration/api/chat_service.py
├── skill_lifecycle/skill_registry/
│   ├── natural_language_routing_service.py
│   └── second_level_service.py
├── personal_space/service.py
└── task_triggers/service.py

shared/schemas/
├── natural_language_routing.py
├── personal_space.py
├── second_level_skill.py
└── task_triggers.py

tests/
├── service/test_chat_natural_language_continuation.py
├── service/test_task_trigger_api.py
├── task_triggers/test_task_trigger_service.py
├── personal_space/
└── skill_library/
```

**Structure Decision**: Keep chat/pending decisions in orchestration, provider and route evidence in skill lifecycle, saved input ownership in personal space, trigger truthfulness in task triggers, and shared wire shape in `shared/schemas`.

## Complexity Tracking

No constitution violations are introduced.

## Phase 0: Research

See [research.md](./research.md).

Key decisions:

- Treat mock/demo/empty provider output as failure in real mode.
- Persist all resumable chat states in session metadata.
- Determine trigger status from nested downstream execution evidence, not wrapper completion.
- Preserve trigger business inputs from saved asset evidence and parse only explicit overrides from trigger control text.
- For unsupported non-tourism complex tasks, return recoverable structured failure instead of generic chat or unrelated candidates.

## Phase 1: Design & Contracts

See [data-model.md](./data-model.md), [contracts/mainline-reliability.md](./contracts/mainline-reliability.md), and [quickstart.md](./quickstart.md).

Design outputs:

- Provider evidence shape for rendered execution and trigger status decisions.
- Pending interaction continuation contract shared by streaming/non-streaming chat.
- Trigger run evidence contract including partial/failed downstream details.
- Trigger input merge and hygiene rules.
- Real validation report format.

### Re-check Constitution After Design

Pass. The design stays within P2-9 reliability scope, keeps module ownership intact, preserves provenance, and excludes P2-10+ and P3/P4 work.

## Implementation Strategy

### Increment 1: Provider And Pending Safety

- Add provider evidence extraction and real-mode success guardrails.
- Ensure clarification pending is persisted and resumed with pending summary.
- Keep streaming and non-streaming chat using the same handler.

### Increment 2: Trigger Evidence And Input Hygiene

- Extend trigger run status to support partial/degraded evidence.
- Fail/partial trigger fire when nested downstream result fails, is empty, or reports provider errors.
- Use saved asset inputs first and allow only explicit overrides.

### Increment 3: Non-Tourism Recovery And Docs

- Route non-tourism complex unsupported tasks to structured failure or pending recovery.
- Update feature requirement status, follow-up docs, quickstart, and validation report.

## Validation Plan

Automated:

```bash
.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q
.venv/bin/pytest tests/task_triggers tests/service/test_task_trigger_api.py -q
.venv/bin/pytest tests/personal_space -q
.venv/bin/pytest tests/skill_library/test_auto_composition.py tests/skill_library/test_second_level_skill.py tests/skill_library/test_natural_language_routing.py tests/skill_library/test_skill_acquisition.py -q
.venv/bin/pytest tests/service/test_api_startup_import.py tests/data_ingest/test_service.py -q
git diff --check
```

Real validation:

1. Clean non-preset generated skill and runtime pollution while preserving `skills/default/*`.
2. Start API with `.env` and real LLM/provider.
3. Run chat-only, Tianjin weather, clarification continuation, Tianjin family tourism fallback, save-and-trigger, and non-tourism product-launch scenarios.
4. Record route type, pending state, status, classifier source, provider/source, mock status, generated ids, trigger run state, downstream steps, and acceptance result.
5. Fix any P2-9 blocker before commit.
