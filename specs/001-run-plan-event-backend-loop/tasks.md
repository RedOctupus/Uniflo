# Tasks: Run Plan Event Backend Loop

**Input**: Design documents from `specs/001-run-plan-event-backend-loop/`  
**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [data-model.md](./data-model.md), [contracts/](./contracts/), [quickstart.md](./quickstart.md)

**Constitution Gate**: Passed in [plan.md](./plan.md). This task list stays within P1 Run / Plan / Event / Audit scope and does not include market, scheduler, memory, feedback, recommendation, self-learning, full skill reuse/creation, full checkpoint restore, or frontend page implementation.

**Tests**: Required for this feature. Test tasks are included before or alongside the corresponding implementation tasks, and API/CLI validation is part of the completion gate.

**Organization**: Tasks are primarily grouped by user story to preserve independent delivery, with each task carrying a `Workstream=` marker for Shared Contracts, Backend, Testing, or Frontend Compatibility.

## Workstream Index

### 1. Shared Contracts

Must complete before backend behavior depends on new shapes:

- T001, T003, T004, T005 stabilize schema boundaries, enum names, event shape, minimal refs, and serialization.
- T006 validates schema construction and privacy-safe reference rules.
- T007 documents deferred contract boundaries so market/scheduler/memory/recommendation/self-learning do not enter this slice.

Fields/statuses required this round:

- `Run`: `run_id`, `session_id`, `owner_id`, `source`, `target_type`, `target_id`, `state`, `stage`, `environment`, `artifact_refs`, `relation_refs`, `created_at`, `updated_at`, `parent_run_id`.
- `Plan`: `plan_id`, `run_id`, `version`, `status`, `summary`, `steps`, `risks`, `confirmation_required`, `supersedes_plan_id`, `superseded_by_plan_id`, `created_at`, `updated_at`.
- `RunEvent`: `event_id`, `run_id`, `session_id`, `event_type`, `stage`, `state`, `seq`, `timestamp`, `payload`, `visibility`.
- `Checkpoint`, `RunEnvironment`, `ArtifactRef`, `AuditRelationRef`: minimal safe reference/query placeholders only.

Deferred from Shared Contracts:

- Full checkpoint restore state.
- Full artifact content lifecycle.
- Full skill relation graph.
- Market, scheduler, memory, feedback, recommendation, self-learning schemas.

### 2. Backend

Mainline task sequence:

- T009-T014 establish run-plan persistence, event sequencing, and lifecycle service boundaries.
- T019-T023 implement run creation and plan generation.
- T027-T033 implement approve/reject/replan and validation.
- T037-T041 implement run/plan/event/audit API queries.
- T044-T046 implement CLI validation path.

### 3. Testing

Tests are not deferred to the end:

- T006 validates contracts before backend implementation.
- T015-T017 validate stores and transition foundations.
- T018, T024, T025 validate create-run-and-plan story.
- T026, T034, T035 validate plan action story.
- T036, T042, T043 validate timeline/audit story.
- T047 validates CLI flow.
- T049 runs focused and full backend verification.

### 4. Frontend Compatibility

No UI implementation is included:

- T008 documents exact deferred UI boundaries.
- T048 verifies backend response fields required by future chat/run, plan-control, and timeline/audit consumers.
- Frontend page work, browser tests, Vite workflow, and UI redesign remain deferred.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Task can run in parallel after dependencies are satisfied.
- **[Story]**: User-story task label; setup/foundation/polish tasks intentionally omit story labels.
- Each task includes `Workstream=`, `Depends=`, `Files=`, `Validation=`, and `Parallelizable=`.

## Phase 1: Setup and Contract Orientation

**Purpose**: Establish the feature-specific execution surface and confirm where new work lands.

