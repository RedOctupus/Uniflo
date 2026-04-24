# Tasks: P2-6C Post-Execution Save Adjustment Loop

**Input**: Design documents from `/specs/018-post-execution-review/`  
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

**Tests**: Required by the feature specification.

## Phase 1: Setup (Shared Infrastructure)

- [X] T001 Re-read current P2-1 through P2-6B boundary docs and relevant tests listed in the user request
- [X] T002 [P] Confirm P2-6B execution completion currently clears pending state in modules/orchestration/api/chat_service.py

---

## Phase 2: Foundational (Blocking Prerequisites)

- [X] T003 Extend pending state enum for post-execution review and adjustment request in shared/schemas/natural_language_routing.py
- [X] T004 Add P2-6C service tests for post-execution review, save, end, adjustment, and stream parity in tests/service/test_chat_natural_language_continuation.py
- [X] T005 Add import seams for personal-space save and P2-5 auto-composition in modules/orchestration/api/chat_service.py

---

## Phase 3: User Story 1 - Review after execution (Priority: P1)

**Goal**: Successful or structured failed second-level execution enters post-execution review pending state.

**Independent Test**: Execute a candidate through `/api/chat` and verify `post_execution_review` pending state and user prompt.

### Tests for User Story 1

- [X] T006 [P] [US1] Add success execution enters post-execution review test in tests/service/test_chat_natural_language_continuation.py
- [X] T007 [P] [US1] Add structured execution failure enters post-execution review test in tests/service/test_chat_natural_language_continuation.py
- [X] T008 [P] [US1] Add streaming post-execution review requires_input test in tests/service/test_chat_natural_language_continuation.py

### Implementation for User Story 1

- [X] T009 [US1] Modify _execute_pending_second_level to save post-execution review pending state in modules/orchestration/api/chat_service.py
- [X] T010 [US1] Add bounded execution summary and review prompt helpers in modules/orchestration/api/chat_service.py

---

## Phase 4: User Story 2 - Save reusable capability (Priority: P1)

**Goal**: Explicit user save intent persists the reusable second-level skill through personal space.

**Independent Test**: Reply "保存" to post-execution review and verify personal-space save/list/detail/routing visibility.

### Tests for User Story 2

- [X] T011 [P] [US2] Add save intent calls personal-space API test in tests/service/test_chat_natural_language_continuation.py
- [X] T012 [P] [US2] Add save failure returns structured failure test in tests/service/test_chat_natural_language_continuation.py
- [X] T013 [P] [US2] Add saved asset list/detail and routing hit coverage in tests/service/test_chat_natural_language_continuation.py

### Implementation for User Story 2

- [X] T014 [US2] Add post-execution save intent handling in modules/orchestration/api/chat_service.py
- [X] T015 [US2] Build personal-space save request from pending candidate and execution metadata in modules/orchestration/api/chat_service.py

---

## Phase 5: User Story 3 - End without saving (Priority: P2)

**Goal**: Explicit no-save or end intent clears post-execution pending state without creating assets.

**Independent Test**: Reply "不保存" or "结束" and verify pending state is cleared and no save call occurs.

### Tests for User Story 3

- [X] T016 [P] [US3] Add no-save clears pending without asset test in tests/service/test_chat_natural_language_continuation.py

### Implementation for User Story 3

- [X] T017 [US3] Add explicit no-save/end handling in modules/orchestration/api/chat_service.py

---

## Phase 6: User Story 4 - Adjust and retry (Priority: P2)

**Goal**: Dissatisfaction or adjustment text generates an adjusted candidate and returns to P2-6B confirmation.

**Independent Test**: Reply with adjustment note, verify P2-5 auto-composition call and adjusted candidate confirmation pending state.

### Tests for User Story 4

- [X] T018 [P] [US4] Add adjustment request generates candidate confirmation test in tests/service/test_chat_natural_language_continuation.py
- [X] T019 [P] [US4] Add adjusted candidate confirmation continues parameter confirmation and execution test in tests/service/test_chat_natural_language_continuation.py
- [X] T020 [P] [US4] Add adjustment generation failure structured error test in tests/service/test_chat_natural_language_continuation.py

### Implementation for User Story 4

- [X] T021 [US4] Add adjustment intent handling and context builder in modules/orchestration/api/chat_service.py
- [X] T022 [US4] Call auto_compose_second_level_skill with auto_save=false for adjustment candidates in modules/orchestration/api/chat_service.py
- [X] T023 [US4] Store adjusted candidates as candidate confirmation pending state in modules/orchestration/api/chat_service.py

---

## Phase 7: Polish & Cross-Cutting Concerns

- [X] T024 [P] Update docs/architecture/p2_6c_post_execution_save_adjustment_loop.md
- [X] T025 [P] Update docs/feature_requirements/README.md and docs/feature_requirements/roadmap/README.md
- [X] T026 [P] Update docs/feature_requirements/roadmap/core_function_requirements.md
- [X] T027 [P] Update roadmap capability matrices for P2-6C completion only
- [X] T028 Update specs/018-post-execution-review/quickstart.md with automated and real validation evidence
- [X] T029 Run required automated validation commands from quickstart.md
- [X] T030 Run real non-streaming, streaming, and adjustment `/api/chat` validation with real LLM/network attempt and record result

---

## Dependencies & Execution Order

- Phase 1 before Phase 2.
- Phase 2 blocks all user stories.
- US1 and US2 are P1 and must complete before final closeout.
- US3 and US4 depend on the post-execution pending foundation.
- Polish depends on implemented behavior.

## Parallel Opportunities

- T001 and T002 can run in parallel.
- T006 through T008 can be written in parallel after T003-T005.
- T011 through T013 can be written in parallel after post-execution state exists.
- T018 through T020 can be written in parallel after adjustment interfaces are clear.
- T024 through T027 can be updated in parallel once behavior is stable.

## Implementation Strategy

1. Extend contracts and tests first.
2. Implement post-execution review state.
3. Implement save and end handling.
4. Implement adjustment candidate generation and re-entry.
5. Update docs and quickstart evidence.
6. Run automated and real validation.
