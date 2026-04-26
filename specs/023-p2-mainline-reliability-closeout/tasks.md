# Tasks: P2-9 Mainline Reliability Closeout

**Input**: Design documents from `/specs/023-p2-mainline-reliability-closeout/`  
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

**Tests**: Required by feature specification.

## Phase 1: Setup

- [x] T001 Verify working tree scope and current branch before implementation
- [x] T002 [P] Inspect current provider, pending, trigger, and non-tourism routing tests in tests/service/test_chat_natural_language_continuation.py and tests/task_triggers/test_task_trigger_service.py
- [x] T003 [P] Inspect runtime skill and generated artifact pollution under skills/ and workspace/

---

## Phase 2: Foundational

- [x] T004 Add shared trigger partial status/evidence fields in shared/schemas/task_triggers.py
- [x] T005 Add provider evidence helper logic in modules/orchestration/api/chat_service.py
- [x] T006 Add trigger downstream evidence classification helpers in modules/task_triggers/service.py

---

## Phase 3: User Story 1 - Honest Provider Results (Priority: P1)

**Goal**: Real-mode provider-backed routes do not report mock/demo/empty provider output as success.

**Independent Test**: Provider/render tests fail for mock success and pass for real provider or structured failure.

### Tests for User Story 1

- [x] T007 [P] [US1] Add mock-provider real-mode failure tests in tests/service/test_chat_natural_language_continuation.py
- [x] T008 [P] [US1] Add provider evidence regression tests in tests/skill_library/test_natural_language_routing.py or tests/skill_library/test_second_level_skill.py

### Implementation for User Story 1

- [x] T009 [US1] Implement real-mode provider success guardrails in modules/orchestration/api/chat_service.py
- [x] T010 [US1] Ensure nested mock/demo/empty provider evidence is surfaced in rendered execution metadata in modules/orchestration/api/chat_service.py

---

## Phase 4: User Story 2 - Pending Continuation Safety (Priority: P1)

**Goal**: Clarification pending persists and resumes consistently for streaming and non-streaming chat.

**Independent Test**: Vague request followed by details continues mainline in both chat paths.

### Tests for User Story 2

- [x] T011 [P] [US2] Add vague request clarification persistence tests in tests/service/test_chat_natural_language_continuation.py
- [x] T012 [P] [US2] Add streaming clarification continuation regression tests in tests/service/test_chat_natural_language_continuation.py

### Implementation for User Story 2

- [x] T013 [US2] Tighten clarification classification for underspecified arrangement requests in modules/skill_lifecycle/skill_registry/natural_language_routing_service.py
- [x] T014 [US2] Ensure clarification failures remain pending or structured in modules/orchestration/api/chat_service.py

---

## Phase 5: User Story 3 - Trigger Execution Truthfulness (Priority: P1)

**Goal**: Trigger creation preserves confirmed inputs and trigger fire reports downstream truth.

**Independent Test**: Trigger fire returns failed/partial for nested failed, partial, empty, provider-error, or input-mismatch results.

### Tests for User Story 3

- [x] T015 [P] [US3] Add trigger downstream failed/partial/empty/provider-error tests in tests/task_triggers/test_task_trigger_service.py
- [x] T016 [P] [US3] Add trigger API partial/evidence regression in tests/service/test_task_trigger_api.py
- [x] T017 [P] [US3] Add trigger query hygiene and explicit override tests in tests/service/test_chat_natural_language_continuation.py

### Implementation for User Story 3

- [x] T018 [US3] Extend trigger run status and response evidence in shared/schemas/task_triggers.py
- [x] T019 [US3] Implement trigger downstream evidence classification in modules/task_triggers/service.py
- [x] T020 [US3] Preserve saved asset input inheritance and control-text hygiene in modules/orchestration/api/chat_service.py

---

## Phase 6: User Story 4 - Non-Tourism Complex Recovery (Priority: P2)

**Goal**: Unsupported non-tourism complex requests fail structurally or remain recoverable without unrelated candidates or mock success.

**Independent Test**: Product-launch prompt does not route to travel/weather/old-city candidates and does not fall to generic chat.

### Tests for User Story 4

- [x] T021 [P] [US4] Add non-tourism complex structured failure tests in tests/service/test_chat_natural_language_continuation.py
- [x] T022 [P] [US4] Add non-tourism routing classifier regression in tests/skill_library/test_natural_language_routing.py

### Implementation for User Story 4

- [x] T023 [US4] Route unsupported non-tourism complex tasks to structured recovery/failure in modules/skill_lifecycle/skill_registry/natural_language_routing_service.py
- [x] T024 [US4] Preserve route failure context in chat responses in modules/orchestration/api/chat_service.py

---

## Phase 7: Documentation And Validation

- [x] T025 [P] Update docs/architecture/followups with P2-9 reliability outcome
- [x] T026 [P] Update docs/feature_requirements P2 status and task lists for P2-9
- [x] T027 [P] Add real validation report under specs/023-p2-mainline-reliability-closeout/
- [x] T028 Run required automated pytest commands
- [x] T029 Run real API/LLM/provider validation scenarios
- [x] T030 Run git diff --check
- [x] T031 Confirm no .env, logs, runtime artifacts, or temporary mock skills are staged

---

## Dependencies & Execution Order

- Phase 1 before all implementation work.
- Phase 2 before user stories.
- US1 and US2 may proceed after Phase 2.
- US3 depends on Phase 2 trigger schema/service helpers.
- US4 depends on route failure behavior from US2.
- Documentation and validation run after all stories.

## Parallel Opportunities

- T002 and T003 can run in parallel.
- Test additions within each user story can be prepared independently.
- Documentation updates can run in parallel with final validation report drafting.

## Implementation Strategy

1. Complete foundational schema/helper changes.
2. Implement and test provider and pending safety first.
3. Implement and test trigger truthfulness and input hygiene.
4. Implement and test non-tourism recovery.
5. Run full required automated commands and real validation.
6. Use `speckit-git-commit` after all blockers pass.