- [x] T001 [P] Create contract orientation notes mapping existing schema names to P1 contract names; Workstream=Shared Contracts; Depends=None; Files=`specs/001-run-plan-event-backend-loop/tasks.md`, `shared/schemas/run.py`; Validation=review mapping against `docs/feature_requirements/shared_contracts/schemas/run_plan_event.md`; Parallelizable=Yes
- [x] T002 [P] Inspect existing API and CLI entrypoints for route/command insertion points; Workstream=Backend; Depends=None; Files=`modules/orchestration/api/api.py`, `modules/orchestration/api/run_service.py`, `apps/workflow_cli/main.py`; Validation=record selected insertion points in implementation notes or task comments; Parallelizable=Yes
- [x] T003 [P] Add or extend P1 enum definitions for run state/stage, plan status/action, event visibility/type, reference status, and shareability; Workstream=Shared Contracts; Depends=T001; Files=`shared/schemas/run.py`; Validation=`.venv/bin/pytest tests/service tests/audit_trace tests/business_logic -q` after schema tests exist; Parallelizable=Yes
- [x] T004 [P] Add P1 schema models for `Plan`, `PlanStep`, `PlanActionRequest`, `RunEvent`, `RunEnvironment`, `ArtifactRef`, and `AuditRelationRef`; Workstream=Shared Contracts; Depends=T001; Files=`shared/schemas/run.py`; Validation=schema unit tests instantiate all required objects; Parallelizable=Yes
- [x] T005 Add response serialization helpers or adapter models that expose contract-aligned `Run` fields without breaking existing run callers; Workstream=Shared Contracts; Depends=T003,T004; Files=`shared/schemas/run.py`; Validation=existing run tests still pass and new response tests assert P1 field names; Parallelizable=No
- [x] T006 [P] Add shared contract unit tests for required fields, enum validation, minimal references, and no raw private payloads; Workstream=Testing; Depends=T003,T004; Files=`tests/service/test_run_plan_event_contracts.py`; Validation=`.venv/bin/pytest tests/service/test_run_plan_event_contracts.py -q`; Parallelizable=Yes
- [x] T007 [P] Add deferred-boundary assertions for unsupported `edit`, market, scheduler, memory, feedback, recommendation, self-learning, and full checkpoint restore; Workstream=Shared Contracts; Depends=T003,T004; Files=`tests/service/test_run_plan_event_contracts.py`, `shared/schemas/run.py`; Validation=tests prove unsupported/deferred values are explicit; Parallelizable=Yes
- [x] T008 [P] Document frontend compatibility and deferred UI boundaries in the feature contracts after schema naming is finalized; Workstream=Frontend Compatibility; Depends=T003,T004; Files=`specs/001-run-plan-event-backend-loop/contracts/frontend-compatibility.md`; Validation=contract lists backend-only completion proof and deferred UI items; Parallelizable=Yes

**Checkpoint**: Shared contracts are stable enough for backend implementation.

## Phase 2: Foundational Backend Prerequisites

**Purpose**: Build persistence and service foundations that all user stories need.

**Critical**: No user-story implementation should proceed until run/plan/event persistence and lifecycle helpers exist.

