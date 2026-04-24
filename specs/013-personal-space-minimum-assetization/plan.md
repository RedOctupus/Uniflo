# Implementation Plan: P2-4 Personal Space Minimum Assetization

**Branch**: `013-personal-space-minimum-assetization` | **Date**: 2026-04-24 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/013-personal-space-minimum-assetization/spec.md`

## Summary

Implement a local personal-space module that stores user-owned reusable second-level skill asset instances. Each personal asset validates and references an existing P2-3 executable second-level skill definition from `modules.skill_lifecycle`; it never turns a completed run result into a reusable skill. The slice adds shared contracts, a personal-space public API/service/store, minimal orchestration API/runtime adapters, docs, tests, and real-scene validation while preserving P2-1/P2-2/P2-3/P2-4A behavior.

## Technical Context

**Language/Version**: Python 3.12+, Markdown  
**Primary Dependencies**: Pydantic, pytest, FastAPI route layer, existing `modules.skill_lifecycle.public_api`, existing P2-3 second-level schemas/results  
**Storage**: Local personal-space-owned SQLite store under `workspace/` by default, injectable path for tests  
**Testing**: pytest focused personal-space tests, skill lifecycle regressions, data_ingest regressions, startup/import checks, real provider/network attempt  
**Target Platform**: Local OpenUniflo backend/runtime environment on macOS/Linux  
**Project Type**: Layered Python backend service with runtime tool wrappers and docs/spec-kit artifacts  
**Performance Goals**: Local CRUD remains synchronous and bounded; list/detail/save should avoid remote calls and only load the referenced local second-level definition during save/execute validation  
**Constraints**: No Market, Scheduler, full second-level retrieval, auto orchestration, memory/recommendation, P1 rewrite, data_ingest expansion, or workflow_store domain expansion  
**Scale/Scope**: One new core module, shared contracts, minimal API/tool adapters, docs, tests, and validation for a local personal second-level asset loop

## Constitution Check

- **Product positioning**: Pass. The feature converts verified skill execution capability into a reusable user-owned asset while preserving traceability and governance.
- **Reference boundary**: Pass. Hermes personal space is adapted only into a local Uniflo personal asset loop; Market, memory, recommendations, and scheduling are excluded.
- **Spec readiness**: Pass. Goal, scope, non-goals, scenarios, workflow, failures, governance, and measurable outcomes are explicit.
- **Governance-sensitive scope**: Pass. The spec covers cross-module Skill provenance and ownership boundaries; requirements checklist is complete.
- **Incremental delivery**: Pass. Work splits into contracts/store, save/manage, execute adapter, docs, tests, and validation.
- **Validation**: Pass. Automated and real-environment validation cover save, manage, execute, disabled failure, regressions, imports, and provider/network blockers.

## Project Structure

### Documentation (this feature)

```text
specs/013-personal-space-minimum-assetization/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── personal-space-public-api.md
├── checklists/
│   └── requirements.md
└── tasks.md
```

### Source Code (repository root)

```text
docs/
└── architecture/
    ├── feature_breakdown_by_module.md
    ├── module_ownership.md
    └── module_public_interfaces.md

modules/
├── orchestration/
│   ├── api/
│   └── runtime/tools/
├── personal_space/
│   ├── README.md
│   ├── __init__.py
│   ├── public_api.py
│   ├── service.py
│   └── store.py
└── skill_lifecycle/
    └── README.md

shared/schemas/
└── personal_space.py

tests/
├── personal_space/
├── service/
├── skill_library/
└── data_ingest/
```

**Structure Decision**: Create `modules/personal_space` because the feature owns user personal reusable asset instances. Keep `skill_lifecycle` responsible for reusable second-level skill definitions and execution. Keep orchestration thin and do not add personal-space domain logic to `data_ingest` or `audit_trace`.

## Phase 0: Research

See [research.md](./research.md).

## Phase 1: Design & Contracts

See [data-model.md](./data-model.md), [contracts/personal-space-public-api.md](./contracts/personal-space-public-api.md), and [quickstart.md](./quickstart.md).

### AGENTS Context

- Update `AGENTS.md` spec-kit pointer to `specs/013-personal-space-minimum-assetization/plan.md`.
- Keep `.specify/feature.json` aligned with `specs/013-personal-space-minimum-assetization`.

## Implementation Strategy

### Increment 1: Contracts and module shell

- Add shared Pydantic contracts for personal second-level assets, requests, results, status, and failures.
- Add `modules/personal_space` with README, public API, service, and personal-space-owned local store.

### Increment 2: Save and manage assets

- Implement save/list/detail/update/disable/delete with `user_id` filtering.
- Validate `source_second_level_skill_id` with `load_second_level_skill` before save.
- Reject missing, inactive, disabled, or malformed referenced second-level definitions without persistence.

### Increment 3: Execute and adapters

- Implement `execute_second_level_skill_asset` by loading the active personal asset and delegating to `execute_second_level_skill`.
- Add minimal orchestration API/runtime tool adapters; document old `/assets/second_level_skill` routes as legacy compatibility.

### Increment 4: Validation and docs

- Add focused personal-space tests and regression/import tests.
- Update architecture docs, module README, roadmap status, and spec-kit artifacts.
- Attempt the real provider/network flow and record exact blockers if credentials/network/provider access fails.

## Validation Plan

### Automated Validation

```bash
.venv/bin/pytest tests/personal_space -q
.venv/bin/pytest tests/skill_library/test_creation_framework.py tests/skill_library/test_skill_acquisition.py tests/skill_library/test_skill_sources.py tests/skill_library/test_second_level_skill.py -q
.venv/bin/pytest tests/data_ingest/test_service.py tests/service/test_data_ingest_fetch_tool.py tests/service/test_api_startup_import.py -q
.venv/bin/python -c "import modules.personal_space.public_api; import modules.skill_lifecycle.public_api; import modules.data_ingest; import modules.orchestration.runtime.tools.skill_registry; import apps.api.main"
```

### Real-Scene Validation

1. Load configured environment and attempt a natural-language P2-2 first-level acquisition or confirmation path.
2. If remote provider credentials/network fail, record the stage and use an existing runnable first-level skill for the remaining local validation.
3. Assemble and execute a P2-3 second-level skill.
4. Save the resulting `second_level_skill_id` into personal space.
5. Verify list/detail return the saved asset and source reference.
6. Execute the personal asset and verify the delegated P2-3 execution result.
7. Disable the asset and verify execution is blocked before delegation.

### Re-check Constitution After Design

Pass. The design remains bounded to local personal-space minimum assetization, preserves module ownership, proves reusable second-level skill references, and excludes Market, Scheduler, retrieval, auto orchestration, memory, recommendation, and P1 rewrites.
