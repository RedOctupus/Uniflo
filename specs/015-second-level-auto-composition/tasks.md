# Tasks: P2-5 Second-level Skill Automatic Composition And Save

**Input**: Design documents from `/specs/015-second-level-auto-composition/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Constitution Gate**: plan.md confirms product positioning, reference boundary, implementation readiness, incremental delivery, and validation gates.

**Tests**: Tests are required by FR-022 and the user request.

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Confirm current module boundaries and prepare additive files.

- [X] T001 Inspect existing public API, runtime tool, API route, and personal-space contracts before editing `modules/skill_lifecycle/public_api.py`, `modules/orchestration/runtime/tools/skill_registry.py`, `modules/orchestration/api/api.py`, and `modules/personal_space/public_api.py`
- [X] T002 [P] Create shared schema file `shared/schemas/second_level_auto_composition.py`
- [X] T003 [P] Create service file `modules/skill_lifecycle/skill_registry/auto_composition_service.py`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Define stable contracts before service behavior.

- [X] T004 Implement P2-5 enums, request, plan, explanation, save decision, result, and failure models in `shared/schemas/second_level_auto_composition.py`
- [X] T005 [P] Add schema import smoke coverage for `shared.schemas.second_level_auto_composition` in `tests/skill_library/test_auto_composition.py`
- [X] T006 Implement dependency-injectable planner and service skeleton in `modules/skill_lifecycle/skill_registry/auto_composition_service.py`
- [X] T007 Export `auto_compose_second_level_skill` from `modules/skill_lifecycle/public_api.py`

**Checkpoint**: Contracts and public entrypoint exist; user story work can start.

---

## Phase 3: User Story 1 - Automatically Create And Save A Reusable Skill (Priority: P1)

**Goal**: Natural-language need produces a validated saved personal asset.

**Independent Test**: Fake planner plus local-hit acquisition creates definition, validates execution, saves personal asset, and returns explanation.

### Tests for User Story 1

- [X] T008 [P] [US1] Add success auto-save test in `tests/skill_library/test_auto_composition.py`
- [X] T009 [P] [US1] Add auto-save false save-decision test in `tests/skill_library/test_auto_composition.py`
- [X] T010 [P] [US1] Add personal-space list/detail/execute assertion coverage for saved P2-5 output in `tests/skill_library/test_auto_composition.py`

### Implementation for User Story 1

- [X] T011 [US1] Implement LLM plan parsing and validation in `modules/skill_lifecycle/skill_registry/auto_composition_service.py`
- [X] T012 [US1] Implement acquisition-to-assembly-to-execution-to-save success workflow in `modules/skill_lifecycle/skill_registry/auto_composition_service.py`
- [X] T013 [US1] Ensure save request uses generated `source_second_level_skill_id` and validation run provenance in `modules/skill_lifecycle/skill_registry/auto_composition_service.py`

**Checkpoint**: US1 works independently with deterministic dependencies.

---

## Phase 4: User Story 2 - Reuse P2-2 Acquisition Paths (Priority: P1)

**Goal**: P2-5 uses P2-2 acquisition only and handles local reuse, fallback, pending, and failed acquisition.

**Independent Test**: Inject acquisition results and verify continuation or stop behavior.

### Tests for User Story 2

- [X] T014 [P] [US2] Add local first-level reuse explanation test in `tests/skill_library/test_auto_composition.py`
- [X] T015 [P] [US2] Add `local_create_fallback` continuation test in `tests/skill_library/test_auto_composition.py`
- [X] T016 [P] [US2] Add pending remote/dependency confirmation stop-before-assembly test in `tests/skill_library/test_auto_composition.py`
- [X] T017 [P] [US2] Add acquisition failed stop-before-assembly test in `tests/skill_library/test_auto_composition.py`

### Implementation for User Story 2

- [X] T018 [US2] Implement first-level acquisition loop using injected/existing `acquire_first_level_skill` in `modules/skill_lifecycle/skill_registry/auto_composition_service.py`
- [X] T019 [US2] Map acquisition statuses to continuation, pending failure, or failed result in `modules/skill_lifecycle/skill_registry/auto_composition_service.py`
- [X] T020 [US2] Preserve acquisition result provenance in assembly request and explanation in `modules/skill_lifecycle/skill_registry/auto_composition_service.py`

**Checkpoint**: US2 verifies P2-2 reuse and no independent acquisition path.

---

## Phase 5: User Story 3 - Explain And Bound Failures (Priority: P2)

**Goal**: Every failed stage returns stable bounded failure and no unsafe later-stage mutation.

**Independent Test**: Force each failure and assert stage, code, explanation, and skipped later calls.

### Tests for User Story 3

- [X] T021 [P] [US3] Add LLM unavailable/invalid plan failure tests in `tests/skill_library/test_auto_composition.py`
- [X] T022 [P] [US3] Add assembly failure and invalid definition tests in `tests/skill_library/test_auto_composition.py`
- [X] T023 [P] [US3] Add execution validation failure prevents save test in `tests/skill_library/test_auto_composition.py`
- [X] T024 [P] [US3] Add save failure preserves definition and validation evidence test in `tests/skill_library/test_auto_composition.py`
- [X] T025 [P] [US3] Add explanation chain completeness test in `tests/skill_library/test_auto_composition.py`

### Implementation for User Story 3

- [X] T026 [US3] Implement bounded failure helpers and safe detail truncation in `modules/skill_lifecycle/skill_registry/auto_composition_service.py`
- [X] T027 [US3] Implement no-save-on-validation-failure and partial-save-failure behavior in `modules/skill_lifecycle/skill_registry/auto_composition_service.py`
- [X] T028 [US3] Ensure all explanation metadata is safe and bounded in `modules/skill_lifecycle/skill_registry/auto_composition_service.py`

**Checkpoint**: US3 covers failure and explanation contract.

---

## Phase 6: User Story 4 - Runtime, API, Docs, And Boundaries (Priority: P3)

**Goal**: Thin adapters expose the same contract and docs lock P2-5 boundaries.

**Independent Test**: Runtime/API tests prove adapter delegation and docs show P2-6/P2-7 are future work.

### Tests for User Story 4

- [X] T029 [P] [US4] Add runtime tool contract/delegation test in `tests/skill_library/test_auto_composition.py`
- [X] T030 [P] [US4] Add HTTP adapter test for `POST /second-level-skills/auto-compose` in `tests/personal_space/test_personal_space_api.py`
- [X] T031 [P] [US4] Add/import update startup check coverage for auto composition in `tests/service/test_api_startup_import.py`

### Implementation for User Story 4

- [X] T032 [US4] Add `SecondLevelSkillAutoComposeCreateTool` in `modules/orchestration/runtime/tools/skill_registry.py`
- [X] T033 [US4] Export runtime tool class from `modules/orchestration/runtime/tools/__init__.py`
- [X] T034 [US4] Add thin HTTP route and request alias in `modules/orchestration/api/api.py`
- [X] T035 [P] [US4] Update `modules/skill_lifecycle/README.md` with P2-5 ownership and public API
- [X] T036 [P] [US4] Update roadmap/current facts docs for P2-5 completion and P2-6/P2-7 boundaries in `docs/feature_requirements/roadmap/core_function_requirements.md`
- [X] T037 [P] [US4] Update capability matrices in `docs/feature_requirements/roadmap/capability_matrices/implementation_framework_core_function_matrix.md` and `docs/feature_requirements/roadmap/capability_matrices/user_interaction_core_function_matrix.md`

**Checkpoint**: US4 adapters and docs are synchronized.

---

## Phase 7: Validation And Real Scenario

**Purpose**: Run required automated regressions and real validation.

- [X] T038 Run `.venv/bin/pytest tests/skill_library/test_auto_composition.py -q`
- [X] T039 Run `.venv/bin/pytest tests/skill_library/test_creation_framework.py tests/skill_library/test_skill_acquisition.py tests/skill_library/test_skill_sources.py tests/skill_library/test_second_level_skill.py -q`
- [X] T040 Run `.venv/bin/pytest tests/personal_space -q`
- [X] T041 Run `.venv/bin/pytest tests/data_ingest/test_service.py tests/service/test_data_ingest_fetch_tool.py tests/service/test_api_startup_import.py -q`
- [X] T042 Run `.venv/bin/python -c "import modules.skill_lifecycle.public_api; import modules.orchestration.runtime.tools.skill_registry; import apps.api.main"`
- [X] T043 Run real LLM local-reuse P2-5 validation and record result or blocker in `specs/015-second-level-auto-composition/quickstart.md`
- [X] T044 Attempt real SkillsMP validation when remote path is required and record success or concrete blocker in `specs/015-second-level-auto-composition/quickstart.md`

---

## Dependencies & Execution Order

- Phase 1 before Phase 2.
- Phase 2 blocks all user stories.
- US1 and US2 are both P1 and should be completed before US3.
- US4 starts after service contract behavior is stable.
- Validation runs after implementation and docs.

## Parallel Opportunities

- T002 and T003 can run in parallel.
- Test-writing tasks marked [P] can run in parallel by file ownership.
- Documentation updates T035-T037 can run in parallel after adapter behavior is stable.

## Implementation Strategy

1. Complete contracts and service skeleton.
2. Implement MVP success path for local reuse and save.
3. Add acquisition fallback/pending/failure behavior.
4. Add failure/explanation hardening.
5. Add runtime/API adapters and docs.
6. Run full validation, fix bugs, then commit.
