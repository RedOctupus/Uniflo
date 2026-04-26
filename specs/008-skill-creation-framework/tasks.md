# Tasks: Skill Creation Framework + Controlled First-level Skill Sample

**Input**: Design documents from `/specs/008-skill-creation-framework/`  
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/creation-framework.md, quickstart.md

**Constitution Gate**: `plan.md` confirms product positioning, reference boundary, implementation readiness, incremental delivery, and validation gates for this slice.

**Tests**: Tests are required for this feature because the spec explicitly requires framework success/failure, compatibility, eligibility, and execution verification coverage.

**Organization**: Tasks are grouped by user story so the framework foundation, controlled sample proof, and docs/validation boundary can each be implemented and validated independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g. `[US1]`, `[US2]`, `[US3]`)

## Phase 1: Setup (Shared Context)

**Purpose**: Align the feature context and additive schema surface before implementation.

- [x] T001 Align active feature context in `.specify/feature.json` and `AGENTS.md`
- [x] T002 Review existing skill creation, registry, eligibility, and runtime touchpoints in `modules/data_ingest/skill_registry/` and `modules/orchestration/skill_runtime/` against `specs/008-skill-creation-framework/plan.md`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Add the shared contracts and framework scaffolding that every user story depends on.

**⚠️ CRITICAL**: No user story work should begin until this phase is complete.

- [x] T003 Add additive creation framework schemas in `shared/schemas/skill_creation.py`
- [x] T004 Export the new creation schemas through `shared/schemas/__init__.py` and any existing public schema boundary files that need them
- [x] T005 Add the new creation service module scaffold in `modules/data_ingest/skill_registry/creation_service.py`
- [x] T006 Update `modules/data_ingest/skill_registry/__init__.py` and `modules/data_ingest/public_api.py` with a formal creation framework entrypoint

**Checkpoint**: Shared contracts and service entrypoint exist; user story implementation can begin.

---

## Phase 3: User Story 1 - Create Through One Formal Framework (Priority: P1) 🎯 MVP

**Goal**: Provide one formal controlled first-level skill creation workflow with structured success and structured failure semantics.

**Independent Test**: A caller can submit a valid or invalid controlled creation request and receive the expected `SkillCreationResult` or `SkillCreationFailure` without manually chaining helper calls.

### Tests for User Story 1

- [x] T007 [P] [US1] Add request validation and structured failure tests in `tests/skill_library/test_creation_framework.py`
- [x] T008 [P] [US1] Add duplicate-target and stage-classification tests in `tests/skill_library/test_creation_framework.py`

### Implementation for User Story 1

- [x] T009 [US1] Refactor `modules/data_ingest/skill_registry/factory.py` so `SkillFactory` builds controlled-template bundles with minimum capability/source metadata instead of owning the full lifecycle result
- [x] T010 [US1] Extend `modules/data_ingest/skill_registry/registry.py` with any additive registration summary or helper behavior needed by the creation framework while preserving existing registry compatibility
- [x] T011 [US1] Implement request validation, bundle build orchestration, registration orchestration, and structured failure mapping in `modules/data_ingest/skill_registry/creation_service.py`
- [x] T012 [US1] Wire the creation service into the public module boundary in `modules/data_ingest/public_api.py` and any required init exports

**Checkpoint**: The repository has one formal creation framework that can process controlled requests and return structured success/failure objects.

---

## Phase 4: User Story 2 - Prove the Framework With a Controlled First-level Sample (Priority: P2)

**Goal**: Prove the framework is real by creating and verifying a controlled `weather/forecast` Mock DataResult skill end-to-end.

**Independent Test**: The controlled sample is created under `skills/user/`, recognized by the registry, passes local eligibility, and succeeds through minimal execution verification.

### Tests for User Story 2

- [x] T013 [P] [US2] Add success-path coverage for controlled sample creation, registry recognition, and created file inventory in `tests/skill_library/test_creation_framework.py`
- [x] T014 [P] [US2] Expand eligibility/runnable compatibility assertions in `tests/skill_library/test_skill_sources.py`
- [x] T015 [P] [US2] Expand bundle/manifest compatibility assertions in `tests/skill_library/test_factory.py`
- [x] T016 [P] [US2] Add execution verification success and failure-path coverage in `tests/skill_library/test_creation_framework.py`

### Implementation for User Story 2

- [x] T017 [US2] Implement controlled sample defaults and verification input handling in `modules/data_ingest/skill_registry/creation_service.py`
- [x] T018 [US2] Reuse `modules/data_ingest/skill_registry/sources/local.py` and `modules/orchestration/skill_runtime/tools.py` from the creation framework to perform eligibility and execution verification
- [x] T019 [US2] Add any additive runtime/result handling needed to assert `DataResult@v1` verification evidence in `modules/data_ingest/skill_registry/creation_service.py` and related schema modules