- [x] T009 Extend run store initialization for plans, plan versions/supersession, ordered run events with per-run `seq`, artifact refs, and audit relation refs; Workstream=Backend; Depends=T005; Files=`modules/audit_trace/store/run_store.py`; Validation=store tests can create/read plan and ordered events; Parallelizable=No
- [x] T010 Add store methods for `save_plan`, `get_latest_plan`, `get_plan`, `update_plan_status`, and `supersede_plan`; Workstream=Backend; Depends=T009; Files=`modules/audit_trace/store/run_store.py`; Validation=`tests/audit_trace/test_run_plan_event_store.py`; Parallelizable=No
- [x] T011 Add store methods for atomic `append_run_event` with monotonic `seq` and deterministic conflict behavior; Workstream=Backend; Depends=T009; Files=`modules/audit_trace/store/run_store.py`; Validation=sequence tests reject or handle conflicts deterministically; Parallelizable=No
- [x] T012 [P] Add store methods for minimal checkpoint, artifact ref, and audit relation ref query/append behavior; Workstream=Backend; Depends=T009; Files=`modules/audit_trace/store/run_store.py`; Validation=reference query tests return explicit arrays; Parallelizable=Yes
- [x] T013 Add run lifecycle transition table and validation helper for this slice; Workstream=Backend; Depends=T003,T005; Files=`modules/orchestration/run/engine.py`; Validation=transition tests cover legal and illegal paths; Parallelizable=No
- [x] T014 Add event emission helper that appends state/stage/plan events with safe bounded payloads; Workstream=Backend; Depends=T011,T013; Files=`modules/orchestration/run/engine.py`; Validation=service tests assert emitted event type, state/stage, visibility, and seq; Parallelizable=No
- [x] T015 [P] Add store tests for plan persistence, latest-plan lookup, supersession, and missing plan behavior; Workstream=Testing; Depends=T010; Files=`tests/audit_trace/test_run_plan_event_store.py`; Validation=`.venv/bin/pytest tests/audit_trace/test_run_plan_event_store.py -q`; Parallelizable=Yes
- [x] T016 [P] Add store tests for per-run event sequencing and deterministic sequence conflict behavior; Workstream=Testing; Depends=T011; Files=`tests/audit_trace/test_run_plan_event_store.py`; Validation=`.venv/bin/pytest tests/audit_trace/test_run_plan_event_store.py -q`; Parallelizable=Yes
- [x] T017 [P] Add lifecycle service tests for allowed transitions, illegal transition rejection, and singular terminal state; Workstream=Testing; Depends=T013,T014; Files=`tests/service/test_run_plan_lifecycle.py`; Validation=`.venv/bin/pytest tests/service/test_run_plan_lifecycle.py -q`; Parallelizable=Yes

**Checkpoint**: Foundation ready; user stories can be implemented in priority order, with selected tasks parallelized after dependencies are met.

## Phase 3: User Story 1 - Create Run and Plan (Priority: P1) MVP

**Goal**: A valid task creates a traceable run and returns a structured plan before execution proceeds.

**Independent Test**: Submit one task through API or CLI and verify response includes a run reference, structured plan, awaiting-confirmation state, and initial ordered events.

### Tests for User Story 1

- [x] T018 [P] [US1] Add API contract test for `POST /api/runs` returning run and plan fields; Workstream=Testing; Depends=T006,T015,T017; Files=`tests/service/test_run_plan_api.py`; Validation=`.venv/bin/pytest tests/service/test_run_plan_api.py -q`; Parallelizable=Yes

### Implementation for User Story 1

- [x] T019 [US1] Implement `create_run_for_task` service path with owner/source/target/session/message metadata; Workstream=Backend; Depends=T013,T014; Files=`modules/orchestration/run/engine.py`; Validation=service test creates run with contract-aligned fields; Parallelizable=No
- [x] T020 [P] [US1] Implement minimal structured plan generation from task and existing planner normalization; Workstream=Backend; Depends=T004,T010; Files=`modules/business_logic/services/planner.py`; Validation=planner test returns summary, risks, and at least one ordered step; Parallelizable=Yes
- [x] T021 [US1] Persist generated plan and link `has_plan` audit relation during run creation; Workstream=Backend; Depends=T010,T012,T019,T020; Files=`modules/orchestration/run/engine.py`, `modules/audit_trace/store/run_store.py`; Validation=store/API tests find latest plan and relation ref; Parallelizable=No
- [x] T022 [US1] Emit `run.created`, `message.received`, `plan.created`, state change, and stage change events for create-run-and-plan flow; Workstream=Backend; Depends=T014,T021; Files=`modules/orchestration/run/engine.py`; Validation=event test sees strictly increasing sequence and expected event types; Parallelizable=No
- [x] T023 [US1] Add `POST /api/runs` route using shared request/response models and no frontend dependency; Workstream=Backend; Depends=T018,T019,T020,T021,T022; Files=`modules/orchestration/api/api.py`, `modules/orchestration/api/models.py`; Validation=`.venv/bin/pytest tests/service/test_run_plan_api.py -q`; Parallelizable=No
- [x] T024 [P] [US1] Add service test for CLI/API-compatible create path without running chat agent or frontend; Workstream=Testing; Depends=T019,T020,T021,T022; Files=`tests/service/test_run_plan_service.py`; Validation=`.venv/bin/pytest tests/service/test_run_plan_service.py -q`; Parallelizable=Yes
- [x] T025 [US1] Add integration assertion that existing `/api/chat` or session-originated path can attach a run reference without breaking current chat tests; Workstream=Testing; Depends=T023; Files=`tests/service/test_chat_service.py`, `modules/orchestration/api/chat_service.py`; Validation=`.venv/bin/pytest tests/service/test_chat_service.py -q`; Parallelizable=No

