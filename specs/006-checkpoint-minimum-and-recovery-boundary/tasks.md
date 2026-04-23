# Tasks: Checkpoint Minimum And Recovery Boundary

**Input**: Design documents from `/specs/006-checkpoint-minimum-and-recovery-boundary/`  
**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/

**Constitution Gate**: `plan.md` confirms this slice stays inside the current P1 run-owned execution boundary. Tasks below must not expand into scheduler/background orchestration, heavy runtime replay, multi-agent recovery graphs, memory/recommendation, frontend redesign, or a second execution mainline.

**Tests**: Tests are required by the accepted spec and plan. Each user story includes concrete regression and validation tasks.

**Organization**: Tasks are grouped by user story so checkpoint recording, recovery, and compatibility remain independently understandable and verifiable.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (`US1`, `US2`, `US3`)
- Every task includes an exact file path

## Phase 1: Setup (Documentation And Feature Alignment)

**Purpose**: Lock the repository onto the `006` feature context and keep spec-kit artifacts synchronized before code changes begin.

- [X] T001 Verify `specs/006-checkpoint-minimum-and-recovery-boundary/spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/api.md`, `contracts/cli.md`, and `quickstart.md` stay aligned with the accepted recovery boundary
- [X] T002 Confirm `.specify/feature.json` and `AGENTS.md` point at `specs/006-checkpoint-minimum-and-recovery-boundary`

---

## Phase 2: Foundational (Blocking Schema And Store Prerequisites)

**Purpose**: Introduce the additive checkpoint and recovery contract foundation required by all user stories.

**⚠️ CRITICAL**: No user story work should begin until this phase is complete.

- [X] T003 Update `shared/schemas/run.py` to formalize additive checkpoint kind/status/recovery enums plus the expanded `RunCheckpoint` and recovery payload/request models
- [X] T004 [P] Update `modules/audit_trace/store/run_store.py` to extend `run_checkpoints` storage additively, keep old rows readable, and support latest eligible checkpoint lookup plus status invalidation helpers
- [X] T005 [P] Add checkpoint schema/store coverage in `tests/` by extending `tests/test_phase_5.py` or adding a focused checkpoint persistence regression file for serialization, migration compatibility, and eligible-checkpoint lookup

**Checkpoint**: Shared schema and persistence support the minimal checkpoint model without breaking old rows.

---

## Phase 3: User Story 1 - Record Checkpoints On The Real Mainline (Priority: P1) 🎯 MVP

**Goal**: Record bounded checkpoints on the real approve/execute mainline and expose them through audit/event surfaces.

**Independent Test**: Create a run, approve it, inspect status/events/audit, and verify approval/execution/terminal checkpoint metadata is present and privacy-safe.

### Tests for User Story 1

- [X] T006 [P] [US1] Extend `tests/service/test_run_plan_actions.py` to cover approval-boundary checkpoint creation, execution-boundary checkpoint creation, terminal checkpoint creation, and checkpoint invalidation after replan
- [X] T007 [P] [US1] Extend `tests/service/test_run_timeline_audit_api.py` and `tests/service/test_run_plan_privacy.py` to verify additive checkpoint audit/event payloads remain bounded and privacy-safe
- [X] T008 [P] [US1] Extend `tests/service/test_run_plan_api.py` and `tests/service/test_run_plan_cli.py` to lock transport compatibility for additive checkpoint metadata without envelope breakage

### Implementation for User Story 1

- [X] T009 [US1] Update `modules/orchestration/run/execution_bridge.py` to emit the minimal lifecycle metadata needed for checkpoint creation without leaking runtime internals
- [X] T010 [US1] Update `modules/orchestration/run/engine.py` to create approval, execution, completion, and failure checkpoints on the real approve/bridge path and surface expanded checkpoint metadata in audit queries
- [X] T011 [US1] Align or demote legacy checkpoint helpers in `modules/orchestration/run/engine.py` so the real approve/execute path is the authoritative checkpoint lifecycle

**Checkpoint**: The real mainline creates bounded checkpoints and existing audit/event consumers remain compatible.

---

## Phase 4: User Story 2 - Recover From An Eligible Checkpoint Through The Same Mainline (Priority: P1)

**Goal**: Provide one controlled recovery action that restores from an eligible checkpoint and re-enters the same execution bridge path.

**Independent Test**: Trigger a controlled failure, recover from the latest eligible checkpoint for the current approved plan version, and verify the run re-enters the same bridge; verify stale or invalid checkpoints are rejected without mutation.

### Tests for User Story 2

- [X] T012 [P] [US2] Extend `tests/service/test_run_plan_actions.py` to cover recovery rejection cases, successful recovery, and repeated failure visibility after recovery
- [X] T013 [P] [US2] Extend `tests/service/test_run_plan_api.py` to cover `POST /api/runs/{run_id}/checkpoints/{checkpoint_id}/recover` success and failure behavior
- [X] T014 [P] [US2] Extend `tests/service/test_run_plan_cli.py` to cover the new `run-plan recover` command and bounded recovery errors

### Implementation for User Story 2

