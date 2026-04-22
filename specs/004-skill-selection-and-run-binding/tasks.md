# Tasks: Skill Selection and Run Binding

**Input**: Design documents from `/specs/004-skill-selection-and-run-binding/`  
**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/

**Constitution Gate**: `plan.md` confirms product positioning, reference boundary, implementation readiness, incremental delivery, and validation gates for this slice. Tasks below stay within the P1 single-skill automatic selection + run binding boundary and do not expand into multi-skill orchestration, scheduler, checkpoint/recovery, memory, recommendation, self-learning, full frontend pages, or historical `workflow` semantic rewrites.

**Tests**: Tests are required for this feature by the accepted spec and plan. Each user story includes concrete verification tasks covering success path, `no_skill_match`, `ambiguous_skill_match`, `unsupported_for_execution`, `003` bridge reuse, privacy, and compatibility regression.

**Organization**: Tasks are grouped by user story to preserve independent implementation and validation. Setup and foundational phases establish additive schema, classification, and persistence before selector policy and lifecycle integration.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (`US1`, `US2`, `US3`)
- Every task includes an exact file path

## Phase 1: Setup (Shared Documentation Context)

**Purpose**: Confirm the `004` design artifacts are the active implementation reference and keep the feature workspace aligned before code changes begin.

- [ ] T001 Verify `specs/004-skill-selection-and-run-binding/spec.md`, `specs/004-skill-selection-and-run-binding/plan.md`, `specs/004-skill-selection-and-run-binding/research.md`, `specs/004-skill-selection-and-run-binding/data-model.md`, `specs/004-skill-selection-and-run-binding/contracts/api.md`, `specs/004-skill-selection-and-run-binding/contracts/cli.md`, and `specs/004-skill-selection-and-run-binding/quickstart.md` remain synchronized with the current repository boundaries
- [ ] T002 Confirm `AGENTS.md` points at `specs/004-skill-selection-and-run-binding/plan.md` and keep the feature pointer in `.specify/feature.json` aligned with `specs/004-skill-selection-and-run-binding`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Add the minimum additive shared schema, bounded classification, and persistence support needed before selector policy and lifecycle hooks can be implemented.

**⚠️ CRITICAL**: No user story implementation should begin until this phase is complete.

- [X] T003 Update `shared/schemas/run.py` to add the additive selector-bounded classification, selector event enums, and any optional payload models needed for run-centric selector observability without altering existing run state/stage or `003` bridge enums
- [X] T004 Update `modules/audit_trace/store/run_store.py` to persist and round-trip the additive selector event payloads and any selector-related run field usage needed by `004` while keeping current run/plan/event/audit compatibility intact
- [X] T005 [P] Extend `tests/audit_trace/test_run_plan_event_store.py` to lock the additive selector event/classification persistence contract and verify no regression in legacy event ordering or decoding

**Checkpoint**: Additive shared schema and store support are ready. Selector service and lifecycle integration can now proceed.

---

## Phase 3: User Story 1 - Bind One Skill Before Approval Bridge (Priority: P1) 🎯 MVP

**Goal**: Automatically select one clear single skill for the current run and bind it to `run.second_level_skill_id` before approval, so `003` can reuse it without manual mutation.

**Independent Test**: Create or replan a run with a clear single-skill match, verify the run stays in confirmation state with a persisted binding, then approve and confirm the `003` bridge consumes the stored binding directly.

### Tests for User Story 1

- [ ] T006 [P] [US1] Add unit coverage in `tests/business_logic/test_run_skill_selector.py` for selector input shaping, one clear active executable match, and deterministic success-path binding decisions
- [ ] T007 [P] [US1] Extend `tests/service/test_run_plan_actions.py` to verify create-path and replan-path selection hook behavior, `run.second_level_skill_id` writeback, and approve-path reuse by the `003` execution bridge

### Implementation for User Story 1

- [ ] T008 [P] [US1] Add selector-specific models and result structures in `modules/business_logic/models/skill_route.py` for single-skill selection outcome, candidate summaries, and plan-version-scoped binding results
- [ ] T009 [P] [US1] Add `modules/business_logic/services/run_skill_selector.py` to build minimum selector input from run goal, plan summary/steps, normalized semantics, and bounded run context, and to query local manifests through `modules/data_ingest/public_api.py`
- [ ] T010 [US1] Refine `modules/business_logic/services/skill_router.py` so ranking remains bounded, deterministic, and reusable by the new run selector without turning it into a multi-skill orchestrator
- [ ] T011 [P] [US1] Add `modules/orchestration/run/skill_selector.py` to own lifecycle timing, bind successful selector results to `run.second_level_skill_id`, and prepare selector outcomes for run-engine integration
- [ ] T012 [US1] Update `modules/orchestration/run/engine.py` to invoke the selector after initial plan creation and replan completion, keep the run in confirmation, and persist per-plan-version binding outcomes before approval
- [ ] T013 [US1] Update `modules/business_logic/services/approved_plan_executor.py` only as needed to preserve `run.second_level_skill_id` as the authoritative bridge input and to avoid selector-policy drift into execution logic