**Checkpoint**: US1 MVP complete. A backend task submission creates a run, returns a plan, records initial events, and can be verified without frontend.

## Phase 4: User Story 2 - Control Plan Decision (Priority: P1)

**Goal**: A user/developer can approve, reject, or replan a generated plan, with run state, plan status, and events updated consistently.

**Independent Test**: Apply each supported action to a run-plan pair and verify plan status, run state/stage, stale-version rejection, and emitted events.

### Tests for User Story 2

- [x] T026 [P] [US2] Add plan action contract tests for approve, reject, replan, stale version, mismatched ids, duplicate action, and deferred edit; Workstream=Testing; Depends=T023; Files=`tests/service/test_run_plan_actions.py`; Validation=`.venv/bin/pytest tests/service/test_run_plan_actions.py -q`; Parallelizable=Yes

### Implementation for User Story 2

- [x] T027 [US2] Implement plan action validation for `run_id`, `plan_id`, version, supported action, current status, and duplicate action behavior; Workstream=Backend; Depends=T010,T013,T026; Files=`modules/orchestration/run/engine.py`; Validation=plan action tests fail before implementation and pass after; Parallelizable=No
- [x] T028 [US2] Implement approve behavior that marks plan approved, advances run to explicit approved handoff state, and emits action/state/stage events; Workstream=Backend; Depends=T014,T027; Files=`modules/orchestration/run/engine.py`, `modules/audit_trace/store/run_store.py`; Validation=approve test asserts status and `plan.approved` event; Parallelizable=No
- [x] T029 [US2] Implement reject behavior that marks plan rejected, records safe reason summary/reference, advances run to controlled stopped state, and emits events; Workstream=Backend; Depends=T014,T027; Files=`modules/orchestration/run/engine.py`, `modules/audit_trace/store/run_store.py`; Validation=reject test asserts no raw unsafe payload and `plan.rejected` event; Parallelizable=No
- [x] T030 [US2] Implement replan behavior that supersedes previous plan, creates new version, preserves traceability, returns awaiting-confirmation plan, and emits events; Workstream=Backend; Depends=T020,T027; Files=`modules/orchestration/run/engine.py`, `modules/audit_trace/store/run_store.py`; Validation=replan test asserts previous/new plan linkage and `plan.replanned` event; Parallelizable=No
- [x] T031 [US2] Implement explicit unsupported/deferred `edit` response without mutating run or plan state; Workstream=Backend; Depends=T027; Files=`modules/orchestration/run/engine.py`; Validation=edit test asserts deterministic error/unsupported result and unchanged plan; Parallelizable=No
- [x] T032 [US2] Add `POST /api/runs/{run_id}/plan/actions` route and response model for action result; Workstream=Backend; Depends=T028,T029,T030,T031; Files=`modules/orchestration/api/api.py`, `modules/orchestration/api/models.py`; Validation=`.venv/bin/pytest tests/service/test_run_plan_actions.py -q`; Parallelizable=No
- [x] T033 [US2] Ensure action route emits/returns the latest action event summary with `event_id`, `event_type`, `seq`, and `visibility`; Workstream=Backend; Depends=T032; Files=`modules/orchestration/api/api.py`, `modules/orchestration/run/engine.py`; Validation=API action tests assert returned event summary; Parallelizable=No
- [x] T034 [P] [US2] Add integration test covering approve path from create -> action -> status -> events; Workstream=Testing; Depends=T032,T033; Files=`tests/service/test_run_plan_api.py`; Validation=`.venv/bin/pytest tests/service/test_run_plan_api.py -q`; Parallelizable=Yes
- [x] T035 [P] [US2] Add integration test covering reject and replan controlled-change paths; Workstream=Testing; Depends=T032,T033; Files=`tests/service/test_run_plan_api.py`; Validation=`.venv/bin/pytest tests/service/test_run_plan_api.py -q`; Parallelizable=Yes