- [X] T015 [US2] Add the bounded recovery action and validation flow to `modules/orchestration/run/engine.py`, including latest-eligible-checkpoint enforcement and re-entry into the same execution bridge
- [X] T016 [US2] Add the recovery API route under `apps/api/` and any touched service wiring so responses stay aligned with the existing `{run, plan, event}` summary shape
- [X] T017 [US2] Add the recovery CLI command in `apps/workflow_cli/` so it maps cleanly to the new run-owned recovery action

**Checkpoint**: Eligible failures can be recovered through the same execution bridge; unsupported recoveries fail explicitly and safely.

---

## Phase 5: User Story 3 - Keep Checkpoint Semantics Compatible And Privacy-Safe (Priority: P2)

**Goal**: Preserve `003`-`005` compatibility and ensure checkpoint/recovery output stays additive and privacy-safe.

**Independent Test**: Run `003`/`004`/`005` critical regressions for create -> bind -> approve -> execute and verify checkpoint metadata is additive across API, CLI, audit, and privacy surfaces.

### Tests for User Story 3

- [X] T018 [P] [US3] Extend `tests/service/test_run_plan_privacy.py` and any touched audit tests to verify recovery events and checkpoint metadata redact prompts, tokens, provider output, and unrestricted paths
- [X] T019 [P] [US3] Extend `tests/business_logic/test_run_skill_selector.py` and `tests/skill_library/test_factory.py` only as needed to confirm `005` create/bind behavior still works with checkpoint additions
- [X] T020 [P] [US3] Extend or verify `tests/service/test_run_plan_api.py`, `tests/service/test_run_plan_cli.py`, and `tests/service/test_run_timeline_audit_api.py` for additive compatibility when older checkpoint rows lack new fields

### Implementation for User Story 3

- [X] T021 [US3] Harden `modules/audit_trace/store/run_store.py`, `shared/schemas/run.py`, and `modules/orchestration/run/engine.py` for legacy checkpoint-row compatibility and bounded payload redaction
- [X] T022 [US3] Add any required follow-up documentation under `docs/architecture/followups/` and update `docs/architecture/followups/README.md` if broader recovery expansion remains deferred

**Checkpoint**: Compatibility and privacy boundaries hold for both old checkpoint rows and the new mainline checkpoint model.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Finish task bookkeeping, run automated and real validation, and prepare the slice for commit.

- [X] T023 [P] Update `specs/006-checkpoint-minimum-and-recovery-boundary/quickstart.md` if implementation or validation commands drift from the planned flow
- [X] T024 Run the minimum regression gate from `specs/006-checkpoint-minimum-and-recovery-boundary/quickstart.md` and record the exact passing command set
- [X] T025 Perform real-scene validation for normal execution, controlled failure, checkpoint query, and recovery behavior, then record the results in `specs/006-checkpoint-minimum-and-recovery-boundary/quickstart.md` or final close-out summary
- [X] T026 Mark completed tasks in `specs/006-checkpoint-minimum-and-recovery-boundary/tasks.md`, do final cleanup across touched files, and prepare the slice for commit

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies
- **Foundational (Phase 2)**: Depends on Setup and blocks all user stories
- **US1 (Phase 3)**: Depends on Foundational and establishes the authoritative checkpoint lifecycle
- **US2 (Phase 4)**: Depends on US1 because recovery relies on real-mainline checkpoint creation
- **US3 (Phase 5)**: Depends on US1 and US2 so compatibility/privacy hardening reflects the final checkpoint and recovery model
- **Polish (Phase 6)**: Depends on all user stories being complete

### User Story Dependencies

- **US1**: Can start after Phase 2
- **US2**: Depends on US1
- **US3**: Depends on US1 and US2

### Parallel Opportunities

- T004 and T005 can run in parallel after T003
- T006, T007, and T008 can run in parallel at the start of US1
- T012, T013, and T014 can run in parallel at the start of US2
- T018, T019, and T020 can run in parallel at the start of US3
- T023 and documentation portions of T022 can run in parallel once implementation stabilizes

---

## Parallel Example: User Story 1

```bash
Task: "T006 [US1] Extend tests/service/test_run_plan_actions.py"
Task: "T007 [US1] Extend tests/service/test_run_timeline_audit_api.py and tests/service/test_run_plan_privacy.py"
Task: "T008 [US1] Extend tests/service/test_run_plan_api.py and tests/service/test_run_plan_cli.py"
```

## Parallel Example: User Story 2

```bash
Task: "T012 [US2] Extend tests/service/test_run_plan_actions.py for recovery flows"
Task: "T013 [US2] Extend tests/service/test_run_plan_api.py for recovery route coverage"
Task: "T014 [US2] Extend tests/service/test_run_plan_cli.py for run-plan recover"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1
2. Complete Phase 2
3. Complete Phase 3
4. Validate approval/execute checkpoint creation on the real mainline

### Incremental Delivery

1. Additive checkpoint schema and store support
2. Real-mainline checkpoint creation
3. Controlled recovery action
4. Compatibility/privacy hardening, real validation, and follow-up documentation

### Minimal Completion Gate

- Expanded `RunCheckpoint` model and store compatibility are in place
- Real approve/execute path records bounded checkpoints
- Recovery works only from the latest eligible checkpoint and reuses the same bridge
- `003` / `004` / `005` regressions remain green
- Automated and real-scene validation complete
