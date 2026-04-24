# Implementation Plan: P2-6C Post-Execution Save Adjustment Loop

**Branch**: `018-post-execution-review` | **Date**: 2026-04-25 | **Spec**: [spec.md](./spec.md)  
**Input**: Feature specification from `/specs/018-post-execution-review/spec.md`

## Summary

Implement P2-6C as a bounded continuation of the P2-6B natural-language execution loop. After confirmed second-level execution, `/api/chat` will store a post-execution review pending state instead of ending immediately. Follow-up user input can explicitly save the reusable second-level skill to personal space, end without saving, or request an adjusted candidate generated through existing P2-5 auto-composition and routed back through P2-6B confirmation and execution.

## Technical Context

**Language/Version**: Python 3.12+, Markdown  
**Primary Dependencies**: Pydantic, pytest, FastAPI, existing P2-3 `execute_second_level_skill`, existing P2-4 personal-space public API, existing P2-5 `auto_compose_second_level_skill`  
**Storage**: Existing SQLite chat session metadata for pending state; existing personal-space SQLite store for assets; existing local second-level definition files  
**Testing**: pytest service, personal-space, and skill-library tests; real `/api/chat` validation with real LLM/network attempt  
**Target Platform**: Local OpenUniflo backend/runtime environment  
**Project Type**: Layered Python backend service with FastAPI adapters  
**Performance Goals**: Post-execution state handling is bounded metadata processing; save/end paths avoid LLM calls; adjustment only calls existing P2-5 path on explicit user request  
**Constraints**: Preserve P2-6B routing behavior; do not add P2-7 triggers, P3 memory/recommendation/learning, P4 identity/Market, vector DB, remote second-level search, or complex versioning; never mock real LLM/network success  
**Scale/Scope**: Shared schemas, one chat pending-state extension, personal-space save integration, P2-5 adjustment reuse, focused tests/docs/spec artifacts

## Constitution Check

- **Product positioning**: Pass. The feature turns executed user intent into reusable personal capability or an adjusted retry while preserving traceability and governed skill boundaries.
- **Reference boundary**: Pass. No external project behavior is copied.
- **Spec readiness**: Pass. Scope, non-goals, workflows, failure behavior, and measurable criteria are defined.
- **Governance-sensitive scope**: Pass. The feature affects skill orchestration and personal asset persistence; the spec checklist is complete and requires explicit user save confirmation.
- **Incremental delivery**: Pass. Work splits into schemas, post-execution pending state, save path, end path, adjustment path, streaming parity, tests, docs, and validation.
- **Validation**: Pass. Automated and real validation cover non-streaming, streaming, save, end, adjustment, personal-space lookup, and LLM/network blocker reporting.

## Project Structure

### Documentation (this feature)

```text
specs/018-post-execution-review/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── post-execution-review.md
├── checklists/
│   └── requirements.md
└── tasks.md
```

### Source Code (repository root)

```text
shared/schemas/
└── natural_language_routing.py

modules/
├── orchestration/
│   └── api/
│       └── chat_service.py
├── personal_space/
│   └── public_api.py
└── skill_lifecycle/
    └── public_api.py

tests/
├── service/
│   └── test_chat_natural_language_continuation.py
├── personal_space/
└── skill_library/
```

**Structure Decision**: Keep pending-state orchestration in `modules.orchestration.api`, reuse personal-space and skill-lifecycle public APIs, and keep shared contracts in `shared/schemas`.

## Complexity Tracking

No constitution violations are introduced.

## Phase 0: Research

See [research.md](./research.md).

Key decisions:

- Extend the existing chat-session metadata pending state instead of adding a new persistence layer.
- Use existing `modules.personal_space.public_api.save_second_level_skill_asset` for saves.
- Use existing P2-5 `auto_compose_second_level_skill(auto_save=false)` for minimum adjustment candidates when no formal revision mechanism exists.
- Reuse streaming conversion through `_chat_result_to_sse` by returning normal chat result dictionaries from the shared P2-6B/P2-6C handler.

## Phase 1: Design & Contracts

See [data-model.md](./data-model.md), [contracts/post-execution-review.md](./contracts/post-execution-review.md), and [quickstart.md](./quickstart.md).

Design outputs:

- Pending state additions for post-execution review and adjustment request.
- Save/end/adjust continuation contract for `/api/chat`.
- Personal-space save integration contract.
- Adjustment candidate generation contract.
- Real validation scenarios for non-streaming and streaming `/api/chat`.

Agent context update:

- Update `AGENTS.md` spec-kit pointer to `specs/018-post-execution-review/plan.md`.
- Keep `.specify/feature.json` aligned with `specs/018-post-execution-review`.

## Implementation Strategy

### Increment 1: Contracts

- Extend natural-language routing pending state types.
- Ensure pending metadata can carry execution summary, source candidate, source run, and adjustment note.

### Increment 2: Post-Execution Review

- Modify `_execute_pending_second_level()` to save review pending state after success or structured failure.
- Return a user-readable result summary and options to save, adjust, or end.

### Increment 3: Save And End Decisions

- Add post-execution pending handler for explicit save intent.
- Call personal-space save API and return asset summary or structured failure.
- Add explicit no-save/end handling that clears pending state without saving.

### Increment 4: Adjustment Loop

- Detect adjustment intent in post-execution pending state.
- Build an adjusted need from original input, candidate context, inputs, execution summary, and adjustment note.
- Call P2-5 auto-composition with `auto_save=false`.
- Store the adjusted candidate as normal candidate confirmation pending state.

### Increment 5: Tests, Docs, And Validation

- Add focused service tests for post-execution review, save, end, adjustment, and streaming parity.
- Run required P2 regression suites.
- Update roadmap, matrices, architecture docs, and quickstart evidence.
- Run real `/api/chat` validation with real LLM/network attempt and record blockers honestly.

## Validation Plan

Automated:

```bash
.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q
.venv/bin/pytest tests/personal_space -q
.venv/bin/pytest tests/skill_library/test_natural_language_routing.py -q
.venv/bin/pytest tests/skill_library/test_second_level_skill.py -q
.venv/bin/pytest tests/skill_library/test_auto_composition.py -q
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py -q
.venv/bin/pytest tests/service/test_api_startup_import.py -q
```

Real validation:

1. Start the local API.
2. Drive non-streaming `/api/chat` through second-level candidate confirmation, parameter confirmation, execution, post-execution review, save, personal-space list/detail, and later personal-space routing hit.
3. Drive streaming `/api/chat` through execution into post-execution review and then save or end.
4. Drive adjustment path through dissatisfaction text, adjusted candidate generation, confirmation, and execution.
5. Record whether real LLM classifier succeeded; if not, request escalated real-network retry and record exact blocker.

### Re-check Constitution After Design

Pass. The design preserves Uniflo module ownership, keeps personal-space saves explicit, reuses existing public APIs, and excludes P2-7/P3/P4 scope.