**Checkpoint**: US2 complete. Plan actions can be applied and verified through backend APIs without frontend.

## Phase 5: User Story 3 - Query Audit Timeline (Priority: P1)

**Goal**: A user/developer can query current run state, current plan, ordered events, and minimal artifact/relation/checkpoint references.

**Independent Test**: Query a run after plan actions and verify status, latest plan, event `seq` ordering, and explicit safe reference arrays.

### Tests for User Story 3

- [x] T036 [P] [US3] Add API contract tests for `GET /api/runs/{run_id}`, `/plan`, `/events`, and `/audit`; Workstream=Testing; Depends=T023,T032; Files=`tests/service/test_run_timeline_audit_api.py`; Validation=`.venv/bin/pytest tests/service/test_run_timeline_audit_api.py -q`; Parallelizable=Yes

### Implementation for User Story 3

- [x] T037 [US3] Implement run status query service returning contract-aligned run fields and safe reference arrays; Workstream=Backend; Depends=T012,T019; Files=`modules/orchestration/run/engine.py`; Validation=status API test asserts required fields; Parallelizable=No
- [x] T038 [US3] Implement latest plan query service preserving current version and supersession metadata; Workstream=Backend; Depends=T010,T030; Files=`modules/orchestration/run/engine.py`; Validation=plan query test asserts latest version after replan; Parallelizable=No
- [x] T039 [US3] Implement event timeline query service sorted by `seq` with bounded safe payloads; Workstream=Backend; Depends=T011,T014; Files=`modules/orchestration/run/engine.py`, `modules/audit_trace/store/run_store.py`; Validation=event API test asserts strict seq ordering; Parallelizable=No
- [x] T040 [US3] Implement audit summary query service returning `checkpoints`, `artifact_refs`, and `relation_refs` arrays even when empty/deferred; Workstream=Backend; Depends=T012,T021; Files=`modules/orchestration/run/engine.py`, `modules/audit_trace/store/run_store.py`; Validation=audit API test asserts explicit arrays and safe labels; Parallelizable=No
- [x] T041 [US3] Add `GET /api/runs/{run_id}`, `GET /api/runs/{run_id}/plan`, `GET /api/runs/{run_id}/events`, and `GET /api/runs/{run_id}/audit` routes; Workstream=Backend; Depends=T036,T037,T038,T039,T040; Files=`modules/orchestration/api/api.py`, `modules/orchestration/api/models.py`; Validation=`.venv/bin/pytest tests/service/test_run_timeline_audit_api.py -q`; Parallelizable=No
- [x] T042 [P] [US3] Add privacy regression tests ensuring event/audit payloads do not expose raw secrets, unrestricted local paths, full private transcripts, or unbounded content; Workstream=Testing; Depends=T039,T040; Files=`tests/service/test_run_plan_privacy.py`; Validation=`.venv/bin/pytest tests/service/test_run_plan_privacy.py -q`; Parallelizable=Yes
- [x] T043 [P] [US3] Add end-to-end API flow test for create -> approve -> status -> plan -> events -> audit; Workstream=Testing; Depends=T041; Files=`tests/service/test_run_plan_e2e_api.py`; Validation=`.venv/bin/pytest tests/service/test_run_plan_e2e_api.py -q`; Parallelizable=Yes

