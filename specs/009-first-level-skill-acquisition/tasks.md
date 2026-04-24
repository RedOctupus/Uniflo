# Tasks: First-level Skill Retrieval And Acquisition

**Input**: Design documents from `/specs/009-first-level-skill-acquisition/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/first-level-acquisition.md, quickstart.md

**Constitution Gate**: `plan.md` confirms product positioning, reference boundary, implementation readiness, incremental delivery, and validation gates for this P2-2 slice.

**Tests**: Tests are required because the spec requires automated coverage for local hit, remote install, creation fallback, blocked install, runtime tool serialization, and bounded explanations.

**Organization**: Tasks are grouped by user story so local reuse, remote acquisition, creation fallback, and explanation/docs can be validated independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to
- Include exact file paths in descriptions

## Phase 1: Setup (Shared Context)

**Purpose**: Align active feature context and review existing P2-1/source boundaries.

- [x] T001 Align active feature context in `.specify/feature.json` and `AGENTS.md`
- [x] T002 Create spec-kit artifacts in `specs/009-first-level-skill-acquisition/`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Add contracts and service scaffolding required by every branch.

**CRITICAL**: No story work should begin until this phase is complete.

- [x] T003 Add acquisition schemas in `shared/schemas/skill_acquisition.py`
- [x] T004 Export acquisition schemas through `shared/schemas/__init__.py`
- [x] T005 Add acquisition service scaffold in `modules/data_ingest/skill_registry/acquisition_service.py`
- [x] T006 Export acquisition service through `modules/data_ingest/skill_registry/__init__.py` and `modules/data_ingest/public_api.py`

**Checkpoint**: Acquisition contracts and entrypoints exist.

---

## Phase 3: User Story 1 - Reuse Local First-level Skill (Priority: P1) MVP

**Goal**: Search local runnable first-level skills first and short-circuit on local hit.

**Independent Test**: A temporary local library with one matching runnable skill returns `local_hit` without invoking remote or creation fallback.

### Tests for User Story 1

- [x] T007 [P] [US1] Add local-hit service test in `tests/skill_library/test_skill_acquisition.py`

### Implementation for User Story 1

- [x] T008 [US1] Implement local search, runnable filtering, platform/category filtering, local result shaping, and `local_hit`/`local_miss` explanation in `modules/data_ingest/skill_registry/acquisition_service.py`

**Checkpoint**: Local acquisition branch works independently.

---

## Phase 4: User Story 2 - Acquire Remote First-level Skill After Local Miss (Priority: P2)

**Goal**: Search deterministic remote sources after local miss, install a remote hit, and verify it locally.

**Independent Test**: An injected fake remote source installs a bundle into a temporary local library and returns `remote_install`.

### Tests for User Story 2

- [x] T009 [P] [US2] Add remote-hit/install service test in `tests/skill_library/test_skill_acquisition.py`
- [x] T010 [P] [US2] Add remote install blocked test in `tests/skill_library/test_skill_acquisition.py`

### Implementation for User Story 2

- [x] T011 [US2] Implement remote source ordering, GitHub explicit-source guard, remote candidate selection, install invocation, local eligibility verification, `remote_hit`, `remote_install`, `remote_miss`, and blocked `failure` explanation in `modules/data_ingest/skill_registry/acquisition_service.py`

**Checkpoint**: Remote acquisition branch works independently with deterministic fake remotes.

---

## Phase 5: User Story 3 - Create Local First-level Skill After Local And Remote Miss (Priority: P3)

**Goal**: Complete the loop by invoking P2-1 controlled creation after local/remote miss.

**Independent Test**: Local and remote miss with valid creation fallback returns `local_create_fallback`.

### Tests for User Story 3

- [x] T012 [P] [US3] Add remote-miss creation fallback test in `tests/skill_library/test_skill_acquisition.py`
- [x] T013 [P] [US3] Add creation failure bounded-result test in `tests/skill_library/test_skill_acquisition.py`

### Implementation for User Story 3

- [x] T014 [US3] Implement P2-1 `SkillCreationService` fallback integration and created-skill result shaping in `modules/data_ingest/skill_registry/acquisition_service.py`

**Checkpoint**: Full local -> remote -> create fallback loop works.

---

## Phase 6: User Story 4 - Explain Every Branch And Keep Boundary Visible (Priority: P4)

**Goal**: Expose the service through the runtime tool and update docs with P2-2 boundary and validation.

**Independent Test**: Runtime tool output validates against the same result contract; docs clearly defer P2-3 and later work.

### Tests for User Story 4

- [x] T015 [P] [US4] Add runtime tool serialization test in `tests/skill_library/test_skill_acquisition.py`

### Implementation for User Story 4

- [x] T016 [US4] Add `SkillFirstLevelAcquireTool` in `modules/orchestration/runtime/tools/skill_registry.py` and lazy export in `modules/orchestration/runtime/tools/__init__.py`
- [x] T017 [US4] Add architecture doc `docs/architecture/first_level_skill_acquisition.md`
- [x] T018 [US4] Update `skills/README.md` with P2-2 first-level retrieval/acquisition boundary
- [x] T019 [US4] Update active roadmap/task docs with P2-2 status without reverting unrelated existing edits
- [x] T020 [US4] Finalize `specs/009-first-level-skill-acquisition/quickstart.md` with validation observations

**Checkpoint**: Explanation contract, runtime tool, and docs are complete.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Complete verification and delivery hygiene.

- [x] T021 Run `.venv/bin/pytest tests/skill_library/test_skill_acquisition.py tests/skill_library/test_creation_framework.py tests/skill_library/test_skill_sources.py -q`
- [x] T022 Run `.venv/bin/python -c "import modules.orchestration.runtime.tools.skill_registry"` and `.venv/bin/python -c "import apps.api.main"`
- [x] T023 Fix any P2-2 bugs found during validation and rerun affected tests
- [x] T024 Mark completed tasks in `specs/009-first-level-skill-acquisition/tasks.md`
- [x] T025 Commit the focused P2-2 implementation

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: complete
- **Foundational (Phase 2)**: blocks all stories
- **US1 (Phase 3)**: depends on foundational contracts/service scaffold
- **US2 (Phase 4)**: depends on US1 local miss branch
- **US3 (Phase 5)**: depends on US2 remote miss/blocked handling
- **US4 (Phase 6)**: depends on service result contract being stable
- **Polish (Phase 7)**: depends on all desired stories being complete

### Parallel Opportunities

- T007 can be written while foundational files are in place.
- T009 and T010 can run in parallel.
- T012 and T013 can run in parallel.
- T017 through T020 can run in parallel once behavior is stable.

## Implementation Strategy

### MVP First

1. Add acquisition schemas and service/public boundaries.
2. Implement local-first branch and validate local hit.
3. Add remote install branch and validate deterministic fake remote install.
4. Add creation fallback and validate full closure.
5. Add runtime tool, docs, quickstart, and final verification.
