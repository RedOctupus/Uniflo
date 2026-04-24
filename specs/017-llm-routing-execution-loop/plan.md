# Implementation Plan: P2-6B LLM-Assisted Routing And Execution Loop

**Branch**: `017-llm-routing-execution-loop` | **Date**: 2026-04-25 | **Spec**: [spec.md](./spec.md)  
**Input**: Feature specification from `/specs/017-llm-routing-execution-loop/spec.md`

## Summary

Implement P2-6B as a bounded continuation of P2-6A. Add a schema-validated LLM-assisted classifier that consumes local first-level, local second-level, personal-space, and pending-session capability summaries, with deterministic fallback on any unsafe output or call failure. Extend `/api/chat` from route-only responses into a minimal execution loop for candidate confirmation, required input completion, parameter confirmation, P2-3 second-level execution, P2-2 first-level acquisition, and clarification continuation.

## Technical Context

**Language/Version**: Python 3.12+, Markdown  
**Primary Dependencies**: Pydantic, pytest, FastAPI, existing `modules.orchestration.runtime.llm_impl.LLM`, existing P2-2/P2-3/P2-5 public APIs  
**Storage**: Existing local skill files under `skills/`; existing SQLite chat session tables under `workspace/`; existing personal-space store  
**Testing**: pytest unit/service tests, route regressions, API/chat tests, real `/api/chat` validation with real LLM/network attempt  
**Target Platform**: Local OpenUniflo backend/runtime environment  
**Project Type**: Layered Python backend service with FastAPI adapters and runtime tools  
**Performance Goals**: Capability summaries are bounded; deterministic fallback keeps `/api/chat` responsive when LLM is unavailable  
**Constraints**: Preserve P2-6A route API; do not implement P2-6C, P2-7, P3 memory/recommendation/learning, P4 Market/identity, vector DB, or remote second-level search; never report pending remote/dependency work as executed  
**Scale/Scope**: Shared schemas, one assisted routing/classification extension, one orchestration continuation service, `/api/chat` integration, focused tests/docs/spec artifacts

## Constitution Check

- **Product positioning**: Pass. The feature turns user intent into skill-backed results through governed routing, confirmation, execution, and trace metadata.
- **Reference boundary**: Pass. No external project behavior is copied.
- **Spec readiness**: Pass. Scope, non-goals, workflows, failures, dependencies, and measurable criteria are defined.
- **Governance-sensitive scope**: Pass. The spec checklist is complete; the feature affects skill orchestration and auditability but stays bounded.
- **Incremental delivery**: Pass. Work splits into contracts/classifier, orchestration state, first/second-level continuations, tests, docs, and validation.
- **Validation**: Pass. Automated and real validation cover classifier fallback, pending states, execution, and blocker reporting.

## Project Structure

### Documentation (this feature)

```text
specs/017-llm-routing-execution-loop/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── natural-language-continuation.md
├── checklists/
│   └── requirements.md
└── tasks.md
```

### Source Code (repository root)

```text
shared/schemas/
└── natural_language_routing.py

modules/
├── skill_lifecycle/
│   ├── public_api.py
│   └── skill_registry/
│       └── natural_language_routing_service.py
└── orchestration/
    ├── api/
    │   ├── api.py
    │   └── chat_service.py
    └── runtime/tools/
        └── skill_registry.py

tests/
├── skill_library/
├── personal_space/
└── service/
```

**Structure Decision**: Keep capability search and route classification in `modules.skill_lifecycle`; keep multi-turn chat pending-state orchestration in `modules.orchestration.api`; keep public contracts in `shared/schemas`.

## Complexity Tracking

No constitution violations are introduced.

## Phase 0: Research

See [research.md](./research.md).

Key decisions:

- Use the existing OpenUniflo LLM runtime for assisted classification, but keep deterministic heuristic classification as the required safety fallback.
- Represent classifier, parameter extraction, pending state, and continuation metadata in existing natural-language routing schemas.
- Store pending state in existing chat session metadata through a small store helper instead of adding a new persistence layer.
- Use current P2 public APIs: `acquire_first_level_skill`, `execute_second_level_skill`, and existing P2-5 fallback outputs.
- Keep user output natural-language first, with structured metadata attached to chat responses.

## Phase 1: Design & Contracts

See [data-model.md](./data-model.md), [contracts/natural-language-continuation.md](./contracts/natural-language-continuation.md), and [quickstart.md](./quickstart.md).

Design outputs:

- Assisted classification schemas and context summaries.
- Pending state and continuation schemas.
- Parameter extraction schemas.
- `/api/chat` continuation behavior contract.
- Real validation scenarios for `/api/chat`.

Agent context update:

- Update `AGENTS.md` spec-kit pointer to `specs/017-llm-routing-execution-loop/plan.md`.
- Keep `.specify/feature.json` aligned with `specs/017-llm-routing-execution-loop`.

## Implementation Strategy

### Increment 1: Contracts And Assisted Classifier

- Extend natural-language routing schemas.
- Add capability context collection for local first-level manifests, local second-level definitions, personal-space assets, and pending session summary.
- Add injectable LLM classifier with schema validation and deterministic fallback.

### Increment 2: Chat Pending-State Orchestration

- Add pending-state read/write helpers for chat session metadata.
- Process pending states before new classification.
- Return user-friendly responses plus structured metadata.

### Increment 3: Second-Level Confirmation And Execution

- Confirm local/personal/P2-5 candidates.
- Extract and complete required inputs.
- Confirm parameters and call `execute_second_level_skill`.
- Record classification, confirmation, parameter, and execution metadata.

### Increment 4: First-Level And Clarification Continuations

- Call P2-2 acquisition for first-level routes.
- Preserve remote/dependency pending confirmation states.
- Continue assisted classification after clarification replies.

### Increment 5: Tests, Docs, And Validation

- Add focused classifier and chat continuation tests.
- Update roadmap, matrices, architecture docs, and quickstart evidence.
- Run targeted and regression test suites.
- Run real `/api/chat` validation with real LLM/network attempt and record blockers honestly.

## Validation Plan

Automated:

```bash
.venv/bin/pytest tests/skill_library/test_natural_language_routing.py -q
.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py tests/skill_library/test_second_level_skill.py tests/skill_library/test_auto_composition.py -q
.venv/bin/pytest tests/personal_space -q
.venv/bin/pytest tests/service/test_api_startup_import.py -q
.venv/bin/python -c "import modules.skill_lifecycle.public_api; import modules.orchestration.api.chat_service; import apps.api.main"
```

Real validation:

1. Start the local API.
2. Use `/api/chat` for pure chat and verify no skill trigger.
3. Use `/api/chat` for a non-keyword first-level need and verify P2-2 acquisition metadata.
4. Use `/api/chat` for a complex second-level need matching local or personal capability; confirm, complete inputs, confirm parameters, and execute.
5. Use `/api/chat` for a local-miss complex need; verify P2-5 fallback candidate and the same execution loop.
6. Use `/api/chat` for a vague request; answer clarification and verify assisted reclassification.
7. Record at least one real LLM classifier decision, or exact sandbox/network/credential/proxy blocker after escalated retry.

### Re-check Constitution After Design

Pass. The design preserves Uniflo module ownership, keeps execution behind explicit confirmation, uses existing P2 public APIs, and excludes P2-6C/P2-7/P3/P4 work.
