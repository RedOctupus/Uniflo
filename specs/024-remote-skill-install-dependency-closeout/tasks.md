# Tasks: P2-10 Remote Skill Install And Dependency Execution Closeout

**Input**: Design documents from `/specs/024-remote-skill-install-dependency-closeout/`  
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/  
**Tests**: Required by feature specification.

## Phase 1: Setup

- [X] T001 Verify current branch, working tree scope, and existing remote validation pollution before implementation
- [X] T002 [P] Inspect remote install/source identity code in modules/skill_lifecycle/skill_registry/registry.py and modules/skill_lifecycle/skill_registry/sources/skillsmp.py
- [X] T003 [P] Inspect acquisition/usability/dependency code in modules/skill_lifecycle/skill_registry/acquisition_service.py and modules/skill_lifecycle/skill_registry/usability.py
- [X] T004 [P] Inspect chat and auto-compose continuation code in modules/orchestration/api/chat_service.py and modules/skill_lifecycle/skill_registry/auto_composition_service.py

---

## Phase 2: Foundational

- [X] T005 Add remote install evidence and verification error-code fields in shared/schemas/skill_acquisition.py
- [X] T006 Add remote identity evidence helpers and bounded output summaries in modules/skill_lifecycle/skill_registry/usability.py
- [X] T007 Add install child-skill evidence pass-through in modules/skill_lifecycle/skill_registry/registry.py and modules/skill_lifecycle/skill_registry/sources/skillsmp.py

---

## Phase 3: User Story 1 - Confirmed Remote Install Is Identity-Safe (Priority: P1)

**Goal**: `remote_install` is returned only when the installed Skill matches the confirmed remote candidate and acquisition need.

**Independent Test**: Deterministic SkillsMP/package fixtures prove match success and installed mismatch failure.

### Tests for User Story 1

- [X] T008 [P] [US1] Add identity-match success and evidence tests in tests/skill_library/test_skill_acquisition.py
- [X] T009 [P] [US1] Add installed mismatch and child-skill ranking tests in tests/skill_library/test_skill_sources.py
- [X] T010 [P] [US1] Add install failure mapping tests for remote_install_failed and skills_add_failed in tests/skill_library/test_skill_acquisition.py

### Implementation for User Story 1

- [X] T011 [US1] Harden SkillsMP child Skill ranking and selected child evidence in modules/skill_lifecycle/skill_registry/registry.py
- [X] T012 [US1] Enforce candidate/package/manifest/parsed identity matching before remote success in modules/skill_lifecycle/skill_registry/acquisition_service.py
- [X] T013 [US1] Map install and identity failures to stable error codes and evidence in modules/skill_lifecycle/skill_registry/acquisition_service.py

---

## Phase 4: User Story 2 - Remote Skills Must Be Actually Executable (Priority: P1)

**Goal**: Post-install verification proves meaningful execution for the acquisition need.

**Independent Test**: Verification rejects command missing, help/usage, placeholder, empty, mock/demo, no-result, unrelated, and location-mismatched outputs.

### Tests for User Story 2

- [X] T014 [P] [US2] Add verification rejection tests in tests/skill_library/test_skill_acquisition.py
- [X] T015 [P] [US2] Add command/document Skill selected-command evidence tests in tests/skill_library/test_skill_acquisition.py

### Implementation for User Story 2

- [X] T016 [US2] Expand semantic verification checks and mock/demo detection in modules/skill_lifecycle/skill_registry/usability.py
- [X] T017 [US2] Attach selected command, output summary, semantic status, and error code to usability results in modules/skill_lifecycle/skill_registry/usability.py

---

## Phase 5: User Story 3 - Dependency Confirmation And Resume (Priority: P1)

**Goal**: Dependency operations require explicit confirmation, rejection is honest, and successful install resumes verification.

**Independent Test**: Acquisition and chat tests cover pending, ambiguous, reject, failed install, successful install, and verification continuation.

### Tests for User Story 3

- [X] T018 [P] [US3] Add dependency rejection and dependency_install_failed tests in tests/skill_library/test_skill_acquisition.py
- [X] T019 [P] [US3] Add dependency pending ambiguous/confirm/reject chat tests in tests/service/test_chat_natural_language_continuation.py

### Implementation for User Story 3

- [X] T020 [US3] Return structured dependency cancellation/failure instead of create fallback after rejection in modules/skill_lifecycle/skill_registry/acquisition_service.py
- [X] T021 [US3] Preserve dependency plan evidence and resume verification after confirmed install in modules/skill_lifecycle/skill_registry/acquisition_service.py
- [X] T022 [US3] Ensure chat dependency continuation preserves pending on ambiguous replies in modules/orchestration/api/chat_service.py

---

## Phase 6: User Story 4 - Mainline Continuation Stays Honest (Priority: P2)

**Goal**: Remote/dependency pending resumes correctly from chat, streaming, P2-5, and P2-8 paths.

**Independent Test**: Continuation tests prove remaining acquisition, assembly, validation, candidate confirmation, or structured failure.

### Tests for User Story 4

- [X] T023 [P] [US4] Add auto-compose remote/dependency continuation tests in tests/skill_library/test_auto_composition.py
- [X] T024 [P] [US4] Add streaming remote/dependency safety tests in tests/service/test_chat_natural_language_continuation.py
- [X] T025 [P] [US4] Add P2-9 regression coverage calls in tests/service/test_chat_natural_language_continuation.py if gaps are found

### Implementation for User Story 4

- [X] T026 [US4] Preserve confirmed source/dependency evidence through first-level chat continuation in modules/orchestration/api/chat_service.py
- [X] T027 [US4] Preserve remote/dependency continuation evidence through auto-compose resume in modules/skill_lifecycle/skill_registry/auto_composition_service.py
- [X] T028 [US4] Return structured remote/dependency failures without generic chat fallback in modules/orchestration/api/chat_service.py

---

## Phase 7: Documentation And Validation

- [X] T029 [P] Update docs/feature_requirements P2 status for P2-10 completion and next P2 order
- [X] T030 [P] Update docs/architecture/followups/remote_skill_provider_governance.md with P2-10 outcome and remaining P4 governance boundary
- [X] T031 [P] Add validation report in specs/024-remote-skill-install-dependency-closeout/validation-report.md
- [X] T032 Run required automated pytest commands and record results in quickstart/validation report
- [X] T033 Run real `.env` LLM/SkillsMP validation, requesting elevated network if sandbox blocks it
- [X] T034 Clean validation-created Skills, second-level Skills, personal-space assets, triggers, logs, and runtime artifacts
- [X] T035 Run git diff --check and final staged-scope review

---

## Dependencies & Execution Order

- Phase 1 before all implementation work.
- Phase 2 before user stories.
- US1 and US2 are blocking for successful `remote_install`.
- US3 depends on foundational evidence and verification fields.
- US4 depends on US1-US3 acquisition outcomes.
- Documentation and validation run after implementation.

## Parallel Opportunities

- T002, T003, and T004 can run in parallel.
- Test tasks within each user story can be prepared in parallel when they touch different files.
- Documentation updates can run in parallel with final validation report drafting after code stabilizes.

## Implementation Strategy

1. Establish evidence/error-code foundations.
2. Fix identity matching and install failure honesty.
3. Harden verification output checks.
4. Fix dependency rejection/install/resume behavior.
5. Wire chat and auto-compose continuation evidence.
6. Run automated and real validation, clean artifacts, and commit with `speckit-git-commit`.