**Checkpoint**: A run with a clear single-skill match can be created or replanned, stays in confirmation, writes `run.second_level_skill_id`, and `003` can consume that binding on approve without manual setup.

---

## Phase 4: User Story 2 - Explain Why Binding Failed or Degraded (Priority: P1)

**Goal**: Return one explicit, bounded, and auditable selector outcome when no valid single-skill binding exists.

**Independent Test**: Drive `no_skill_match`, `ambiguous_skill_match`, and `unsupported_for_execution` cases and verify the run remains queryable, unbound, and explicit through ordered events and additive audit-safe visibility.

### Tests for User Story 2

- [ ] T014 [P] [US2] Extend `tests/business_logic/test_run_skill_selector.py` to cover `no_skill_match`, `ambiguous_skill_match`, `unsupported_for_execution`, inactive manifest rejection, and bounded explanation sanitization
- [ ] T015 [P] [US2] Extend `tests/service/test_run_plan_actions.py` to verify unbound selector outcomes on create/replan remain explicit, do not start execution, and do not require manual run mutation on approve

### Implementation for User Story 2

- [ ] T016 [US2] Extend `modules/business_logic/services/run_skill_selector.py` to classify `no_skill_match`, `ambiguous_skill_match`, and `unsupported_for_execution` as bounded selector outcomes with safe candidate summaries and deterministic tie handling
- [ ] T017 [US2] Update `modules/orchestration/run/skill_selector.py` to clear or leave unset `run.second_level_skill_id` on unbound outcomes and to emit run-owned selector failure results without changing confirmation semantics
- [ ] T018 [US2] Update `modules/orchestration/run/engine.py` to persist plan-version-aware failure outcomes across initial plan and replan paths and to keep reject / replan / approve control flow compatible with `001` and `003`

**Checkpoint**: Unbound selector outcomes are explicit, bounded, auditable, and distinguishable as `no_skill_match`, `ambiguous_skill_match`, or `unsupported_for_execution`.

---

## Phase 5: User Story 3 - Keep Existing Contract Surfaces Compatible (Priority: P1)

**Goal**: Surface selector success and failure through additive run/event/audit behavior without changing existing API, CLI, store, or persistence responsibilities.

**Independent Test**: Re-run create/status/plan/events/audit API and CLI flows and verify envelopes stay compatible while additive selector events, run binding state, and audit relation refs remain queryable and safe.

### Tests for User Story 3

- [ ] T019 [P] [US3] Extend `tests/service/test_run_plan_api.py` to verify additive selector behavior on create, plan, status, approve reuse of `003`, and compatibility for success plus all three bounded selector failure classes
- [ ] T020 [P] [US3] Extend `tests/service/test_run_plan_cli.py` to verify CLI create/status/plan/events compatibility with additive selector visibility and `003` bridge reuse
- [ ] T021 [P] [US3] Extend `tests/service/test_run_timeline_audit_api.py` to verify ordered selector events, additive `uses_skill` relation refs, and correct distinction between selector outcomes and later `003` bridge failures
- [ ] T022 [P] [US3] Extend `tests/service/test_run_plan_privacy.py` to verify selector explanations, candidate summaries, events, and audit payloads remain bounded and do not leak prompts, provider output, secrets, stack traces, or unrestricted paths

### Implementation for User Story 3

- [ ] T023 [US3] Update `modules/orchestration/run/skill_selector.py` and `modules/orchestration/run/engine.py` to emit additive selector success/failure events and run binding lifecycle events in deterministic order
- [ ] T024 [US3] Update `modules/audit_trace/store/run_store.py` and `modules/orchestration/run/engine.py` to persist additive selector-related `AuditRelationRef` entries, especially `uses_skill`, while keeping audit response shapes unchanged
- [ ] T025 [US3] Update `modules/orchestration/api/api.py`, `modules/orchestration/api/run_service.py`, and `apps/workflow_cli/main.py` only as needed to serialize additive selector outcomes compatibly without introducing selector policy into API or CLI layers

**Checkpoint**: Existing API/CLI/status/plan/events/audit surfaces remain compatible while exposing additive selector visibility and preserving `003` approve-bridge reuse.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Close the feature with end-to-end validation guidance, completion gating, and lightweight cleanup that spans all stories.

