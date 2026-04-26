# Implementation Plan: P2-6A Natural-language Second-level Routing

**Branch**: `016-natural-language-skill-routing` | **Date**: 2026-04-25 | **Spec**: [spec.md](./spec.md)  
**Input**: Feature specification from `/specs/016-natural-language-skill-routing/spec.md`

## Summary

Implement P2-6A as a skill-lifecycle-owned natural-language routing service. The service classifies user input into chat-only, first-level route, second-level route, or clarification-required outcomes. For second-level routes, it searches personal-space assets first, local second-level definitions second, returns confirmation-gated candidates on hit, and calls the completed P2-5 `auto_compose_second_level_skill` public API on local miss. Runtime and API surfaces remain thin adapters, and the main agent prompt/tool collection gains route guidance without implementing P2-6B execution or P2-7 triggers.

## Technical Context

**Language/Version**: Python 3.12+, Markdown  
**Primary Dependencies**: Pydantic, pytest, FastAPI, existing `modules.skill_lifecycle.public_api`, existing `modules.personal_space.public_api`, existing P2-5 auto-composition service  
**Storage**: Existing local second-level definition files under `skills/second_level/`; existing personal-space SQLite store under `workspace/`  
**Testing**: pytest focused P2-6A tests, existing P2-5/P2-2/P2-3/P2-4/014 regressions, import/startup checks, real API/chat validation  
**Target Platform**: Local OpenUniflo backend/runtime environment  
**Project Type**: Layered Python backend service with runtime tool and FastAPI adapters  
**Performance Goals**: Route classification and local search remain synchronous and bounded to local metadata scans; no remote second-level or Market calls  
**Constraints**: Do not implement P2-6B/C, P2-7, P3 memory/recommendation/learning, or P4 Market/identity; do not bypass P2-5; do not execute second-level candidates before user confirmation; preserve current dirty docs  
**Scale/Scope**: One shared schema module, one skill-lifecycle routing service, public API export, runtime tool, main-agent tool registration and prompt guidance, thin API endpoint, focused tests/docs/spec artifacts

## Constitution Check

- **Product positioning**: Pass. The feature directly improves user-intent intake and routes toward reusable Skills and execution chains while preserving governance.
- **Reference boundary**: Pass. The plan reuses Uniflo P2 artifacts and roadmap docs. No external project design is copied.
- **Spec readiness**: Pass. The spec defines scope, non-goals, prioritized scenarios, workflow, failure behavior, governance, and measurable criteria.
- **Governance-sensitive scope**: Pass. The feature affects cross-module Skill orchestration and main interaction; the requirements checklist is complete and no clarification markers remain.
- **Incremental delivery**: Pass. Work splits into contracts, service/search/fallback, adapters/prompt, tests, and validation.
- **Validation**: Pass. Automated and real validation cover each scenario, existing regressions, imports, and failure blockers.

## Project Structure

### Documentation (this feature)

```text
specs/016-natural-language-skill-routing/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── natural-language-routing-public-api.md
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
├── orchestration/
│   ├── api/api.py
│   ├── agents/manus.py
│   ├── prompts/manus.py
│   └── runtime/tools/skill_registry.py
└── personal_space/
    └── public_api.py

tests/
├── skill_library/
│   └── test_natural_language_routing.py
├── personal_space/
│   └── test_personal_space_api.py
└── service/
    └── test_api_startup_import.py
```

**Structure Decision**: Keep routing in `modules/skill_lifecycle` because it owns local second-level definitions, P2-5 fallback choreography, and skill lifecycle public API. Use `modules.personal_space.public_api` only for personal asset lookup. Keep orchestration runtime/API/agent changes as thin adapters and guidance.

## Complexity Tracking

No constitution violations are introduced.

## Phase 0: Research

See [research.md](./research.md).

Key decisions:

- Use deterministic classification/scoring for the minimum implementation, with injectable classifier/scorer seams for tests and later LLM improvement.
- Search personal-space assets first and enrich them through `load_second_level_skill`; skip stale assets safely.
- Search local second-level definitions by reading `skills/second_level/*/definition.json` through Pydantic validation.
- Represent all second-level hits and P2-5 fallback outputs as confirmation-gated candidates.
- Call P2-5 public API with `auto_save=false` by default so P2-6A does not save/execute as a confirmed user action.

## Phase 1: Design & Contracts

See [data-model.md](./data-model.md), [contracts/natural-language-routing-public-api.md](./contracts/natural-language-routing-public-api.md), and [quickstart.md](./quickstart.md).

Design outputs:

- `NaturalLanguageRouteRequest`
- `NaturalLanguageRouteResult`
- `NaturalLanguageRouteFailure`
- `NaturalLanguageRouteExplanationStep`
- `SecondLevelRouteCandidate`
- `RouteConfirmationGate`

Agent context update:

- Update `AGENTS.md` spec-kit pointer to `specs/016-natural-language-skill-routing/plan.md`.
- Keep `.specify/feature.json` aligned with `specs/016-natural-language-skill-routing`.

## Implementation Strategy

### Increment 1: Contracts And Service Shell

- Add shared Pydantic route contracts and enums.
- Add route public API export from `modules.skill_lifecycle.public_api`.
- Add a routing service with injectable personal-space list, definition load, local definition root, and P2-5 fallback callables.

### Increment 2: Classification And Local Search

- Add deterministic classifier and scoring helpers.
- Search personal-space assets before local definitions.
- Score metadata and return confirmation-gated candidates.
- Keep pure chat and first-level route paths side-effect-free.

### Increment 3: P2-5 Fallback And Adapters

- On second-level local miss, call `auto_compose_second_level_skill`.
- Convert successful or partial P2-5 outputs into an auto-composed pending candidate.
- Add runtime tool `natural_language_interaction_route`.
- Add thin `POST /api/interaction/route` endpoint.
- Register the routing tool in the main agent tool collection and update prompt guidance.

### Increment 4: Tests, Docs, And Validation

- Add focused tests for classification, personal-space hit, local hit, fallback, runtime tool, tool collection, and API endpoint.
- Update roadmap/docs and quickstart evidence.
- Run required regressions, import checks, and real validation.

## Validation Plan

Automated:

```bash
.venv/bin/pytest tests/skill_library/test_natural_language_routing.py -q
.venv/bin/pytest tests/skill_library/test_auto_composition.py -q
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py tests/skill_library/test_skill_sources.py tests/skill_library/test_second_level_skill.py -q
.venv/bin/pytest tests/personal_space -q
.venv/bin/pytest tests/service/test_api_startup_import.py -q
.venv/bin/python -c "import modules.skill_lifecycle.public_api; import modules.orchestration.runtime.tools.skill_registry; import apps.api.main"
```

Real validation:

1. Start the local API.
2. Call `/api/interaction/route` with pure chat input and verify `chat_only`.
3. Call `/api/interaction/route` with a simple first-level need and verify `first_level_route`.
4. Call `/api/interaction/route` with a natural-language need matching an existing personal/local second-level skill and verify candidates plus confirmation gate.
5. Call `/api/interaction/route` with a local-miss complex reusable need and verify real P2-5 LLM fallback returns a pending auto-composed candidate or records exact blocker details.
6. Verify the main agent tool collection includes `natural_language_interaction_route` and `/api/chat` has route guidance.

### Re-check Constitution After Design

Pass. The design stays bounded to P2-6A, preserves module ownership, uses existing P2 public APIs, keeps adapters thin, and excludes confirmation execution, triggers, memory, recommendation, identity, and Market.
