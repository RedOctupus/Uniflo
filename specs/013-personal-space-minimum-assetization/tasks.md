# Tasks: P2-4 Personal Space Minimum Assetization

**Input**: Design documents from `/specs/013-personal-space-minimum-assetization/`  
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

**Constitution Gate**: plan.md confirms product positioning, reference boundary, implementation readiness, incremental delivery, and validation gates.

**Tests**: Required by the specification for personal-space CRUD/execution, regressions, startup imports, and real-environment attempts.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing.

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Create the new module and shared contracts used by all stories.

- [ ] T001 Create `modules/personal_space/` package shell with `README.md`, `__init__.py`, `public_api.py`, `service.py`, and `store.py`
- [ ] T002 [P] Add personal-space schemas in `shared/schemas/personal_space.py`
- [ ] T003 [P] Add personal-space import coverage placeholder in `tests/service/test_api_startup_import.py`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core storage and service foundation that MUST be complete before user stories.

- [ ] T004 Implement personal-space-owned SQLite store schema and CRUD primitives in `modules/personal_space/store.py`
- [ ] T005 Implement structured failure/result helpers and request validation in `modules/personal_space/service.py`
- [ ] T006 Wire module-level service and public API function exports in `modules/personal_space/public_api.py` and `modules/personal_space/__init__.py`

**Checkpoint**: Foundation ready - user story implementation can begin.

---

## Phase 3: User Story 1 - Save A Reusable Second-Level Skill (Priority: P1) MVP

**Goal**: Save only validated P2-3 second-level skill references as personal assets.

**Independent Test**: A valid active `second_level_skill_id` saves successfully; a bad id returns structured failure and stores nothing.

### Tests for User Story 1

- [ ] T007 [P] [US1] Add save success and invalid second-level id tests in `tests/personal_space/test_personal_space_service.py`

### Implementation for User Story 1

- [ ] T008 [US1] Implement `save_second_level_skill_asset` validation through `modules.skill_lifecycle.public_api.load_second_level_skill` in `modules/personal_space/service.py`
- [ ] T009 [US1] Implement store persistence of `user_id`, metadata, source second-level id, provenance, status, and timestamps in `modules/personal_space/store.py`
- [ ] T010 [US1] Expose save through `modules/personal_space/public_api.py`

**Checkpoint**: User Story 1 is independently functional.

---

## Phase 4: User Story 2 - Manage Personal Assets (Priority: P2)

**Goal**: List, detail, update, disable, and delete user-owned personal assets.

**Independent Test**: A user can list/detail/update/disable/delete own assets, and user filtering prevents cross-user reads.

### Tests for User Story 2

- [ ] T011 [P] [US2] Add list/detail/update/disable/delete tests in `tests/personal_space/test_personal_space_service.py`

### Implementation for User Story 2

- [ ] T012 [US2] Implement list/detail/update/disable/delete service methods in `modules/personal_space/service.py`
- [ ] T013 [US2] Implement corresponding public API exports in `modules/personal_space/public_api.py`
- [ ] T014 [US2] Add minimal personal-space HTTP API models/routes in `modules/orchestration/api/asset_models.py` and `modules/orchestration/api/api.py`

**Checkpoint**: User Stories 1 and 2 are independently functional.

---

## Phase 5: User Story 3 - Execute From Personal Space (Priority: P3)

**Goal**: Execute active personal assets by delegating to referenced P2-3 second-level execution.

**Independent Test**: Active asset execution returns the P2-3 result; disabled asset execution fails before delegation.

### Tests for User Story 3

- [ ] T015 [P] [US3] Add active execution and disabled execution failure tests in `tests/personal_space/test_personal_space_service.py`
- [ ] T016 [P] [US3] Add runtime/API adapter tests for personal-space execution in `tests/personal_space/test_personal_space_api.py`

### Implementation for User Story 3

- [ ] T017 [US3] Implement `execute_second_level_skill_asset` delegation to `modules.skill_lifecycle.public_api.execute_second_level_skill` in `modules/personal_space/service.py`
- [ ] T018 [US3] Expose execute through `modules/personal_space/public_api.py`
- [ ] T019 [US3] Add minimal runtime tool adapter in `modules/orchestration/runtime/tools/skill_registry.py`
- [ ] T020 [US3] Add personal-space execute route in `modules/orchestration/api/api.py`

**Checkpoint**: All user stories are independently functional.

---

## Phase 6: Documentation, Regression, and Validation

**Purpose**: Keep artifacts/docs synchronized and prove no boundary regressions.

- [ ] T021 [P] Update `modules/personal_space/README.md` with responsibilities, public API, non-goals, and validation commands
- [ ] T022 [P] Update `modules/skill_lifecycle/README.md` to remove P2-4 personal-space from non-responsibility wording and point to `modules/personal_space`
- [ ] T023 [P] Update `docs/architecture/module_ownership.md`, `docs/architecture/module_public_interfaces.md`, and `docs/architecture/feature_breakdown_by_module.md`
- [ ] T024 [P] Update roadmap/status docs that mention personal space or P2 ordering
- [ ] T025 Mark old `/assets/second_level_skill` behavior as legacy compatibility in API comments/docs without making it the new personal-space boundary
- [ ] T026 Run personal-space tests: `.venv/bin/pytest tests/personal_space -q`
- [ ] T027 Run skill lifecycle regressions: `.venv/bin/pytest tests/skill_library/test_creation_framework.py tests/skill_library/test_skill_acquisition.py tests/skill_library/test_skill_sources.py tests/skill_library/test_second_level_skill.py -q`
- [ ] T028 Run data_ingest/startup regressions: `.venv/bin/pytest tests/data_ingest/test_service.py tests/service/test_data_ingest_fetch_tool.py tests/service/test_api_startup_import.py -q`
- [ ] T029 Run import check: `.venv/bin/python -c "import modules.personal_space.public_api; import modules.skill_lifecycle.public_api; import modules.data_ingest; import modules.orchestration.runtime.tools.skill_registry; import apps.api.main"`
- [ ] T030 Attempt real provider/network validation and record results or exact blocker in `specs/013-personal-space-minimum-assetization/quickstart.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: no dependencies.
- **Foundational (Phase 2)**: depends on Phase 1 and blocks all user stories.
- **US1 (Phase 3)**: depends on Phase 2.
- **US2 (Phase 4)**: depends on US1.
- **US3 (Phase 5)**: depends on US1 and uses US2 disabled state.
- **Validation (Phase 6)**: depends on desired story completion.

### Parallel Opportunities

- T002 and T003 can run after T001.
- Tests for each story can be prepared before corresponding implementation.
- Documentation tasks T021-T024 can run in parallel after public interfaces stabilize.

## Implementation Strategy

### MVP First

1. Complete T001-T010.
2. Run the US1 save tests.
3. Confirm valid references save and invalid references fail without persistence.

### Incremental Delivery

1. Add manage operations through T014.
2. Add execution through T020.
3. Complete docs/regression/real validation through T030.

### Final Acceptance

All tasks must be marked `[X]`, automated validations must be reported, real validation must be attempted, and any provider/network/credential blocker must be documented without using mock results as real validation.
