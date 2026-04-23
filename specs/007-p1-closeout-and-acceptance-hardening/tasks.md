# Tasks: P1 Closeout And Acceptance Hardening

**Input**: Design documents from `/specs/007-p1-closeout-and-acceptance-hardening/`  
**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/

**Constitution Gate**: `plan.md` confirms this slice is a P1 closeout and acceptance-hardening slice only. Tasks below must not introduce a second execution mainline, chat/session/run full unification, multi-skill orchestration, scheduler, memory, recommendation, or frontend expansion.

**Tests**: Tests are required by the accepted spec and plan. The closeout must run the fixed regression gate and add regression coverage for any minimal blocker fix discovered during final validation.

**Organization**: Tasks are grouped by user story so documentation/state synchronization, acceptance hardening, and blocker-fix handling remain independently traceable.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (`US1`, `US2`, `US3`)
- Every task includes an exact file path

## Phase 1: Setup (Spec-Kit Context And Closeout Baseline)

**Purpose**: Lock the repository onto the `007` feature context and confirm closeout scope before implementation work begins.

- [X] T001 Verify `specs/007-p1-closeout-and-acceptance-hardening/spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/api.md`, `contracts/cli.md`, and `quickstart.md` remain aligned with the accepted P1 closeout boundary
- [X] T002 Confirm `.specify/feature.json` and `AGENTS.md` point at `specs/007-p1-closeout-and-acceptance-hardening`
- [X] T003 Inspect current status surfaces in `docs/feature_requirements/roadmap/` and `docs/architecture/followups/` to identify wording that materially contradicts the shipped `001`-`006` P1 run chain

---

## Phase 2: Foundational (Closeout Documentation Skeleton)

**Purpose**: Create the documentation foundation required before validation and any blocker-fix loop can be completed.

**⚠️ CRITICAL**: No acceptance closeout should be declared until this phase is complete.

- [X] T004 Create the canonical closeout / acceptance document under `docs/architecture/` for the shipped `001`-`006` P1 run chain
- [X] T005 [P] Update `docs/feature_requirements/roadmap/core_function_requirements.md` so current P1 closeout framing matches repository truth
- [X] T006 [P] Update `docs/feature_requirements/roadmap/capability_matrices/implementation_framework_core_function_matrix.md` so shipped run-chain items reflect accepted P1 completion rather than stale partial status
- [X] T007 [P] Update `docs/feature_requirements/roadmap/README.md` only if its current wording needs sync with the new closeout framing

**Checkpoint**: The repository has a canonical closeout document and the active roadmap surfaces are ready for synchronized acceptance wording.

---

## Phase 3: User Story 1 - Declare P1 Complete (Priority: P1) 🎯 MVP

**Goal**: Make the repository state explicit and consistent about what `001`-`006` delivered, what P1 now guarantees, and what remains follow-up.

**Independent Test**: Read the canonical closeout document plus synchronized roadmap/follow-up docs and verify they consistently distinguish shipped P1 scope from accepted deferred work.

### Tests for User Story 1

- [X] T008 [P] [US1] Review `docs/architecture/` and `docs/feature_requirements/roadmap/` content for contradictions against the current shipped run chain and record the required wording changes in `specs/007-p1-closeout-and-acceptance-hardening/quickstart.md`

### Implementation for User Story 1

- [X] T009 [US1] Write the `P1 complete now`, `accepted residual follow-ups`, and `explicitly not part of P1` sections in the new closeout document under `docs/architecture/`
- [X] T010 [US1] Summarize what `001` through `006` each delivered in the new closeout document under `docs/architecture/`
- [X] T011 [US1] Update `docs/architecture/followups/README.md` so the follow-up index aligns with the P1 closeout classification and references any newly confirmed deferred issues

**Checkpoint**: A reviewer can read the repo docs and understand exactly why the current run chain qualifies as P1 complete and what remains deferred.

---

## Phase 4: User Story 2 - Freeze Acceptance And Validation Entry Points (Priority: P1)

**Goal**: Consolidate the exact automated regression gate and the exact real-scene validation flow for the shipped P1 mainline.

**Independent Test**: Execute the runbook in `specs/007-p1-closeout-and-acceptance-hardening/quickstart.md` and confirm it covers planner, binding, approve/execute, timeline/audit/privacy, checkpoint, and recovery behavior.

### Tests for User Story 2

- [X] T012 [P] [US2] Run the fixed automated regression gate from `specs/007-p1-closeout-and-acceptance-hardening/quickstart.md` and record the exact passing command set and results in that same file
- [X] T013 [P] [US2] Perform planner-backed real-scene validation using the flow in `specs/007-p1-closeout-and-acceptance-hardening/quickstart.md` and record the exact observed outcomes there

### Implementation for User Story 2

