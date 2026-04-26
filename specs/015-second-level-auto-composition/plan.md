# Implementation Plan: P2-5 Second-level Skill Automatic Composition And Save

**Branch**: `015-second-level-auto-composition` | **Date**: 2026-04-24 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/015-second-level-auto-composition/spec.md`

## Summary

Implement P2-5 as a skill-lifecycle-owned automatic composition service that turns a natural-language need into a formal, executable, reusable second-level skill. The service uses the configured real LLM path to produce a bounded composition plan, reuses P2-2 first-level acquisition for every required first-level skill, assembles through P2-3, validates by executing through P2-3, and saves through P2-4 personal space when requested. The result contract includes explanation, validation evidence, save decision, and bounded failures. Runtime/API adapters remain thin and the slice explicitly excludes P2-6 triggers, P2-7 local second-level retrieval, memory, scheduler, identity, and Market work.

## Technical Context

**Language/Version**: Python 3.12+  
**Primary Dependencies**: Pydantic, pytest, FastAPI route layer, existing `modules.skill_lifecycle.public_api`, existing `modules.personal_space.public_api`, existing `modules.orchestration.runtime.llm_impl.LLM`  
**Storage**: Existing P2-3 second-level definition files under `skills/second_level/`; existing P2-4 personal-space SQLite store under `workspace/`  
**Testing**: pytest focused skill-lifecycle tests, personal-space/API adapter tests, existing P2-1/P2-2/P2-3/P2-4/014 regressions, import/startup checks, real LLM/SkillsMP validation notes  
**Target Platform**: Local Python backend / FastAPI service  
**Project Type**: Layered backend with thin runtime tool and API adapters  
**Performance Goals**: Local reuse path must not add remote calls beyond P2-2 policy; composition is synchronous and bounded by LLM/acquisition/execution calls; no background scheduling  
**Constraints**: Must stay inside P2-5; do not implement P2-6/P2-7/P3/P4; do not bypass P2-2 confirmation/usability gates; do not save failed validation; do not expose raw provider payloads, secrets, stack traces, or unrestricted paths  
**Scale/Scope**: Additive contracts, one new skill lifecycle service, public API export, thin runtime/API adapters, focused tests, docs/spec artifacts, and validation runbook

## Constitution Check

- **Product positioning**: Pass. The feature turns user intent into a reusable skill/execution chain with traceable validation and governance.
- **Reference boundary**: Pass. Existing P2 artifacts are reused as Uniflo-native contracts; no external project blueprint is copied.
- **Spec readiness**: Pass. The spec defines goal, scope, non-goals, scenarios, workflow, dependencies, failures, and measurable criteria.
- **Governance-sensitive scope**: Pass. The feature affects skill orchestration and cross-module provenance; the requirements checklist is complete and no unresolved clarification remains.
- **Incremental delivery**: Pass. Work splits into contracts, planner/service workflow, save/adapter integration, docs, tests, and real validation.
- **Validation**: Pass. Automated and real-environment validation cover success, failures, explanation, regressions, imports, and provider blockers.

## Project Structure

### Documentation (this feature)

```text
specs/015-second-level-auto-composition/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── second-level-auto-composition-public-api.md
├── checklists/
│   └── requirements.md
└── tasks.md
```

### Source Code (repository root)

```text
shared/schemas/
└── second_level_auto_composition.py

modules/
├── skill_lifecycle/
│   ├── public_api.py
│   └── skill_registry/
│       └── auto_composition_service.py
├── personal_space/
│   └── public_api.py
└── orchestration/
    ├── api/api.py
    └── runtime/tools/skill_registry.py

tests/
├── skill_library/
│   └── test_auto_composition.py
├── personal_space/
│   └── test_personal_space_api.py
└── service/
    └── test_api_startup_import.py
