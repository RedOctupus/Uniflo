# Tasks: P2-2 Remote Skill Usability Verification Hardening

**Input**: Design documents from `/specs/014-remote-skill-usability-hardening/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/
**Constitution Gate**: Passed in plan.md.
**Tests**: Required by the feature specification.
**Organization**: Tasks are grouped by user story to enable independent implementation and testing.

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Preserve reproduction evidence and confirm implementation targets.

- [X] T001 Record initial real SkillsMP false-positive reproduction in `specs/014-remote-skill-usability-hardening/quickstart.md`
- [X] T002 [P] Inspect existing registry install selection in `modules/skill_lifecycle/skill_registry/registry.py`
- [X] T003 [P] Inspect existing usability verification in `modules/skill_lifecycle/skill_registry/usability.py`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Shared helpers needed by all hardening stories.

- [X] T004 Add stable blocked-reason constants/helpers in `modules/skill_lifecycle/skill_registry/usability.py`
- [X] T005 Add installed identity matching helper in `modules/skill_lifecycle/skill_registry/usability.py`
- [X] T006 Add remote install context pass-through from `modules/skill_lifecycle/skill_registry/sources/skillsmp.py` to `modules/skill_lifecycle/skill_registry/registry.py`

---

## Phase 3: User Story 1 - Reject Wrong Installed Remote Skill (Priority: P1)

**Goal**: Multi-skill remote packages select the correct child skill or fail with a structured mismatch.

**Independent Test**: Deterministic package with `find-skills` and weather child must not return `remote_install` for the wrong child.

### Tests for User Story 1

- [X] T007 [P] [US1] Add multi-skill matching selection test in `tests/skill_library/test_skill_sources.py`
- [X] T008 [P] [US1] Add installed `find-skills` mismatch acquisition test in `tests/skill_library/test_skill_acquisition.py`

### Implementation for User Story 1

- [X] T009 [US1] Score SkillsMP child skills by source_ref, candidate metadata, parsed skill identity, and need terms in `modules/skill_lifecycle/skill_registry/registry.py`
- [X] T010 [US1] Reject installed identity mismatch before remote success in `modules/skill_lifecycle/skill_registry/acquisition_service.py`

---

## Phase 4: User Story 2 - Reject Semantically Invalid Execution Output (Priority: P1)

**Goal**: Command success is accepted only when output is semantically usable for the acquisition need.

**Independent Test**: Successful outputs containing no-result text, unresolved placeholders, usage/help, and command-not-found text fail verification.

### Tests for User Story 2

- [X] T011 [P] [US2] Add semantic mismatch output tests in `tests/skill_library/test_skill_acquisition.py`
- [X] T012 [P] [US2] Add command-not-found and skills-add failure tests in `tests/skill_library/test_skill_acquisition.py`

### Implementation for User Story 2

- [X] T013 [US2] Validate command output and report payload semantics in `modules/skill_lifecycle/skill_registry/usability.py`
- [X] T014 [US2] Validate DataResult-oriented weather forecast outputs in `modules/skill_lifecycle/skill_registry/usability.py`
- [X] T015 [US2] Map semantic failures to `execution_verification_failed` blocked reasons in `modules/skill_lifecycle/skill_registry/acquisition_service.py`

---

## Phase 5: User Story 3 - Preserve Gates and Existing Local Flows (Priority: P2)

**Goal**: Existing local, confirmation, dependency, creation fallback, P2-3, and P2-4 behavior remains intact.

**Independent Test**: Existing focused regression commands pass after hardening.

### Tests for User Story 3

- [X] T016 [US3] Run focused skill acquisition/source regressions with `.venv/bin/pytest tests/skill_library/test_skill_acquisition.py tests/skill_library/test_skill_sources.py -q`
- [X] T017 [US3] Run data_ingest/startup regressions with `.venv/bin/pytest tests/data_ingest/test_service.py tests/service/test_data_ingest_fetch_tool.py tests/service/test_api_startup_import.py -q`
- [X] T018 [US3] Run personal-space regressions with `.venv/bin/pytest tests/personal_space -q`
- [X] T019 [US3] Run import/startup check in repository root

### Implementation for User Story 3

- [X] T020 [US3] Update docs follow-up for SkillsMP upstream candidate quality in `docs/architecture/followups/remote_skill_provider_governance.md`
- [X] T021 [US3] Update final real validation results in `specs/014-remote-skill-usability-hardening/quickstart.md`

---

## Final Phase: Polish & Cross-Cutting Concerns

**Purpose**: Final verification and cleanup.

- [X] T022 Ensure no `.env`, workspace artifacts, `skill_runs`, `__pycache__`, or temp remote install directories are staged
- [X] T023 Run real LLM and SkillsMP validation with proxy envs disabled and record results in `specs/014-remote-skill-usability-hardening/quickstart.md`
- [X] T024 Review `git diff` for scope and schema churn before commit

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies.
- **Foundational (Phase 2)**: Depends on setup.
- **User Story 1 and 2**: Depend on foundational helpers and may be implemented sequentially because they touch shared files.
- **User Story 3**: Depends on US1 and US2 implementation.
- **Polish**: Depends on all selected stories.

### User Story Dependencies

- **US1**: Required for MVP false-positive fix.
- **US2**: Required before returning any `remote_install` after command execution.
- **US3**: Regression and documentation closure.

### Parallel Opportunities

- T002 and T003 can run in parallel.
- T007 and T008 can be written in parallel.
- T011 and T012 can be written in parallel.
- Regression commands can be run after code implementation.

## Implementation Strategy

1. Complete Setup and Foundational helper tasks.
2. Implement US1 install identity matching and verify wrong child skill rejection.
3. Implement US2 semantic output validation and verify command false positives fail.
4. Run US3 regressions and real validation.
5. Update docs/spec artifacts and commit with the requested message.
