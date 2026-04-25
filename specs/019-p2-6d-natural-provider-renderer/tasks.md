# Tasks: P2-6D Natural-Language Provider And Renderer Closeout

**Input**: Design documents from `/specs/019-p2-6d-natural-provider-renderer/`  
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Constitution Gate**: plan.md confirms product positioning, reference boundary, implementation readiness, incremental delivery, and validation gates.

**Tests**: Required by the feature specification and user acceptance criteria.

**Organization**: Tasks are grouped by user story so each story remains independently testable.

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Confirm baseline and feature artifact readiness.

- [X] T001 Verify current branch and clean baseline with `git status --short --branch` in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo`
- [X] T002 [P] Review P2-6D schema contract targets in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/shared/schemas/natural_language_routing.py`
- [X] T003 [P] Review current chat pending-state implementation in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/orchestration/api/chat_service.py`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Shared contracts and helpers needed by all user stories.

- [X] T004 Extend dialog, parameter, renderer, and candidate presentation schemas in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/shared/schemas/natural_language_routing.py`
- [X] T005 Implement state-aware deterministic dialog intent and parameter extraction helpers in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/orchestration/api/chat_service.py`
- [X] T006 Implement provider/source/risk summary helpers in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/skill_lifecycle/skill_registry/natural_language_routing_service.py`
- [X] T007 Add unit/service test scaffolding for P2-6D schema and fallback behavior in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/tests/service/test_chat_natural_language_continuation.py`

**Checkpoint**: Foundation ready - user story implementation can begin.

---

## Phase 3: User Story 1 - Natural Weather Task Execution (Priority: P1) MVP

**Goal**: User can ask for Shanghai weather naturally, confirm naturally, execute with real provider, and receive readable output.

**Independent Test**: Service test drives natural request, candidate confirmation, extracted `query`, execution confirmation, renderer, and post-execution review.

### Tests for User Story 1

- [X] T008 [P] [US1] Add tests for natural-language `query` extraction without `query:` in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/tests/service/test_chat_natural_language_continuation.py`
- [X] T009 [P] [US1] Add tests proving `用第一个` and `确认执行` do not enter `query` in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/tests/service/test_chat_natural_language_continuation.py`
- [X] T010 [P] [US1] Add renderer tests for readable weather and generic execution summaries in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/tests/service/test_chat_natural_language_continuation.py`

### Implementation for User Story 1

- [X] T011 [US1] Replace candidate confirmation parameter collection with natural-language extraction in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/orchestration/api/chat_service.py`
- [X] T012 [US1] Add execution result renderer and attach rendered metadata in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/orchestration/api/chat_service.py`
- [X] T013 [US1] Ensure non-streaming and streaming chat reuse the same rendered P2-6D continuation path in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/orchestration/api/chat_service.py`

**Checkpoint**: US1 can be tested independently.

---

## Phase 4: User Story 2 - Safe Dialog Intent Handling (Priority: P1)

**Goal**: All pending-state replies use state-aware intent and high-risk actions default safe.

**Independent Test**: Service tests verify confirm/save/end/adjustment and ambiguous remote/dependency behavior.

### Tests for User Story 2

- [X] T014 [P] [US2] Add dialog intent tests for confirm candidate, confirm execution, save, end, adjustment, ambiguous question, and missing input in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/tests/service/test_chat_natural_language_continuation.py`
- [X] T015 [P] [US2] Add tests for invalid LLM classifier/extractor fallback behavior in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/tests/service/test_chat_natural_language_continuation.py`

### Implementation for User Story 2

- [X] T016 [US2] Route candidate, parameter, remote, dependency, and post-execution pending states through dialog intent decisions in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/orchestration/api/chat_service.py`
- [X] T017 [US2] Preserve explicit confirmation requirements for remote install, dependency install, execution, save, and adjusted execution in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/orchestration/api/chat_service.py`

**Checkpoint**: US2 can be tested independently.

---

## Phase 5: User Story 3 - Real Provider And Mock Governance (Priority: P2)

**Goal**: Weather acquisition prefers real provider and mock/demo candidates are visible and demoted.

**Independent Test**: Skill acquisition and natural routing tests prove provider policy and candidate presentation behavior.

### Tests for User Story 3

- [X] T018 [P] [US3] Add acquisition tests for weather fallback defaulting away from mock and provider failure not becoming mock success in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/tests/skill_library/test_skill_acquisition.py`
- [X] T019 [P] [US3] Add candidate presentation and mock/demo demotion tests in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/tests/skill_library/test_natural_language_routing.py`

### Implementation for User Story 3

- [X] T020 [US3] Add explicit mock allowance contract and weather real-provider fallback in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/shared/schemas/skill_acquisition.py`
- [X] T021 [US3] Update weather creation fallback provider policy in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/skill_lifecycle/skill_registry/acquisition_service.py`
- [X] T022 [US3] Add provider/source/risk presentation and mock/demo demotion in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/skill_lifecycle/skill_registry/natural_language_routing_service.py`