```

**Structure Decision**: Keep automatic composition in `modules/skill_lifecycle` because it owns skill lifecycle composition and must reuse acquisition/assembly/execution contracts. Keep personal asset save logic in `modules/personal_space`. Keep orchestration runtime and API layers as adapters only. Add shared schemas under `shared/schemas` because callers need stable request/result/failure contracts.

## Complexity Tracking

No constitution violations are introduced.

## Phase 0: Research

See [research.md](./research.md).

Key decisions:

- Use the existing `LLM().ask(...)` path for real composition planning, with injected planner dependency in tests.
- Use P2-2 `acquire_first_level_skill` for first-level supply and stop on pending remote/dependency confirmation.
- Use P2-3 `assemble_second_level_skill` and `execute_second_level_skill`; do not build definitions or execute first-level skills directly.
- Use P2-4 `save_second_level_skill_asset` only after execution validation succeeds.

## Phase 1: Design & Contracts

See [data-model.md](./data-model.md), [contracts/second-level-auto-composition-public-api.md](./contracts/second-level-auto-composition-public-api.md), and [quickstart.md](./quickstart.md).

Design outputs:

- `SecondLevelAutoCompositionRequest`
- `SecondLevelCompositionPlan`
- `SecondLevelCompositionExplanationStep`
- `SecondLevelSaveDecision`
- `SecondLevelAutoCompositionResult`
- `SecondLevelAutoCompositionFailure`

Agent context update:

- Update `AGENTS.md` spec-kit pointer to `specs/015-second-level-auto-composition/plan.md`.
- Keep `.specify/feature.json` aligned with `specs/015-second-level-auto-composition`.

## Implementation Strategy

### Increment 1: Contracts

- Add shared Pydantic contracts and enum stages/statuses for planning, acquisition, assembly, validation, save, pending, and failure.
- Export the schema from `shared/schemas/__init__.py` only if existing schema exports require it.

### Increment 2: Service

- Add `SecondLevelAutoCompositionPlanner` that calls real LLM and parses compact JSON into `SecondLevelCompositionPlan`.
- Add `SecondLevelAutoCompositionService` with injectable planner/acquire/assemble/execute/save callables for deterministic tests.
- Enforce stop/save behavior: pending acquisition stops before assembly; assembly failure stops before execution; execution failure stops before save; save failure preserves definition/validation evidence.
- Bound all error details and explanation metadata.

### Increment 3: Public API And Adapters

- Add `auto_compose_second_level_skill` to `modules.skill_lifecycle.public_api`.
- Add runtime tool `second_level_skill_auto_compose_create`.
- Add `POST /second-level-skills/auto-compose` if current API imports remain startup-safe.

### Increment 4: Tests And Docs

- Add focused P2-5 tests and adapter tests.
- Update roadmap/current facts and skill lifecycle docs.
- Update quickstart with automated and real validation commands.

## Validation Plan

Automated:

```bash
.venv/bin/pytest tests/skill_library/test_auto_composition.py -q
.venv/bin/pytest tests/skill_library/test_creation_framework.py tests/skill_library/test_skill_acquisition.py tests/skill_library/test_skill_sources.py tests/skill_library/test_second_level_skill.py -q
.venv/bin/pytest tests/personal_space -q
.venv/bin/pytest tests/data_ingest/test_service.py tests/service/test_data_ingest_fetch_tool.py tests/service/test_api_startup_import.py -q
.venv/bin/python -c "import modules.skill_lifecycle.public_api; import modules.orchestration.runtime.tools.skill_registry; import apps.api.main"
```

Real validation:

1. Load `.env` and use configured real LLM to compose a second-level skill from a natural-language need.
2. Validate local first-level reuse at minimum.
3. If the scenario requires remote first-level acquisition, attempt real SkillsMP search/install using `SKILLSMP_API_KEY`, `SKILLSMP_API_BASE`, and `SKILLSMP_AUTH_SCHEME`; retry with escalation on sandbox/network failure.
4. Execute the generated second-level skill through P2-3.
5. Save to personal space and verify list/detail/execute.
6. If real LLM or remote provider is blocked, record env presence, target, stage, error type, and escalation status; do not mark mock success as real success.

### Re-check Constitution After Design

Pass. The design is spec-first, bounded to P2-5, preserves module ownership, uses existing P2 contracts for first-level supply/second-level execution/personal-space save, and excludes triggers, local second-level retrieval, memory, recommendation, identity, and Market.