**Checkpoint**: US3 complete. Timeline/audit state is queryable and safe without frontend.

## Phase 6: CLI Validation and Frontend Compatibility

**Purpose**: Provide developer CLI proof and keep frontend compatibility minimal.

- [x] T044 Add `run-plan create/action/status/plan/events` CLI command dispatch using the same backend service layer; Workstream=Backend; Depends=T023,T032,T041; Files=`modules/orchestration/api/run_service.py`, `apps/workflow_cli/main.py`; Validation=manual command returns JSON for create/action/query; Parallelizable=No
- [x] T045 [P] Add CLI output models or formatting helper that emits deterministic JSON and non-zero exit codes for missing run, stale version, illegal action, and validation errors; Workstream=Backend; Depends=T044; Files=`modules/orchestration/api/run_service.py`; Validation=CLI tests assert JSON shape and exit codes; Parallelizable=Yes
- [x] T046 [P] Update quickstart command examples if actual route/CLI names differ while preserving equivalent behavior; Workstream=Testing; Depends=T041,T044; Files=`specs/001-run-plan-event-backend-loop/quickstart.md`; Validation=quickstart matches implemented commands; Parallelizable=Yes
- [x] T047 [P] Add CLI validation tests for create, approve, status, plan, events, and error exit cases; Workstream=Testing; Depends=T044,T045; Files=`tests/service/test_run_plan_cli.py`; Validation=`.venv/bin/pytest tests/service/test_run_plan_cli.py -q`; Parallelizable=Yes
- [x] T048 [P] Add frontend compatibility response-shape assertions for chat/run, plan action, timeline, and audit fields without UI implementation; Workstream=Frontend Compatibility; Depends=T041; Files=`tests/service/test_run_plan_frontend_compat.py`, `specs/001-run-plan-event-backend-loop/contracts/frontend-compatibility.md`; Validation=`.venv/bin/pytest tests/service/test_run_plan_frontend_compat.py -q`; Parallelizable=Yes

**Checkpoint**: Developer can prove the full loop through API or CLI; future frontend has stable backend fields.

## Phase 7: Polish and Completion Gate

**Purpose**: Final verification, cleanup, and explicit deferred-scope review.

- [x] T049 Run focused and full backend test suites and record commands/results in feature notes; Workstream=Testing; Depends=T043,T047,T048; Files=`specs/001-run-plan-event-backend-loop/quickstart.md`; Validation=`.venv/bin/pytest tests/service tests/audit_trace tests/business_logic -q` and `.venv/bin/pytest tests -q`; Parallelizable=No
- [x] T050 [P] Review code and contracts for deferred-scope leakage into market, scheduler, memory, feedback, recommendation, self-learning, full skill lifecycle, or full checkpoint restore; Workstream=Shared Contracts; Depends=T041,T048; Files=`shared/schemas/run.py`, `modules/orchestration/run/engine.py`, `modules/orchestration/api/api.py`, `specs/001-run-plan-event-backend-loop/contracts/api.md`; Validation=manual review plus tests show deferred fields are placeholders only; Parallelizable=Yes
- [x] T051 [P] Clean up compatibility comments and ensure existing `/workflow/submit`, `/api/chat`, and `/run/{run_id}/status` behavior remains backward compatible; Workstream=Backend; Depends=T041,T048; Files=`modules/orchestration/api/api.py`, `modules/orchestration/api/chat_service.py`, `modules/orchestration/run/engine.py`; Validation=existing service tests still pass; Parallelizable=Yes

## Dependencies and Execution Order

### Phase Dependencies