**Checkpoint**: US3 can be tested independently.

---

## Phase 6: User Story 4 - Save And Adjustment After Rendered Results (Priority: P3)

**Goal**: Save/end/adjustment remains natural-language driven and renderer-backed after execution.

**Independent Test**: Service tests drive save, end, adjustment, re-execution, and streaming parity.

### Tests for User Story 4

- [X] T023 [P] [US4] Extend save/end/adjustment tests to assert dialog intent metadata and rendered output in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/tests/service/test_chat_natural_language_continuation.py`
- [X] T024 [P] [US4] Extend streaming tests for rendered post-execution review and save/end behavior in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/tests/service/test_chat_natural_language_continuation.py`

### Implementation for User Story 4

- [X] T025 [US4] Include rendered execution context in post-execution save and adjustment metadata in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/orchestration/api/chat_service.py`
- [X] T026 [US4] Ensure adjusted candidate presentation includes plan, inputs, risks, and expected output in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/orchestration/api/chat_service.py`

**Checkpoint**: All user stories are independently functional.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Documentation, regression validation, and real-scenario evidence.

- [X] T027 [P] Update architecture closeout documentation in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/docs/architecture/p2_6d_natural_provider_renderer_closeout.md`
- [X] T028 [P] Update roadmap and capability matrices in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/docs/feature_requirements/roadmap/core_function_requirements.md`
- [X] T029 [P] Update user interaction and implementation matrices in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/docs/feature_requirements/roadmap/capability_matrices/user_interaction_core_function_matrix.md`
- [X] T030 [P] Update implementation framework matrix in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/docs/feature_requirements/roadmap/capability_matrices/implementation_framework_core_function_matrix.md`
- [X] T031 [P] Update renderer and provider follow-up docs in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/docs/architecture/followups/second_level_skill_result_renderer_followup.md`
- [X] T032 [P] Update remote provider governance follow-up in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/docs/architecture/followups/remote_skill_provider_governance.md`
- [X] T033 Run required automated validation commands from `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/specs/019-p2-6d-natural-provider-renderer/quickstart.md`
- [X] T034 Run real non-streaming and streaming `/api/chat` validation with real LLM/Open-Meteo or document escalated retry blocker in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/specs/019-p2-6d-natural-provider-renderer/quickstart.md`
- [X] T035 Verify no mock skill was generated as real validation success with `find skills -maxdepth 3 -name manifest.json -o -name definition.json` in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: no dependencies.
- **Foundational (Phase 2)**: depends on Setup and blocks all user stories.
- **US1 and US2**: both depend on Foundational and should be completed before US3/US4 integration validation.
- **US3**: depends on Foundational and integrates with US1 candidate flow.
- **US4**: depends on US1 renderer and US2 intent.
- **Polish**: depends on all desired user stories.

### User Story Dependencies

- **US1 (P1)**: can start after Foundational.
- **US2 (P1)**: can start after Foundational.
- **US3 (P2)**: can start after Foundational, but final validation uses US1 presentation path.
- **US4 (P3)**: depends on US1 renderer and US2 intent decisions.

### Parallel Opportunities

- T002 and T003 can run in parallel.
- Test tasks marked [P] can be added before their implementation tasks.
- Documentation updates T027 through T032 can run in parallel after implementation stabilizes.

## Implementation Strategy

### MVP First

1. Complete Phase 1 and Phase 2.
2. Complete US1 and US2 together as the minimum safe natural-language execution path.
3. Run targeted service tests.
4. Add US3 provider/mock governance.
5. Add US4 save/adjustment renderer integration.
6. Run full required automated and real validation.

### Format Validation

All tasks use the required checkbox, task ID, optional `[P]`, optional story label, and explicit file path format.