- [ ] T026 [P] Update `specs/004-skill-selection-and-run-binding/quickstart.md` so the verification flow, minimal validation command, and manual API/CLI checks reflect the implemented selector success path, `no_skill_match`, `ambiguous_skill_match`, `unsupported_for_execution`, and `003` bridge handoff
- [ ] T027 Run the minimum completion gate from `specs/004-skill-selection-and-run-binding/quickstart.md` and record the exact passing command set for `tests/business_logic/test_run_skill_selector.py`, `tests/service/test_run_plan_actions.py`, `tests/service/test_run_plan_api.py`, `tests/service/test_run_plan_cli.py`, `tests/service/test_run_timeline_audit_api.py`, `tests/service/test_run_plan_privacy.py`, and `tests/audit_trace/test_run_plan_event_store.py`
- [ ] T028 Perform final cleanup across `shared/schemas/run.py`, `modules/business_logic/services/run_skill_selector.py`, `modules/business_logic/services/skill_router.py`, `modules/orchestration/run/skill_selector.py`, `modules/orchestration/run/engine.py`, and `modules/audit_trace/store/run_store.py` to remove dead paths, confirm reject / replan / approve non-regression, and keep the slice inside `004` scope

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies; can start immediately
- **Foundational (Phase 2)**: Depends on Setup; blocks all user story implementation
- **User Story 1 (Phase 3)**: Depends on Foundational; establishes the minimum runnable selector-to-bridge closed loop
- **User Story 2 (Phase 4)**: Depends on US1 lifecycle integration and extends it with bounded failure outcomes
- **User Story 3 (Phase 5)**: Depends on US1 and US2 behavior so compatibility, audit, API, CLI, and privacy regression can validate the full selector surface
- **Polish (Phase 6)**: Depends on all desired user stories being complete

### User Story Dependencies

- **US1**: Can start after Phase 2; no dependency on other stories
- **US2**: Depends on US1 selector policy and lifecycle hook existing
- **US3**: Depends on US1 and US2 additive behavior being implemented so compatibility and privacy regressions can assert the complete surface

### Within Each User Story

- Test tasks should be written or updated before implementation tasks are considered done
- Shared schema and persistence precede selector service work
- Selector policy precedes run lifecycle hook and binding writeback
- Lifecycle hook and writeback precede events/audit compatibility work
- Compatibility work precedes final quickstart and completion gate execution

### Parallel Opportunities

- T005 can run in parallel with schema review once T003 and T004 are defined
- T006 and T007 can run in parallel at the start of US1
- T008, T009, and T011 can run in parallel after Phase 2 because they touch different files
- T014 and T015 can run in parallel at the start of US2
- T019, T020, T021, and T022 can run in parallel once US1 and US2 implementation is stable
- T026 can run in parallel with late regression stabilization once the verification surface is clear

---

## Parallel Example: User Story 1

```bash
# Launch US1 test scaffolding in parallel:
Task: "T006 [US1] Add unit coverage in tests/business_logic/test_run_skill_selector.py"
Task: "T007 [US1] Extend tests/service/test_run_plan_actions.py"

# Launch independent US1 implementation tasks in parallel after Phase 2:
Task: "T008 [US1] Add selector-specific models in modules/business_logic/models/skill_route.py"
Task: "T009 [US1] Add modules/business_logic/services/run_skill_selector.py"
Task: "T011 [US1] Add modules/orchestration/run/skill_selector.py"
```

## Parallel Example: User Story 3

```bash
# Launch compatibility and regression tasks in parallel once selector behavior is stable:
Task: "T019 [US3] Extend tests/service/test_run_plan_api.py"
Task: "T020 [US3] Extend tests/service/test_run_plan_cli.py"
Task: "T021 [US3] Extend tests/service/test_run_timeline_audit_api.py"
Task: "T022 [US3] Extend tests/service/test_run_plan_privacy.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational additive schema and persistence
3. Complete Phase 3: User Story 1
4. **STOP and VALIDATE**: confirm a clear single-skill run binds before approval and `003` reuses the stored binding

### Incremental Delivery

1. Setup + Foundational establish bounded selector contracts
2. Add US1 for the minimum single-skill bind-and-reuse closed loop
3. Add US2 for explicit `no_skill_match`, `ambiguous_skill_match`, and `unsupported_for_execution`
4. Add US3 for API/CLI/events/audit/privacy/store compatibility hardening
5. Finish with quickstart, completion gate, and cleanup

### Suggested MVP Scope

- Phase 1
- Phase 2
- Phase 3 (US1)

This is the smallest increment that removes the manual `run.second_level_skill_id` dependency for the happy path and proves `003` bridge reuse.

### Minimal Completion Gate

The minimum completion gate for the full slice is:

- T003-T028 complete
- all selector classifications implemented and covered
- `003` bridge reuse verified on approve
- API / CLI / events / audit / store / privacy regressions passing

### Minimal Validation Command

```bash
.venv/bin/pytest \
  tests/business_logic/test_run_skill_selector.py \
  tests/service/test_run_plan_actions.py \
  tests/service/test_run_plan_api.py \
  tests/service/test_run_plan_cli.py \
  tests/service/test_run_timeline_audit_api.py \
  tests/service/test_run_plan_privacy.py \
  tests/audit_trace/test_run_plan_event_store.py \
  -q
```

---

## Notes

- `[P]` tasks touch different files and can run in parallel once their dependencies are satisfied
- API/CLI/store/persistence tasks are strictly limited to additive compatibility, serialization, persistence, and regression work
- No task in this file should expand into multi-skill composition, full skill graph orchestration, scheduler, checkpoint/recovery, memory, recommendation, self-learning, full frontend pages, or multi-agent refactors
- No task should introduce a second execution mainline or rewrite new public business semantics back into historical `workflow` terminology
