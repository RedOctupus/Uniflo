# Tasks: P2-8 Complex Mainline Closeout

**Input**: Design documents from `/specs/022-p2-complex-mainline-closeout/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/complex-mainline.md, quickstart.md

**Constitution Gate**: `plan.md` confirms this slice stays inside P2. Tasks must not implement P3 memory/recommendation/learning, Market, identity, formal renderer skill, distributed scheduler, or mock validation success.

**Tests**: Required by the feature specification and user request.

## Phase 1: Setup (Shared Infrastructure)

- [X] T001 [P] Add coverage and auto-compose continuation schema fields in `shared/schemas/natural_language_routing.py` and `shared/schemas/second_level_auto_composition.py`
- [X] T002 [P] Add provider evidence and semantic verification contract updates in `shared/schemas/skill_acquisition.py`
- [X] T003 [P] Add failing coverage, local matching, remote continuation, semantic mismatch, provider metadata, data-source parameterization, and P2-7 regression test cases in `tests/skill_library/test_natural_language_routing.py`, `tests/skill_library/test_auto_composition.py`, `tests/skill_library/test_skill_acquisition.py`, `tests/service/test_chat_natural_language_continuation.py`, and data-ingest/task-trigger tests

---

## Phase 2: Foundational (Blocking Prerequisites)

- [X] T004 Implement reusable capability-area normalization and coverage helpers in `modules/skill_lifecycle/skill_registry/natural_language_routing_service.py`
- [X] T005 Implement reusable location/city extraction helper for query/input/constraint precedence in `modules/data_ingest/core/connectors.py`
- [X] T006 Implement auto-compose continuation data handling helpers in `modules/skill_lifecycle/skill_registry/auto_composition_service.py`
- [X] T007 Implement provider evidence helpers for acquisition/usability results in `modules/skill_lifecycle/skill_registry/acquisition_service.py` and `modules/skill_lifecycle/skill_registry/usability.py`

---

## Phase 3: User Story 1 - Reject Partial Candidate Coverage (Priority: P1)

**Goal**: Complex reusable requests do not accept partial single-area candidates as complete.

**Independent Test**: Route a complex trip request against weather-only candidates and verify missing capability metadata.

- [X] T008 [P] [US1] Add candidate coverage insufficiency tests in `tests/skill_library/test_natural_language_routing.py`
- [X] T009 [US1] Add coverage metadata to route candidates and presentation in `shared/schemas/natural_language_routing.py`
- [X] T010 [US1] Apply coverage scoring/demotion in `modules/skill_lifecycle/skill_registry/natural_language_routing_service.py`
- [X] T011 [US1] Surface covered and missing areas in chat candidate presentation in `modules/orchestration/api/chat_service.py`

---

## Phase 4: User Story 2 - Compose Explicit Multi-Skill Candidate (Priority: P1)

**Goal**: Complex fallback creates explicit sequential multi-first-level second-level candidates and waits for confirmation.

**Independent Test**: Chat fallback sends `max_first_level_skills >= 2` and returns candidate confirmation.

- [X] T012 [P] [US2] Add chat rejection continuation and multi-skill auto-compose tests in `tests/service/test_chat_natural_language_continuation.py`
- [X] T013 [US2] Continue insufficient candidate rejection to auto-compose fallback in `modules/orchestration/api/chat_service.py`
- [X] T014 [US2] Use complex-need `max_first_level_skills=3` in chat fallback and adjustment paths in `modules/orchestration/api/chat_service.py`
- [X] T015 [US2] Ensure auto-composed complex definitions use explicit sequential refs in `modules/skill_lifecycle/skill_registry/auto_composition_service.py`

---

## Phase 5: User Story 3 - Local-First First-Level Capability Matching (Priority: P1)

**Goal**: Natural first-level needs match the best runnable local capability by manifest capabilities and metadata.

**Independent Test**: Fixture local-life/travel capability ranks above less relevant runnable skills without hardcoded ids.

- [X] T016 [P] [US3] Add first-level need normalization and local capability ranking tests in `tests/skill_library/test_skill_acquisition.py`
- [X] T017 [US3] Expand task semantics normalization in `modules/business_logic/services/normalize.py`
- [X] T018 [US3] Match first-level local skills by domains/resources/intents/metadata in `modules/skill_lifecycle/skill_registry/acquisition_service.py`
- [X] T019 [US3] Preserve current default local-life/travel skill as a ranking outcome, not a hardcoded target, in `modules/skill_lifecycle/skill_registry/acquisition_service.py`

---

## Phase 6: User Story 4 - Resume Remote Confirmation During Auto-Compose (Priority: P2)

**Goal**: Remote/dependency confirmation pauses and resumes the whole auto-compose flow.

**Independent Test**: Confirmation for first-level need N resumes remaining acquisition, assembly, validation, and candidate confirmation.

- [X] T020 [P] [US4] Add auto-compose remote/dependency continuation tests in `tests/skill_library/test_auto_composition.py` and `tests/service/test_chat_natural_language_continuation.py`
- [X] T021 [US4] Add auto-compose continuation and resume APIs in `modules/skill_lifecycle/skill_registry/auto_composition_service.py`
- [X] T022 [US4] Store and resume auto-compose pending state in `modules/orchestration/api/chat_service.py`
- [X] T023 [US4] Return structured failure on remote rejection or semantic failure without fake success in `modules/orchestration/api/chat_service.py`

---

## Phase 7: User Story 5 - Preserve Save And Trigger Closeout (Priority: P2)

**Goal**: Save and daily trigger creation/manual fire still work for saved complex second-level assets.

**Independent Test**: Save a complex candidate, request daily 08:00 update, confirm trigger creation, and manual fire.

- [X] T024 [P] [US5] Add save/trigger regression tests in `tests/service/test_chat_natural_language_continuation.py` and `tests/task_triggers/test_task_trigger_service.py`
- [X] T025 [US5] Preserve post-execution save metadata for complex candidates in `modules/orchestration/api/chat_service.py`
- [X] T026 [US5] Preserve trigger clarification/confirmation and complex asset input propagation in `modules/orchestration/api/chat_service.py`

---

## Phase 8: Provider, Semantic Verification, And Data Source Hardening

- [X] T027 [P] Add remote semantic mismatch tests in `tests/skill_library/test_skill_acquisition.py`
- [X] T028 [P] Add provider/mock metadata tests in `tests/skill_library/test_skill_acquisition.py` and `tests/skill_library/test_natural_language_routing.py`
- [X] T029 [P] Add data-source city parameterization tests in `tests/data_ingest/test_service.py` or `tests/service/test_data_ingest_fetch_tool.py`
- [X] T030 Harden semantic output validation in `modules/skill_lifecycle/skill_registry/usability.py`
- [X] T031 Correct remote command provider/source/mock metadata in `modules/skill_lifecycle/skill_registry/registry.py`, `modules/skill_lifecycle/skill_registry/acquisition_service.py`, and candidate presentation helpers
- [X] T032 Propagate city/location constraints before adapter defaults in `modules/data_ingest/core/connectors.py`, `modules/data_ingest/adapters/meituan_travel.py`, and `modules/orchestration/runtime/tools/data_ingest_fetch.py`

---

## Phase 9: Documentation And Validation

- [X] T033 [P] Add P2-8 architecture closeout in `docs/architecture/p2_8_complex_mainline_closeout.md`
- [X] T034 Update roadmap and capability matrices in `docs/feature_requirements/README.md`, `docs/feature_requirements/roadmap/README.md`, `docs/feature_requirements/roadmap/core_function_requirements.md`, `docs/feature_requirements/roadmap/capability_matrices/implementation_framework_core_function_matrix.md`, and `docs/feature_requirements/roadmap/capability_matrices/user_interaction_core_function_matrix.md`
- [X] T035 Update follow-up index/docs for P2-9 dialog policy, P2-10 formal renderer, P3, and P4 leftovers in `docs/architecture/followups/README.md` and relevant follow-up documents
- [X] T036 Run required automated validation commands and record results in `specs/022-p2-complex-mainline-closeout/quickstart.md`
- [X] T037 Run real `/api/chat` Shanghai complex scenario with real LLM/network/provider where available and record result/blockers in `specs/022-p2-complex-mainline-closeout/quickstart.md`
- [X] T038 Run mock pollution check, clean or document validation artifacts, and record evidence in `specs/022-p2-complex-mainline-closeout/quickstart.md`

---

## Phase 10: Bugfix Closeout - Trigger Input Inheritance

**Goal**: Saved complex personal-space assets carry confirmed execution inputs into P2-7 triggers so manual fire can reuse required parameters.

**Independent Test**: Save a complex asset with `trip_dates`, create a daily update trigger from natural language, confirm inherited `input_values`, and manual fire through personal-space with those values.

- [X] T039 [P] Add personal-space input persistence regression tests in `tests/personal_space/test_personal_space_service.py`
- [X] T040 [P] Add chat trigger inheritance and explicit override regression tests in `tests/service/test_chat_natural_language_continuation.py`
- [X] T041 [P] Add manual fire persisted-input regression tests in `tests/task_triggers/test_task_trigger_service.py`
- [X] T042 Add `default_inputs` and `last_successful_inputs` contracts to `shared/schemas/personal_space.py`
- [X] T043 Persist personal asset execution inputs with SQLite migration compatibility in `modules/personal_space/service.py` and `modules/personal_space/store.py`
- [X] T044 Save confirmed post-execution inputs and inherit them during trigger proposal in `modules/orchestration/api/chat_service.py`
- [X] T045 Update P2-8 docs and quickstart validation notes for trigger input inheritance in `docs/architecture/p2_8_complex_mainline_closeout.md` and `specs/022-p2-complex-mainline-closeout/quickstart.md`

---

## Dependencies & Execution Order

- Phase 1 before Phase 2.
- Phase 2 blocks all user-story implementation.
- US1, US2, and US3 are the MVP path and should complete before remote continuation and trigger regression acceptance.
- US4 depends on the auto-compose and acquisition foundations.
- US5 depends on chat candidate execution/save behavior.
- Provider/data-source hardening supports US2 through US5 and must complete before real validation.
- Documentation and validation depend on implementation completion.
- Bugfix closeout Phase 10 depends on US5 and is the final P2-8 trigger-input preservation correction.
- Bugfix closeout Phase 11 depends on Phases 1-10 and closes the remaining natural complex interaction gaps without creating a new feature number.

## Parallel Opportunities

- T001, T002, and T003 can start in parallel.
- T004 through T007 touch different modules and can be split after schemas are stable.
- Tests marked [P] can be developed independently in their existing test modules.
- Documentation T033 can begin once behavior is stable; T034/T035 should finish after validation facts are known.

## Implementation Strategy

1. Add contracts and failing tests.
2. Implement coverage and local matching.
3. Implement chat continuation and multi-skill auto-compose.
4. Implement auto-compose remote continuation.
5. Harden semantic verification, metadata, and data-source parameterization.
6. Confirm save/trigger regression.
7. Update docs and record automated/real validation.

---

## Phase 11: Bugfix Closeout 2 - Natural Complex Interaction Gaps

**Goal**: Prevent mismatched local/personal candidates, continue natural rejection, extract natural inputs, recover from auto-compose input mismatch, and render complex multi-result outputs.

**Independent Test**: A first-time Hangzhou family-trip request and a non-travel product-release meeting request do not accept wrong old candidates, can recover missing inputs naturally, and expose the main complex result rather than weather-only text.

- [X] T046 [P] Add LLM constraint mismatch and match routing tests in `tests/skill_library/test_natural_language_routing.py`
- [X] T047 [P] Add candidate mismatch continuation, natural input extraction, auto-compose input mismatch continuation, and complex renderer tests in `tests/service/test_chat_natural_language_continuation.py`
- [X] T048 Add `constraint_match` metadata contracts in `shared/schemas/natural_language_routing.py`
- [X] T049 Implement LLM-assisted request-vs-candidate constraint matching and mismatch demotion in `modules/skill_lifecycle/skill_registry/natural_language_routing_service.py`
- [X] T050 Implement natural candidate mismatch continuation in `modules/orchestration/api/chat_service.py`
- [X] T051 Implement natural input normalization and compatible field alias extraction in `modules/orchestration/api/chat_service.py` and routing validation input helpers
- [X] T052 Convert recoverable auto-compose input mismatch failures into input-completion pending state in `modules/orchestration/api/chat_service.py`
- [X] T053 Aggregate multi-first-level complex execution results in `modules/orchestration/api/chat_service.py`
- [X] T054 Update P2-8 spec, plan, tasks, quickstart, and architecture docs for bugfix closeout 2
- [X] T055 Run required automated validation, real travel validation, real non-travel validation, mock pollution check, and commit with `fix(p2-mainline): close natural complex interaction gaps`
