# Implementation Plan: P2-6D Natural-Language Provider And Renderer Closeout

**Branch**: `019-p2-6d-natural-provider-renderer` | **Date**: 2026-04-25 | **Spec**: [spec.md](./spec.md)  
**Input**: Feature specification from `/specs/019-p2-6d-natural-provider-renderer/spec.md`

## Summary

P2-6D closes the remaining usability and authenticity gaps in the P2-6 main interaction. It adds schema-validated, state-aware dialog intent, natural-language parameter extraction, real-provider-first weather fallback, richer candidate presentation, and user-facing execution rendering while preserving P2-6B/P2-6C confirmation, execution, save, and adjustment boundaries.

## Technical Context

**Language/Version**: Python 3.12+, Markdown  
**Primary Dependencies**: Pydantic, pytest, FastAPI, existing OpenUniflo LLM runtime, existing P2-2/P2-3/P2-5/P2-4 public APIs, existing Open-Meteo weather connector  
**Storage**: Existing local skill files under `skills/`, existing chat session metadata store, existing personal-space SQLite store, existing execution artifacts  
**Testing**: pytest service and skill-library regressions, personal-space regressions, API startup import test, real `/api/chat` non-streaming and streaming validation  
**Target Platform**: Local OpenUniflo backend/runtime environment  
**Project Type**: Layered Python backend service with FastAPI adapters and runtime tools  
**Performance Goals**: Intent/extraction/rendering summaries are bounded; deterministic fallback avoids blocking chat flow when LLM is unavailable  
**Constraints**: Preserve P2-1 through P2-6C behavior; no P2-7 triggers, P3 memory, recommendation, learning, Market, identity, remote second-level search, or formal first-level renderer skill; never report mock execution as real-provider validation success  
**Scale/Scope**: Shared schemas, orchestration chat continuation, skill acquisition/provider policy, natural-language routing candidate presentation, data-ingest provider metadata, tests, docs, and validation evidence

## Constitution Check

- **Product positioning**: Pass. The feature directly improves user-intent intake, skill-backed execution, traceability, and governance.
- **Reference boundary**: Pass. No external project concept is copied.
- **Spec readiness**: Pass. Spec defines goal, scope, scenarios, workflow, dependencies, constraints, failure behavior, and measurable acceptance criteria.
- **Governance-sensitive scope**: Pass. The feature affects skill orchestration, provenance, source disclosure, and auditability; the requirements checklist is complete.
- **Incremental delivery**: Pass. Work splits into schemas/classifiers, parameter extraction, provider policy, presentation, rendering, tests, docs, and validation.
- **Validation**: Pass. Automated and real validation cover each user scenario and high-risk fallback behavior.

## Project Structure

### Documentation (this feature)

```text
specs/019-p2-6d-natural-provider-renderer/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── natural-provider-renderer.md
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
├── skill_lifecycle/
│   └── skill_registry/
│       ├── acquisition_service.py
│       └── natural_language_routing_service.py
└── data_ingest/
    └── core/
        └── connectors.py

tests/
├── service/
├── skill_library/
└── personal_space/
```

**Structure Decision**: Keep user-session and pending-state orchestration in `modules.orchestration.api`; keep skill/provider acquisition and candidate metadata in `modules.skill_lifecycle`; keep shared contracts in `shared/schemas`; keep data provider truth in `modules.data_ingest`.

## Complexity Tracking

No constitution violations are introduced.

## Phase 0: Research

See [research.md](./research.md).

Key decisions:

- Use schema-validated optional LLM decisions for dialog intent, parameter extraction, and rendering, with deterministic fallbacks as the mandatory safety path.
- Interpret dialog replies by pending state, not globally.
- Use explicit provider/source metadata helpers instead of trying to infer trust solely from candidate text.
- Use `open_meteo`/`http_open_meteo` as weather fallback defaults and gate mock behind explicit development allowance.
- Add an orchestration-level renderer in this slice while preserving the first-level renderer skill as follow-up.

## Phase 1: Design & Contracts

See [data-model.md](./data-model.md), [contracts/natural-provider-renderer.md](./contracts/natural-provider-renderer.md), and [quickstart.md](./quickstart.md).

Design outputs:

- Dialog intent, parameter extraction, rendered result, and candidate presentation schemas.
- Pending-state continuation behavior for candidate, input, parameter, remote/dependency, post-execution, and adjustment states.
- Provider/mock policy for acquisition fallback and candidate presentation.
- User-facing execution renderer contract.
- Real validation scenarios for non-streaming and streaming `/api/chat`.

Agent context update:

- Update `AGENTS.md` spec-kit pointer to `specs/019-p2-6d-natural-provider-renderer/plan.md`.
- Keep `.specify/feature.json` aligned with `specs/019-p2-6d-natural-provider-renderer`.

## Implementation Strategy

### Increment 1: Contracts And Helpers

- Extend `shared.schemas.natural_language_routing` with dialog intent, parameter extraction, rendered result, and candidate presentation contracts.
- Add deterministic helpers for provider/source/risk summaries and safe fallback decisions.

### Increment 2: Chat Intent And Parameter Extraction

- Route all pending-state replies through state-aware intent decisions.
- Replace parameter collection with natural-language extraction over original input, current reply, required inputs, and candidate context.
- Preserve missing-input prompts and explicit execution confirmation.

### Increment 3: Provider Policy And Candidate Presentation

- Change weather fallback creation to real provider by default.
- Prevent implicit mock fallback unless explicitly enabled.
- Add provider/source/risk metadata and user-visible candidate summaries.

### Increment 4: Execution Renderer And Review Loop

- Render second-level execution output into concise user-facing text with source, limitations, and artifacts.
- Preserve raw execution evidence in metadata.
- Keep save/end/adjustment flow intact and state-aware.

### Increment 5: Tests, Docs, And Validation

- Add focused tests for parameter extraction, intent, provider policy, presentation, renderer, and regressions.
- Update architecture docs, followups, roadmap/matrices, skill README policy references, and quickstart evidence.
- Run automated suites and real `/api/chat` validation with real LLM/provider attempt; request escalated retry on network/provider blockers.

## Validation Plan

Automated:

```bash
.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py -q
.venv/bin/pytest tests/skill_library/test_natural_language_routing.py -q
.venv/bin/pytest tests/skill_library/test_second_level_skill.py -q
.venv/bin/pytest tests/skill_library/test_auto_composition.py -q
.venv/bin/pytest tests/personal_space -q
.venv/bin/pytest tests/service/test_api_startup_import.py -q
```

Real validation:

1. Start the local API with configured real LLM credentials/environment.
2. Drive non-streaming `/api/chat` through natural weather request, candidate confirmation, extracted parameters, execution confirmation, rendered result, save, and personal-space list/detail.
3. Drive streaming `/api/chat` through the same confirmation and execution path to post-execution review or save.
4. Drive adjustment path through clothing-advice request, adjusted candidate, confirmation, re-execution, and rendering.
5. Drive first-level weather route and verify it does not generate mock as real success.
6. If real network, LLM, or provider fails, retry with escalated real-network permissions; record concrete blocker if still failing.

### Re-check Constitution After Design

Pass. The design preserves product positioning, explicit high-risk confirmations, traceable provider/source metadata, existing P2 boundaries, and measurable validation.
