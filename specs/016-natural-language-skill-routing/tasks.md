# Tasks: P2-6A Natural-language Second-level Routing

**Input**: Design documents from `/specs/016-natural-language-skill-routing/`  
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

## Phase 1: Setup

- [X] T001 Inspect existing P2-5 public API, personal-space public API, second-level definition storage, API route, and main agent tool collection in `modules/skill_lifecycle/public_api.py`, `modules/personal_space/public_api.py`, `modules/skill_lifecycle/skill_registry/second_level_service.py`, `modules/orchestration/api/api.py`, and `modules/orchestration/agents/manus.py`
- [X] T002 [P] Confirm feature artifacts exist in `specs/016-natural-language-skill-routing/spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/natural-language-routing-public-api.md`, and `quickstart.md`

## Phase 2: Foundational

- [X] T003 [P] Add natural-language routing shared schemas in `shared/schemas/natural_language_routing.py`
- [X] T004 [P] Add focused schema/classification tests in `tests/skill_library/test_natural_language_routing.py`
- [X] T005 Export P2-6A public API names from `modules/skill_lifecycle/public_api.py`
- [X] T006 Add route service shell with injectable dependencies in `modules/skill_lifecycle/skill_registry/natural_language_routing_service.py`

## Phase 3: User Story 1 - Classify Main Interaction Requests (Priority: P1)

**Goal**: Classify chat, simple first-level, second-level, and clarification inputs without unnecessary skill calls.

**Independent Test**: Routing pure chat and simple first-level inputs returns structured route decisions and does not call second-level search or P2-5.

- [X] T007 [P] [US1] Add tests for chat-only, first-level, second-level, and clarification classification in `tests/skill_library/test_natural_language_routing.py`
- [X] T008 [US1] Implement deterministic route classification in `modules/skill_lifecycle/skill_registry/natural_language_routing_service.py`
- [X] T009 [US1] Return structured chat-only, first-level, and clarification results with explanations in `modules/skill_lifecycle/skill_registry/natural_language_routing_service.py`

## Phase 4: User Story 2 - Reuse Local Second-level Skills Before Creating (Priority: P1)

**Goal**: Search personal-space assets first, then local second-level definitions, and return confirmation-gated candidates on hit.

**Independent Test**: A matching personal-space asset wins over a local definition; a local definition is returned when no personal asset matches.

- [X] T010 [P] [US2] Add tests for personal-space hit, local definition hit, stale asset skip, and duplicate merge preference in `tests/skill_library/test_natural_language_routing.py`
- [X] T011 [US2] Implement personal-space asset search and definition enrichment in `modules/skill_lifecycle/skill_registry/natural_language_routing_service.py`
- [X] T012 [US2] Implement local second-level definition scan and malformed/inactive skip behavior in `modules/skill_lifecycle/skill_registry/natural_language_routing_service.py`
- [X] T013 [US2] Implement deterministic metadata scoring, match reasons, summaries, candidate merge, and pending confirmation gates in `modules/skill_lifecycle/skill_registry/natural_language_routing_service.py`

## Phase 5: User Story 3 - Fallback To P2-5 On Local Miss (Priority: P2)

**Goal**: On complex reusable local miss, call P2-5 and return an auto-composed pending candidate.

**Independent Test**: A local miss calls the injected P2-5 public API once and never searches Market or remote second-level sources.

- [X] T014 [P] [US3] Add local-miss fallback and P2-5 failure tests in `tests/skill_library/test_natural_language_routing.py`
- [X] T015 [US3] Implement P2-5 fallback call with `auto_save=false` in `modules/skill_lifecycle/skill_registry/natural_language_routing_service.py`
- [X] T016 [US3] Convert successful P2-5 result into an auto-composed pending candidate and structured failures into bounded route failures in `modules/skill_lifecycle/skill_registry/natural_language_routing_service.py`

## Phase 6: User Story 4 - Main Interaction Surfaces (Priority: P3)

**Goal**: Expose route behavior through public API, runtime tool, main agent tool collection, prompt guidance, and HTTP route.

**Independent Test**: Runtime/API adapters delegate thinly and the main agent tool collection includes `natural_language_interaction_route`.

- [X] T017 [P] [US4] Add runtime tool delegation and tool collection tests in `tests/skill_library/test_natural_language_routing.py`
- [X] T018 [P] [US4] Add API route test in `tests/personal_space/test_personal_space_api.py`
- [X] T019 [US4] Add `NaturalLanguageInteractionRouteTool` to `modules/orchestration/runtime/tools/skill_registry.py`
- [X] T020 [US4] Export route tool from `modules/orchestration/runtime/tools/__init__.py`
- [X] T021 [US4] Register route tool in `modules/orchestration/agents/manus.py`
- [X] T022 [US4] Update main agent guidance in `modules/orchestration/prompts/manus.py`
- [X] T023 [US4] Add thin `POST /api/interaction/route` adapter in `modules/orchestration/api/api.py`

## Phase 7: Docs, Validation, And Regression

- [X] T024 [P] Update roadmap/current facts docs for P2-6A completion and P2-6B/C/P2-7 boundaries in `docs/feature_requirements/roadmap/core_function_requirements.md`
- [X] T025 [P] Update capability matrices and testing docs in `docs/feature_requirements/roadmap/capability_matrices/user_interaction_core_function_matrix.md`, `docs/feature_requirements/roadmap/capability_matrices/implementation_framework_core_function_matrix.md`, and `docs/feature_requirements/testing/e2e_flows.md`
- [X] T026 Run `.venv/bin/pytest tests/skill_library/test_natural_language_routing.py -q`
- [X] T027 Run `.venv/bin/pytest tests/skill_library/test_auto_composition.py -q`
- [X] T028 Run `.venv/bin/pytest tests/skill_library/test_skill_acquisition.py tests/skill_library/test_skill_sources.py tests/skill_library/test_second_level_skill.py -q`
- [X] T029 Run `.venv/bin/pytest tests/personal_space -q`
- [X] T030 Run `.venv/bin/pytest tests/service/test_api_startup_import.py -q`
- [X] T031 Run `.venv/bin/python -c "import modules.skill_lifecycle.public_api; import modules.orchestration.runtime.tools.skill_registry; import apps.api.main"`
- [X] T032 Perform real API/chat validation for chat-only, first-level route, local second-level hit, local miss P2-5 fallback, and main tool reachability; record results in `specs/016-natural-language-skill-routing/quickstart.md`
- [X] T033 Mark completed tasks in `specs/016-natural-language-skill-routing/tasks.md`
- [X] T034 Run spec-kit git commit workflow for final staged P2-6A changes

## Dependencies & Execution Order

- Phase 1 before all implementation.
- Phase 2 blocks all user stories.
- US1 classification should complete before US2/US3 routing decisions.
- US2 local search should complete before US3 fallback.
- US4 adapters depend on the public API and service contract.
- Validation depends on all selected user stories being complete.

## Parallel Opportunities

- T002, T003, and T004 can run in parallel after T001.
- T007 and T010 can be prepared while service shell exists.
- T017 and T018 can run in parallel after public API behavior is stable.
- T024 and T025 can run in parallel with final regression once behavior is fixed.

## Implementation Strategy

1. Complete contracts and service shell.
2. Implement classification MVP and verify side-effect-free chat/first-level routes.
3. Implement local reuse search and candidate confirmation gates.
4. Implement P2-5 miss fallback.
5. Add runtime/API/main-agent surfaces.
6. Run regressions and real validation.