- **Phase 1 Setup and Contract Orientation**: starts immediately.
- **Phase 2 Foundational Backend Prerequisites**: depends on T003-T005 contract stabilization.
- **US1 Create Run and Plan**: depends on Phase 2 core foundation, especially T010-T014 and T017.
- **US2 Control Plan Decision**: depends on US1 API/service path because actions require an existing run and plan.
- **US3 Query Audit Timeline**: depends on US1 for run/plan data and US2 for full plan-action timeline coverage.
- **CLI / Frontend Compatibility**: depends on US1-US3 backend surfaces.
- **Polish / Completion Gate**: depends on API, CLI, tests, and compatibility assertions.

### User Story Dependencies

- **US1**: MVP. Complete after foundation to prove create-run-and-plan.
- **US2**: Depends on US1 because plan actions require a created plan.
- **US3**: Depends on US1 and benefits from US2 because timeline/audit queries must show action events.

### Suggested Execution Order

1. T001-T008: stabilize contract shape and deferred boundaries.
2. T009-T017: implement and test store/lifecycle/event foundations.
3. T018-T025: implement and verify create-run-and-plan MVP.
4. T026-T035: implement and verify approve/reject/replan.
5. T036-T043: implement and verify status/plan/events/audit queries.
6. T044-T048: add CLI proof and frontend compatibility assertions.
7. T049-T051: run completion gate and deferred-scope review.

## Parallel Execution Suggestions

### Setup / Contracts

```text
Parallel after T001:
- T003 enum definitions in shared/schemas/run.py
- T004 schema models in shared/schemas/run.py
- T008 frontend compatibility contract update in specs/001-run-plan-event-backend-loop/contracts/frontend-compatibility.md
```

### Foundation

```text
Parallel after T009:
- T012 minimal checkpoint/artifact/relation ref store methods
- T015 plan persistence tests
- T016 event sequencing tests
```

### US1

```text
Parallel after T018 and foundation:
- T020 plan generation in modules/business_logic/services/planner.py
- T024 service test for create path in tests/service/test_run_plan_service.py
```

### US2

```text
Parallel after T032:
- T034 approve integration test in tests/service/test_run_plan_api.py
- T035 reject/replan integration test in tests/service/test_run_plan_api.py
```

### US3

```text
Parallel after T041:
- T042 privacy regression tests
- T043 end-to-end API flow test
- T048 frontend compatibility response-shape assertions
```

### Final

```text
Parallel before final full suite:
- T050 deferred-scope leakage review
- T051 backward compatibility cleanup
```

## Minimal Completion Gate

The feature is complete when all of the following are true:

- Shared contract tests prove required `Run`, `Plan`, `RunEvent`, `Checkpoint`, `RunEnvironment`, `ArtifactRef`, and `AuditRelationRef` fields and enum boundaries.
- API can create a run and structured plan from a valid task without a frontend page.
- API can approve, reject, and replan with validation for stale/missing/mismatched ids.
- Every run creation, plan creation, state/stage change, and plan action emits ordered `RunEvent` entries with monotonic per-run `seq`.
- API can query run status, latest plan, event timeline, and minimal audit refs.
- CLI can create, act, and query the same loop with JSON output and deterministic error exit behavior.
- Focused tests pass: `.venv/bin/pytest tests/service tests/audit_trace tests/business_logic -q`.
- Full backend test suite passes or any unrelated pre-existing failure is documented: `.venv/bin/pytest tests -q`.
- No task introduces market, scheduler, memory, feedback, recommendation, self-learning, full skill lifecycle, full checkpoint restore, or frontend page implementation.

## Implementation Strategy

### MVP First

Complete Phases 1-3 through US1, then stop and verify:

- `POST /api/runs` returns a run and plan.
- Initial events are queryable in order.
- No frontend is required.

### Incremental Delivery

1. Deliver US1 as the backend MVP.
2. Add US2 plan actions and validation.
3. Add US3 timeline/audit queries.
4. Add CLI and frontend compatibility checks.
5. Run final completion gate.

### Deferred Explicitly

Do not add tasks for market, scheduler, memory, feedback, recommendation, self-learning, full skill reuse/creation, full checkpoint restore, timeline UI, plan editor UI, or artifact browser UI.
