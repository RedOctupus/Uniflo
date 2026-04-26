# Tasks: First-level Skill Retrieval And Acquisition Acceptance Completion

**Input**: Design documents from `/specs/009-first-level-skill-acquisition/`
**Prerequisites**: spec.md, plan.md, research.md, data-model.md, contracts/first-level-acquisition.md, quickstart.md

**Constitution Gate**: `plan.md` confirms this remains P2-2 only and excludes P2-3/P2-4/P2-5/P2-6/P3.

**Tests**: Required for every switch combination, remote confirmation gate, disabled-path call proof, bounded failure, runtime tool contract, and import/startup checks.

## Phase 1: Setup (Spec-kit Alignment)

**Purpose**: Bring existing 009 spec-kit artifacts up to the acceptance completion scope before implementation.

- [x] T001 Update `specs/009-first-level-skill-acquisition/spec.md` for natural-language input, path switches, remote confirmation, fallback, live validation, and non-goals
- [x] T002 Update `specs/009-first-level-skill-acquisition/plan.md`, `research.md`, `data-model.md`, `contracts/first-level-acquisition.md`, and `quickstart.md`
- [x] T003 Regenerate this task list in `specs/009-first-level-skill-acquisition/tasks.md` for P2-2 acceptance completion

---

## Phase 2: Foundational Contracts (Blocking Prerequisites)

**Purpose**: Update schemas and helpers used by all user stories.

- [x] T004 Add switch, confirmation, pending-candidate, and disabled-stage contract fields in `shared/schemas/skill_acquisition.py`
- [x] T005 Add bounded natural-language acquisition need interpretation helper in `modules/data_ingest/skill_registry/acquisition_service.py`
- [x] T006 Fix SkillsMP base URL handling without key leakage in `modules/data_ingest/providers/skillsmp_client.py` and `modules/data_ingest/skill_registry/sources/skillsmp.py`

**Checkpoint**: Contracts can represent disabled paths, pending remote confirmation, and natural-language search hints.

---

## Phase 3: User Story 1 - Natural-language Local Search (Priority: P1)

**Goal**: Local search can use natural-language needs, can be disabled, and short-circuits on hit.

**Independent Test**: Local-only natural-language weather request returns `local_hit` with zero remote/create calls.

### Tests for User Story 1

- [x] T007 [P] [US1] Add local-only natural-language hit and local-disabled call-proof tests in `tests/skill_library/test_skill_acquisition.py`

### Implementation for User Story 1

- [x] T008 [US1] Implement normalized local search, local switch handling, `local_disabled`, `local_hit`, and `local_miss` behavior in `modules/data_ingest/skill_registry/acquisition_service.py`

**Checkpoint**: Local-only and local-disabled scenarios pass.

---

## Phase 4: User Story 2 - Remote Confirmation And Install (Priority: P2)

**Goal**: Remote search can be disabled, remote hit returns pending confirmation, and install happens only after confirmation.

**Independent Test**: Remote-only fake source first returns `remote_confirmation_required` with zero install calls, then confirmed request returns `remote_install`.

### Tests for User Story 2

- [x] T009 [P] [US2] Add remote-only pending confirmation and confirmed install tests in `tests/skill_library/test_skill_acquisition.py`
- [x] T010 [P] [US2] Add remote-disabled, remote rejection, and install-failure tests in `tests/skill_library/test_skill_acquisition.py`

### Implementation for User Story 2

- [x] T011 [US2] Implement remote switch handling, pending confirmation result, confirmed install path, rejection handling, install failure handling, and local runnable verification in `modules/data_ingest/skill_registry/acquisition_service.py`
- [x] T012 [US2] Extend `skill_first_level_acquire` parameters for switches and confirmation fields in `modules/orchestration/runtime/tools/skill_registry.py`

**Checkpoint**: Remote-only and confirmation scenarios pass without pre-confirm install.

---

## Phase 5: User Story 3 - Controlled Creation Fallback (Priority: P3)

**Goal**: Creation fallback can be independently enabled/disabled and only runs when enabled paths do not produce a runnable skill.

**Independent Test**: Create-only request skips local/remote, calls P2-1 controlled creation, and returns `local_create_fallback`.

### Tests for User Story 3

- [x] T013 [P] [US3] Add create-only, local+create, remote+create, and create-disabled tests in `tests/skill_library/test_skill_acquisition.py`

### Implementation for User Story 3

- [x] T014 [US3] Implement create switch handling, `create_disabled`, controlled creation fallback after miss/reject/failure, and bounded create failure in `modules/data_ingest/skill_registry/acquisition_service.py`

**Checkpoint**: Creation fallback combinations pass and P2-1 boundary is preserved.

---

## Phase 6: User Story 4 - Full Matrix, Runtime Contract, Docs (Priority: P4)

**Goal**: All switch combinations, runtime tool contract, docs, and validation evidence are complete.

