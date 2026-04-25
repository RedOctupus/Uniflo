# Tasks: P2-7 Second-Level Trigger Execution

**Input**: Design documents from `/specs/020-second-level-trigger-execution/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/task-triggers.md, quickstart.md

**Constitution Gate**: `plan.md` confirms this slice stays inside P2 saved personal-space second-level skill triggers. Tasks must not implement P3 memory, Market, remote second-level retrieval, distributed scheduler, formal renderer skill, or mock validation success.

**Tests**: Required by the feature specification and user request.

## Phase 1: Setup (Shared Infrastructure)

- [X] T001 Create `modules/task_triggers/` package structure in `modules/task_triggers/__init__.py`, `modules/task_triggers/public_api.py`, `modules/task_triggers/service.py`, and `modules/task_triggers/store.py`
- [X] T002 [P] Create trigger schema module in `shared/schemas/task_triggers.py`
- [X] T003 [P] Create trigger test directories and files in `tests/task_triggers/test_task_trigger_service.py` and `tests/service/test_task_trigger_api.py`

---

## Phase 2: Foundational (Blocking Prerequisites)

- [X] T004 Implement trigger enums, schedule models, request/result/failure contracts in `shared/schemas/task_triggers.py`
- [X] T005 Implement SQLite trigger persistence in `modules/task_triggers/store.py`
- [X] T006 Implement public API exports in `modules/task_triggers/public_api.py`
- [X] T007 [P] Add schema and next-run tests in `tests/task_triggers/test_task_trigger_service.py`

---

## Phase 3: User Story 1 - Create And Inspect A Trigger (Priority: P1)

**Goal**: Users can create, list, and inspect triggers for active personal-space assets.

**Independent Test**: Create a trigger through service/API and verify status, schedule, next run, inputs, and asset reference.

- [X] T008 [P] [US1] Add service tests for create/list/detail and missing or disabled asset rejection in `tests/task_triggers/test_task_trigger_service.py`
- [X] T009 [US1] Implement trigger create/list/detail validation in `modules/task_triggers/service.py`
- [X] T010 [US1] Add `/task-triggers` create/list/detail API routes in `modules/orchestration/api/api.py`
- [X] T011 [P] [US1] Add API tests for create/list/detail in `tests/service/test_task_trigger_api.py`

---

## Phase 4: User Story 2 - Execute Due Triggers (Priority: P1)

**Goal**: Due triggers execute through personal-space second-level skill execution and persist result evidence.

**Independent Test**: Create a due trigger, run due tick/manual fire, and verify run id, summary, artifacts, last run, and next run.

- [X] T012 [P] [US2] Add service tests for due tick, manual fire, recurring next-run update, one-shot disable, and structured execution failure in `tests/task_triggers/test_task_trigger_service.py`
- [X] T013 [US2] Implement `manual_fire_trigger` and `run_due_triggers` in `modules/task_triggers/service.py`
- [X] T014 [US2] Add run-due and manual-fire API routes in `modules/orchestration/api/api.py`
- [X] T015 [P] [US2] Add API tests for run-due and manual-fire in `tests/service/test_task_trigger_api.py`

---

## Phase 5: User Story 3 - Manage Trigger Lifecycle (Priority: P2)

**Goal**: Users can pause, resume, disable, and delete triggers, and paused/disabled triggers do not run.

**Independent Test**: Pause a due trigger, confirm tick skips it, resume it, confirm execution can proceed, then disable/delete.

- [X] T016 [P] [US3] Add lifecycle service tests in `tests/task_triggers/test_task_trigger_service.py`
- [X] T017 [US3] Implement pause/resume/disable/delete in `modules/task_triggers/service.py`
- [X] T018 [US3] Add pause/resume/disable/delete API routes in `modules/orchestration/api/api.py`
- [X] T019 [P] [US3] Add lifecycle API tests in `tests/service/test_task_trigger_api.py`

---

## Phase 6: User Story 4 - Natural-Language Trigger Management (Priority: P2)

**Goal**: Users can request trigger creation and control through `/api/chat` with explicit confirmation and clarification on ambiguity.

**Independent Test**: Drive chat trigger creation/control prompts and verify pending confirmation, create/control after confirmation, and no guessing on ambiguity.

- [X] T020 [P] [US4] Add chat tests for trigger create confirmation, ambiguous asset clarification, pause/resume confirmation, and streaming non-regression in `tests/service/test_chat_natural_language_continuation.py`
- [X] T021 [US4] Extend pending state schema values for trigger confirmation in `shared/schemas/natural_language_routing.py`
- [X] T022 [US4] Implement minimal trigger intent detection and confirmation handling in `modules/orchestration/api/chat_service.py`
- [X] T023 [US4] Ensure streaming `/api/chat` converts trigger pending responses without bypassing confirmation in `modules/orchestration/api/chat_service.py`

---

## Phase 7: Runtime Tools

- [X] T024 [P] Add runtime tool tests or coverage assertions for trigger tool structures in `tests/task_triggers/test_task_trigger_service.py`
- [X] T025 Implement task trigger runtime tools in `modules/orchestration/runtime/tools/skill_registry.py`

---

## Phase 8: Documentation And Validation

- [X] T026 [P] Add P2-7 architecture closeout in `docs/architecture/p2_7_second_level_trigger_execution.md`
- [X] T027 Update roadmap and capability matrices in `docs/feature_requirements/README.md`, `docs/feature_requirements/roadmap/README.md`, `docs/feature_requirements/roadmap/core_function_requirements.md`, `docs/feature_requirements/roadmap/capability_matrices/implementation_framework_core_function_matrix.md`, and `docs/feature_requirements/roadmap/capability_matrices/user_interaction_core_function_matrix.md`
- [X] T028 Run required automated tests and record results in `specs/020-second-level-trigger-execution/quickstart.md`
- [X] T029 Run real `/api/chat` Open-Meteo validation or record exact blocker in `specs/020-second-level-trigger-execution/quickstart.md`
- [X] T030 Run mock pollution check and record result in `specs/020-second-level-trigger-execution/quickstart.md`

---

## Dependencies & Execution Order

- Phase 1 before Phase 2.
- Phase 2 blocks all user-story implementation.
- US1 and US2 are the MVP path and must complete before lifecycle/chat validation is accepted.
- US3 depends on trigger service persistence from US1/US2.
- US4 depends on API/service behavior from US1/US3.
- Runtime tools depend on service public API.
- Documentation and validation depend on implementation completion.

## Parallel Opportunities

- T002 and T003 can run in parallel.
- T007 can be written while T005 is implemented.
- Tests marked [P] are in different files or independent sections and can be developed alongside service/API work.
- T026 can run in parallel with final validation after behavior is stable.

## Implementation Strategy

1. Build schema/store/service foundation.
2. Deliver API lifecycle and due execution MVP.
3. Add lifecycle controls and runtime tools.
4. Add minimal chat confirmation flow.
5. Run all requested automated and real validation.
