# Tasks: P2-6B LLM-Assisted Routing And Execution Loop

**Input**: Design documents from `/specs/017-llm-routing-execution-loop/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

**Tests**: Required by the feature specification.

## Phase 1: Setup (Shared Infrastructure)

- [X] T001 Re-read current P2-1 through P2-6A boundary files and baseline tests in tests/skill_library/ and tests/personal_space/
- [X] T002 [P] Add service test file scaffold for chat continuation in tests/service/test_chat_natural_language_continuation.py

---

## Phase 2: Foundational (Blocking Prerequisites)

- [X] T003 Extend natural-language routing contracts in shared/schemas/natural_language_routing.py
- [X] T004 Add chat session pending-state metadata helpers in modules/audit_trace/store/workflow_store.py
- [X] T005 Add assisted classifier and capability context collection in modules/skill_lifecycle/skill_registry/natural_language_routing_service.py
- [X] T006 Add parameter extraction helpers and confirmation parsing in modules/orchestration/api/chat_service.py

---

## Phase 3: User Story 1 - Assisted route decision (Priority: P1)

**Goal**: Classify natural-language input with LLM/context assistance and safe fallback.

**Independent Test**: Inject fake classifiers and call routing/chat APIs for each route type.

### Tests for User Story 1

- [X] T007 [P] [US1] Add classifier success and metadata tests in tests/skill_library/test_natural_language_routing.py
- [X] T008 [P] [US1] Add invalid schema and LLM exception fallback tests in tests/skill_library/test_natural_language_routing.py
- [X] T009 [P] [US1] Add capability context coverage test in tests/skill_library/test_natural_language_routing.py

### Implementation for User Story 1

- [X] T010 [US1] Wire assisted classification into NaturalLanguageRoutingService.route in modules/skill_lifecycle/skill_registry/natural_language_routing_service.py
- [X] T011 [US1] Preserve deterministic route-only compatibility in modules/orchestration/runtime/tools/skill_registry.py and modules/orchestration/api/api.py

---

## Phase 4: User Story 2 - Confirm and execute a second-level candidate (Priority: P1)

**Goal**: Continue from candidate confirmation through parameter completion, confirmation, and P2-3 execution.

**Independent Test**: Use `/api/chat` session calls with seeded or fake second-level candidate and execution dependency.

### Tests for User Story 2

- [X] T012 [P] [US2] Add local second-level candidate confirmation test in tests/service/test_chat_natural_language_continuation.py
- [X] T013 [P] [US2] Add missing input and parameter confirmation tests in tests/service/test_chat_natural_language_continuation.py
- [X] T014 [P] [US2] Add confirmed P2-3 execution test in tests/service/test_chat_natural_language_continuation.py
- [X] T015 [P] [US2] Add P2-5 fallback candidate continuation test in tests/service/test_chat_natural_language_continuation.py

### Implementation for User Story 2

- [X] T016 [US2] Add user-readable candidate response and pending candidate state in modules/orchestration/api/chat_service.py
- [X] T017 [US2] Add required input extraction, missing-input prompt, and parameter confirmation flow in modules/orchestration/api/chat_service.py
- [X] T018 [US2] Call execute_second_level_skill after parameter confirmation and record metadata in modules/orchestration/api/chat_service.py

---

## Phase 5: User Story 3 - First-level and clarification continuations (Priority: P2)

**Goal**: First-level routes call P2-2 acquisition, and clarification replies resume assisted classification.

**Independent Test**: Inject acquisition outcomes and continue the same chat session after clarification.

### Tests for User Story 3

- [X] T019 [P] [US3] Add first-level acquisition and remote/dependency pending tests in tests/service/test_chat_natural_language_continuation.py
- [X] T020 [P] [US3] Add clarification continuation test in tests/service/test_chat_natural_language_continuation.py

### Implementation for User Story 3

- [X] T021 [US3] Wire first-level route handling to acquire_first_level_skill in modules/orchestration/api/chat_service.py
- [X] T022 [US3] Add remote/dependency confirmation pending continuation handling in modules/orchestration/api/chat_service.py
- [X] T023 [US3] Add clarification pending state and assisted reclassification continuation in modules/orchestration/api/chat_service.py

---

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T024 [P] Update docs/feature_requirements/README.md
- [X] T025 [P] Update docs/feature_requirements/roadmap/README.md and docs/feature_requirements/roadmap/core_function_requirements.md
- [X] T026 [P] Update docs/feature_requirements/roadmap/capability_matrices/implementation_framework_core_function_matrix.md
- [X] T027 [P] Update docs/feature_requirements/roadmap/capability_matrices/user_interaction_core_function_matrix.md
- [X] T028 [P] Add architecture note in docs/architecture/p2_6b_llm_routing_execution_loop.md
- [X] T029 Run automated validation commands from specs/017-llm-routing-execution-loop/quickstart.md
- [X] T030 Run real /api/chat validation with real LLM/network attempt and update specs/017-llm-routing-execution-loop/quickstart.md with evidence

---

## Phase 7: Bugfix Closeout - Explicit Confirmation and Stream Parity

- [X] T031 Re-read P2-6B artifacts and confirm this is same-slice closeout on branch 017-llm-routing-execution-loop
- [X] T032 Add explicit remote/dependency confirmation safety tests in tests/service/test_chat_natural_language_continuation.py
- [X] T033 Require explicit confirm/reject before continuing remote or dependency acquisition in modules/orchestration/api/chat_service.py
- [X] T034 Wire streaming /api/chat through the same P2-6B pending-state and assisted-route handler before old chat-agent streaming
- [X] T035 Add streaming parity regression tests for pending remote safety, clarification continuation, and second-level candidate routing
- [X] T036 Update docs/architecture/p2_6b_llm_routing_execution_loop.md and specs/017-llm-routing-execution-loop/quickstart.md with closeout behavior and validation evidence

---

## Dependencies & Execution Order

- Phase 1 before Phase 2.
- Phase 2 blocks all user stories.
- US1 and US2 are both P1; implement US1 first because US2 consumes route metadata and pending states.
- US3 depends on the same pending-state foundation and can follow US2.
- Polish depends on implemented behavior.

## Parallel Opportunities

- T002 can run with T001 after repository review starts.
- T007, T008, and T009 can be written in parallel after T003-T005.
- T012 through T015 can be written in parallel after T004 and T006.
- T019 and T020 can be written in parallel after T004 and T006.
- T024 through T028 can be updated in parallel after behavior is stable.

## Implementation Strategy

1. Complete schemas and classifier first.
2. Integrate chat pending state and second-level execution.
3. Add first-level and clarification continuations.
4. Run targeted tests after each story.
5. Run full listed regressions and real validation before final commit.