**Independent Test**: All-enabled short-circuit/fallback tests pass; runtime tool returns the same result contract; docs describe P2-2 boundary.

### Tests for User Story 4

- [x] T015 [P] [US4] Add all-enabled short-circuit/fallback, bounded failure, runtime tool, and import/startup tests in `tests/skill_library/test_skill_acquisition.py`

### Implementation for User Story 4

- [x] T016 [US4] Update `docs/architecture/first_level_skill_acquisition.md` with completed P2-2 behavior and live validation rules
- [x] T017 [US4] Update `skills/README.md` with first-level acquisition confirmation and switch semantics
- [x] T018 [US4] Update `specs/009-first-level-skill-acquisition/quickstart.md` with observed automated/live validation results

**Checkpoint**: Contract, tool, docs, and test matrix are complete.

---

## Phase 7: Polish & Delivery

**Purpose**: Verify, fix, record validation, and commit.

- [x] T019 Run `.venv/bin/pytest tests/skill_library/test_skill_acquisition.py -q`
- [x] T020 Run `.venv/bin/pytest tests/skill_library/test_creation_framework.py tests/skill_library/test_skill_sources.py -q`
- [x] T021 Run `.venv/bin/python -c "import modules.orchestration.runtime.tools.skill_registry"` and `.venv/bin/python -c "import apps.api.main"`
- [x] T022 Run real LLM natural-language validation and record results in `specs/009-first-level-skill-acquisition/quickstart.md`
- [x] T023 Attempt live SkillsMP validation, rerun with escalation on sandbox/network failure, and record success or provider/environment blocker in `specs/009-first-level-skill-acquisition/quickstart.md`
- [x] T024 Fix any bugs found during validation and rerun affected checks
- [x] T025 Mark completed tasks in `specs/009-first-level-skill-acquisition/tasks.md`
- [x] T026 Commit focused changes with message `fix(skill-acquisition): complete p2-2 acceptance gates`

---

## Phase 8: Remote Install Usability Gate (P2-2 Acceptance Completion)

**Purpose**: Ensure confirmed remote installs are directly usable before returning `remote_install`.

- [x] T027 Update `specs/009-first-level-skill-acquisition/spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/first-level-acquisition.md`, and `quickstart.md` for remote usability gate scope
- [x] T028 [P] Add dependency confirmation and usability verification contract fields in `shared/schemas/skill_acquisition.py`
- [x] T029 [P] Add remote usability verifier for dependency extraction, allowlisted dependency install, and minimum execution verification in `modules/data_ingest/skill_registry/usability.py`
- [x] T030 Add dependency confirmation handling and remote usability gate integration in `modules/data_ingest/skill_registry/acquisition_service.py`
- [x] T031 Extend `skill_first_level_acquire` dependency confirmation and verification parameters in `modules/orchestration/runtime/tools/skill_registry.py`
- [x] T032 [P] Add automated tests for dependency confirmation, dependency rejection, allowlisted dependency install, agent-browser missing dependency, bash minimum command selection, and execution verification failure in `tests/skill_library/test_skill_acquisition.py`
- [x] T033 [P] Add source/import regression tests for SkillsMP preferred source-ref install behavior and direct usability verification helpers in `tests/skill_library/test_skill_sources.py`
- [x] T034 Update `docs/architecture/first_level_skill_acquisition.md`, `skills/README.md`, and `specs/009-first-level-skill-acquisition/quickstart.md` with remote usability gate behavior and observed validation
- [x] T035 Run targeted pytest and import/startup checks
- [x] T036 Run real DeepSeek + SkillsMP validation for weather remote install execution verification and agent-browser dependency-gate behavior
- [x] T037 Mark Phase 8 tasks complete and commit focused changes

---

## Dependencies & Execution Order

- Phase 1 is complete before implementation.
- Phase 2 blocks all user-story phases.
- US1 local search should land before US2 remote confirmation.
- US2 remote confirmation should land before US3 remote reject/failure fallback.
- US4 docs and validation evidence depend on stable behavior.
- Phase 7 runs after all behavior and docs are complete.
- Phase 8 is a follow-on P2-2 acceptance completion and must update contracts before implementation.

## Parallel Opportunities

- T007 can run in parallel with T004/T005 once schema names are known.
- T009 and T010 can run in parallel because they use the same fake remote test harness.
- T016 and T017 can run in parallel after behavior is stable.

## Implementation Strategy

1. Update schemas and service helpers.
2. Implement local switch and natural-language matching.
3. Implement remote switch, pending confirmation, and confirmed install.
4. Implement controlled creation fallback switch and bounded failure.
5. Extend runtime tool and docs.
6. Run automated checks, live validations, bugfix loops, task marking, and commit.
7. Add remote usability gate contracts, verifier, integration, tests, validation evidence, and commit without entering P2-3.