- [X] T014 [US2] Refine `specs/007-p1-closeout-and-acceptance-hardening/quickstart.md` so it becomes the canonical acceptance runbook for automated and real-scene validation
- [X] T015 [US2] Update the new closeout document under `docs/architecture/` with the final acceptance evidence summary, including automated regression coverage and real-scene validation results

**Checkpoint**: The repo has one repeatable regression gate and one repeatable real-scene validation flow for P1 closeout, both with recorded evidence.

---

## Phase 5: User Story 3 - Fix Only Acceptance Blockers (Priority: P2)

**Goal**: If validation exposes a real blocker in the shipped mainline, fix it minimally, add regression coverage, rerun validation, and document broader issues as follow-up instead of expanding scope.

**Independent Test**: Cause the validation loop to fail only if an actual blocker is present; after a minimal fix, the affected tests and full closeout gate pass, or a broader issue is documented as follow-up.

### Tests for User Story 3

- [X] T016 [P] [US3] If a validation failure is discovered, add or tighten the affected regression coverage under `tests/business_logic/`, `tests/service/`, `tests/audit_trace/`, `tests/skill_library/`, or `tests/test_phase_5.py`

### Implementation for User Story 3

- [X] T017 [US3] If a validation blocker is discovered, apply the smallest viable fix in `modules/orchestration/run/`, `modules/business_logic/services/`, `modules/audit_trace/store/`, `shared/schemas/`, or directly affected `apps/` files
- [X] T018 [US3] If a discovered issue is broader than minimal hardening, record it in `docs/architecture/followups/` and index it from `docs/architecture/followups/README.md` instead of implementing it here
- [X] T019 [US3] Rerun the directly affected tests and then rerun the full closeout regression gate after any blocker fix

**Checkpoint**: Any discovered blocker is either fixed minimally with regression coverage or explicitly deferred through the follow-up mechanism.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Finalize task bookkeeping, prepare the repo for commit, and produce the closing summary.

- [X] T020 [P] Update `specs/007-p1-closeout-and-acceptance-hardening/quickstart.md` and the new closeout document under `docs/architecture/` with the final exact validation record
- [X] T021 Mark completed tasks in `specs/007-p1-closeout-and-acceptance-hardening/tasks.md`
- [X] T022 Review touched docs and code for final cleanup, making sure `007` stayed within closeout scope
- [X] T023 Prepare the final slice summary and commit the `007` closeout work

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies
- **Foundational (Phase 2)**: Depends on Setup and blocks user stories
- **US1 (Phase 3)**: Depends on Foundational
- **US2 (Phase 4)**: Depends on US1 because the acceptance runbook should reflect the synchronized closeout framing
- **US3 (Phase 5)**: Depends on US2 because blocker fixes are driven only by final validation outcomes
- **Polish (Phase 6)**: Depends on all prior phases

### User Story Dependencies

- **US1**: Can start after Phase 2
- **US2**: Depends on US1
- **US3**: Depends on US2

### Parallel Opportunities

- T005, T006, and T007 can run in parallel after T004
- T012 and T013 can run in parallel once the acceptance runbook is stable enough to execute
- T016 can run in parallel with T017 only if a concrete blocker has already been identified and scoped
- T020 and T022 can run in parallel after validation work is complete

---

## Parallel Example: User Story 1

```bash
Task: "T005 Update docs/feature_requirements/roadmap/core_function_requirements.md"
Task: "T006 Update docs/feature_requirements/roadmap/capability_matrices/implementation_framework_core_function_matrix.md"
Task: "T007 Update docs/feature_requirements/roadmap/README.md if required"
```

## Parallel Example: User Story 2

```bash
Task: "T012 Run the fixed automated regression gate from specs/007-p1-closeout-and-acceptance-hardening/quickstart.md"
Task: "T013 Perform planner-backed real-scene validation from specs/007-p1-closeout-and-acceptance-hardening/quickstart.md"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1
2. Complete Phase 2
3. Complete Phase 3
4. Verify the repository can now state clearly what P1 includes and excludes

### Incremental Delivery

1. Create spec-kit and closeout document foundation
2. Synchronize roadmap and follow-up wording
3. Freeze regression and real-scene validation entrypoints
4. Fix only blocker-level issues if validation reveals them
5. Finalize closeout evidence and commit

### Minimal Completion Gate

- Canonical closeout / acceptance documentation exists in the main docs tree
- Roadmap and follow-up docs align with shipped `001`-`006` truth
- `specs/007.../quickstart.md` contains the exact regression gate and real-scene validation flow
- Automated regression passes
- Real-scene validation passes or is blocked only by explicitly recorded environment prerequisites
- Any discovered blocker is fixed minimally with regression coverage or deferred explicitly via follow-up docs