**Checkpoint**: The controlled sample proves `create -> register -> eligibility -> execution verification` through the new framework.

---

## Phase 5: User Story 3 - Lock the Boundary and Validation Story (Priority: P3)

**Goal**: Document the controlled-sample boundary, real-scene validation, and what remains deferred to later P2/P3 slices.

**Independent Test**: A maintainer can read the updated docs and quickstart, run the documented validation steps, and understand exactly what P2-1 implements versus what remains deferred.

### Tests for User Story 3

- [x] T020 [P] [US3] Add or update assertions in `tests/skill_library/test_creation_framework.py` that enforce bounded failure output and non-goals where practical

### Implementation for User Story 3

- [x] T021 [US3] Update `skills/README.md` with the formal creation framework and controlled-sample explanation
- [x] T022 [US3] Add a design/usage document for the creation framework boundary in `docs/architecture/skill_creation_framework.md`
- [x] T023 [US3] Finalize `specs/008-skill-creation-framework/quickstart.md` with the real-scene validation record and explicit non-goals

**Checkpoint**: Documentation, real-scene validation instructions, and slice boundaries are explicit and repository-visible.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Complete verification, regression protection, and final delivery hygiene.

- [x] T024 Fix the `P2-1` import/startup regression in `modules/orchestration/skill_runtime/tools.py` and any strictly necessary adjacent imports without expanding scope
- [x] T025 Add a lightweight startup non-regression import test in `tests/service/test_api_startup_import.py`
- [x] T024 Run targeted automated validation in `.venv/bin/pytest tests/skill_library/test_factory.py tests/skill_library/test_skill_sources.py tests/skill_library/test_creation_framework.py -q`
- [x] T025 Perform the documented real-scene validation for the controlled sample and record final observations in `specs/008-skill-creation-framework/quickstart.md`
- [x] T026 Fix any bugs found during automated or real-scene validation within `P2-1` scope and rerun the affected tests
- [x] T027 Mark completed tasks in `specs/008-skill-creation-framework/tasks.md` and prepare a focused commit covering the `008` feature changes
- [x] T028 Run startup non-regression checks with `.venv/bin/python -c "import modules.orchestration.skill_runtime.tools"` and `.venv/bin/python -c "import apps.api.main"`
- [x] T029 If environment permits, start `apps/api/main.py --host 127.0.0.1 --port 8001`, confirm boot is not broken by `P2-1`, and record whether any remaining failure is code- or environment-caused

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: Starts immediately
- **Foundational (Phase 2)**: Depends on Setup and blocks all story work
- **User Story 1 (Phase 3)**: Starts after Foundational and establishes the MVP framework
- **User Story 2 (Phase 4)**: Depends on User Story 1 because it uses the formal creation framework
- **User Story 3 (Phase 5)**: Depends on User Story 2 so docs and runbook match the implemented workflow
- **Polish (Phase 6)**: Depends on all desired user stories being complete and closes startup non-regression for the main app

### User Story Dependencies

- **US1**: No dependencies after foundation
- **US2**: Depends on US1 creation framework contract and service
- **US3**: Depends on US1 and US2 artifacts and validation behavior

### Within Each User Story

- Tests should be written or expanded before the corresponding implementation change
- Schema and builder changes should land before lifecycle orchestration changes
- Lifecycle orchestration should land before docs and final validation

### Parallel Opportunities

- T007 and T008 can run in parallel
- T013 through T016 can run in parallel
- T021 through T023 can run in parallel once behavior is stable

---

## Parallel Example: User Story 2

```bash
Task: "Add success-path coverage for controlled sample creation, registry recognition, and created file inventory in tests/skill_library/test_creation_framework.py"
Task: "Expand eligibility/runnable compatibility assertions in tests/skill_library/test_skill_sources.py"
Task: "Expand bundle/manifest compatibility assertions in tests/skill_library/test_factory.py"
Task: "Add execution verification success and failure-path coverage in tests/skill_library/test_creation_framework.py"
```

## Implementation Strategy

### MVP First

1. Finish the additive schemas and the formal creation service
2. Make one controlled request succeed with structured success/failure behavior
3. Prove the controlled sample can register, validate, and execute

### Incremental Delivery

1. Deliver US1 as the minimum formal framework
2. Deliver US2 as the acceptance proof that the framework is real
3. Deliver US3 plus final validation to lock the slice boundary for later P2 work
