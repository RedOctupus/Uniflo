# Tasks: 003 Approved Plan Execution Bridge

**Input**: Design documents from `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/specs/003-approved-plan-execution-bridge/`
**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/api.md`, `contracts/cli.md`, `quickstart.md`

**Tests**: Tests are required for each user story because this slice is defined around compatibility, observable execution state transitions, and privacy-safe failure handling.

**Organization**: Tasks are grouped by user story so each story can be implemented and verified independently while preserving the required dependency order for the minimal P1 bridge.

## Format: `[ID] [P?] [Story] Description`
- `[P]`: Can run in parallel with other tasks in the same phase after dependencies are satisfied
- `[Story]`: Maps to the user story in `spec.md` (`US1`, `US2`, `US3`)
- Include concrete file targets in each task so work can move directly into implementation

## Phase 1: Setup And Scope Lock

**Purpose**: Confirm the implementation starts from the approved `003` design boundary and keeps the slice constrained to the P1 approved-to-execution bridge.

- [X] T001 Review `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/specs/003-approved-plan-execution-bridge/spec.md`, `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/specs/003-approved-plan-execution-bridge/plan.md`, `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/specs/003-approved-plan-execution-bridge/data-model.md`, and `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/specs/003-approved-plan-execution-bridge/contracts/` to confirm the implementation excludes Market, Scheduler, full checkpoint/restore, Memory, Recommendation, self-learning, full frontend pages, and multi-agent refactors.

## Phase 2: Foundational Additive Contracts And Persistence

**Purpose**: Establish the additive shared schema and persistence support needed before bridge orchestration code is added.

- [X] T002 Update `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/shared/schemas/run.py` with additive `RunEventType`, execution failure classification, and minimal execution payload fields for `execution.started`, `execution.step.started`, `execution.step.completed`, `execution.completed`, and `execution.failed` without changing existing `workflow` semantics.
- [X] T003 [P] Extend `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/tests/audit_trace/test_run_plan_event_store.py` to lock additive schema compatibility for new execution event payloads, artifact refs, relation refs, and legacy event decoding.
- [X] T004 Update `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/audit_trace/store/run_store.py` so run event, audit relation, and artifact persistence accepts the new additive execution event shapes while preserving create, status, plan, events, and audit compatibility for existing runs.

**Checkpoint**: Shared contracts and persistence can represent execution bridge outcomes without yet changing approve behavior.

## Phase 3: User Story 1 - Approve And Enter The Unified Execution Entry

**Goal**: An approved plan moves beyond a minimal handoff and enters the existing run-owned execution path through a single bridge entry.

**Independent Test**: Approving a supported plan moves the run from approval into execution through `modules/orchestration/run/engine.py`, reuses the bridge entry in `modules/orchestration/run/execution_bridge.py`, and preserves reject/replan behavior when approval is not the chosen action.

### Tests for User Story 1

- [X] T005 [P] [US1] Expand `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/tests/service/test_run_plan_actions.py` with approval-path cases for supported execution start, `bridge_unavailable`, `unsupported_plan`, `runtime_failure`, and explicit reject/replan non-regression.
- [X] T006 [P] [US1] Add or extend `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/tests/business_logic/test_approved_plan_executor.py` to pin the translator boundary that maps approved plan steps onto existing skill/tool execution inputs without exposing internal execution semantics.

### Implementation for User Story 1

- [X] T007 [US1] Create `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/orchestration/run/execution_bridge.py` as the run-owned minimal execution entry that accepts an approved run context, classifies bridge outcomes, and delegates to the existing execution path instead of introducing a second execution mainline.
- [X] T008 [US1] Create `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/business_logic/services/approved_plan_executor.py` to translate approved plan data into the existing skill/tool execution request shape, reuse available execution capabilities, and return privacy-safe bridge results to orchestration.
- [X] T009 [US1] Update `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/orchestration/run/engine.py` so the approve action routes through the run-owned execution bridge, performs the minimum `run_state` and `run_stage` transitions defined in `plan.md`, and avoids embedding bridge policy inside API, CLI, store, or persistence layers.

**Checkpoint**: The minimal success path and the three required failure classes are implemented behind the approve action without broadening system scope.

## Phase 4: User Story 2 - Minimal Execution Timeline, Audit, And Privacy-Safe Observability

**Goal**: Execution start, step progress, completion, and failure become observable through the existing run timeline and audit surfaces with bounded, privacy-safe detail.

**Independent Test**: After approval, the run timeline and audit endpoints expose additive execution events and references for success and failure paths without leaking prompts, secrets, provider raw responses, or private internal execution context.

### Tests for User Story 2

- [X] T010 [P] [US2] Extend `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/tests/service/test_run_timeline_audit_api.py` to verify timeline and audit responses include the new execution events, artifact refs, relation refs, and failure classifications for success and failure cases.
- [X] T011 [P] [US2] Extend `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/tests/service/test_run_plan_privacy.py` to verify approve-to-execution bridge responses, timeline payloads, and audit payloads do not expose prompts, keys, raw provider responses, or internal private context for `bridge_unavailable`, `unsupported_plan`, and `runtime_failure`.

### Implementation for User Story 2

- [X] T012 [US2] Update `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/orchestration/run/execution_bridge.py` and `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/business_logic/services/approved_plan_executor.py` to emit the minimum execution lifecycle events, attach sanitized artifact references when applicable, and classify failures according to the approved `003` data model.
- [X] T013 [US2] Update `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/orchestration/run/engine.py` and `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/audit_trace/store/run_store.py` so execution lifecycle events persist in order, record the required audit relation links, and preserve fallback states when the bridge cannot execute.

**Checkpoint**: Execution bridge observability is visible and auditable through existing surfaces with privacy-safe payloads.

## Phase 5: User Story 3 - API, CLI, Store, And Timeline Compatibility

**Goal**: Existing create/status/plan/events/audit/API/CLI surfaces remain compatible while reflecting the new additive execution bridge behavior.

**Independent Test**: Existing API and CLI flows still work after the approve action is bridged into execution, and timeline or audit clients can read both legacy plan-only and new bridge-backed runs.

### Tests for User Story 3

- [X] T014 [P] [US3] Extend `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/tests/service/test_run_plan_api.py` to cover additive API compatibility for approve success, `bridge_unavailable`, `unsupported_plan`, `runtime_failure`, and unchanged reject/replan responses.
- [X] T015 [P] [US3] Extend `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/tests/service/test_run_plan_cli.py` to verify CLI approve/status/events output remains compatible while surfacing the new execution bridge states and failure categories in a minimal additive form.

### Implementation for User Story 3

- [X] T016 [US3] Update the run-facing API and CLI adapters in `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/orchestration/api/`, `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/apps/workflow_cli/main.py`, and any directly used serialization helpers only as needed for additive compatibility, ensuring bridge policy remains owned by the run orchestration modules.

**Checkpoint**: Control-surface compatibility is preserved and the new bridge remains an internal orchestration concern.

## Phase 6: Finalize Quickstart, Completion Gate, And Cleanup

**Purpose**: Lock the feature with an explicit verification recipe and ensure the implementation can be validated as a minimal independent slice.

- [X] T017 [P] Update `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/specs/003-approved-plan-execution-bridge/quickstart.md` with the final focused validation flow for approve success, `bridge_unavailable`, `unsupported_plan`, `runtime_failure`, privacy checks, and reject/replan non-regression.
- [X] T018 Run the minimum completion gate command `.venv/bin/pytest tests/service/test_run_plan_actions.py tests/service/test_run_plan_api.py tests/service/test_run_timeline_audit_api.py tests/service/test_run_plan_cli.py tests/service/test_run_plan_privacy.py tests/audit_trace/test_run_plan_event_store.py -q` and fix any regressions needed to satisfy the `003` acceptance criteria.
- [X] T019 [P] Run an additional targeted compatibility pass on any new or updated unit/service tests for `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/business_logic/services/approved_plan_executor.py` and remove dead scaffolding or redundant bridge-only helpers that are not required by the final P1 slice.

---

## Dependency Order

- T001 must complete before implementation starts.
- T002 blocks all implementation tasks because the bridge depends on additive shared contracts.
- T003 and T004 depend on T002.
- T005 and T006 depend on T002 and can run in parallel.
- T007 depends on T002 and should land before T009.
- T008 depends on T002 and can proceed in parallel with T007.
- T009 depends on T005, T006, T007, and T008.
- T010 and T011 depend on T004 and can run in parallel with each other after the bridge entry exists.
- T012 depends on T007 and T008.
- T013 depends on T004, T009, T010, T011, and T012.
- T014 and T015 depend on T009 and T013 and can run in parallel.
- T016 depends on T014 and T015.
- T017 depends on T016.
- T018 depends on T017 and all prior implementation tasks.
- T019 depends on T018.

## Parallel Work Examples

- After T002, T003, T005, and T006 can proceed in parallel.
- After T002, T007 and T008 can proceed in parallel because the bridge entry and translator layer have separate file ownership.
- After T009, T010 and T011 can proceed in parallel.
- After T013, T014 and T015 can proceed in parallel.
- T017 can proceed while final code cleanup is underway, but T018 remains the hard completion gate.

## Implementation Strategy

- Deliver the slice in the mandated order: additive schema first, then run-owned bridge entry, then execution adapter/translator, then approve-path integration, then execution observability persistence, then compatibility surfaces and regressions.
- Keep bridge policy inside `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/orchestration/run/` and translator logic inside `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/business_logic/services/`; API, CLI, store, and persistence layers only adapt or persist already-decided outcomes.
- Reuse the existing skill/tool execution path through the approved plan executor adapter and do not introduce a second execution loop, scheduler loop, or workflow-semantic rewrite.
- Use additive event and payload changes only; do not mutate or reinterpret legacy `workflow` semantics for historical runs.

## Minimum Completion Gate

- All tasks through T018 are complete.
- Approve success path reaches the unified execution entry and emits additive execution events.
- `bridge_unavailable`, `unsupported_plan`, and `runtime_failure` are classified, auditable, privacy-safe, and leave the run in an explainable state.
- Reject and replan flows show no behavioral regression.
- API, CLI, timeline, audit, and store compatibility tests pass without requiring consumers to migrate to a new execution surface.

## Minimum Validation Command

```bash
.venv/bin/pytest tests/service/test_run_plan_actions.py tests/service/test_run_plan_api.py tests/service/test_run_timeline_audit_api.py tests/service/test_run_plan_cli.py tests/service/test_run_plan_privacy.py tests/audit_trace/test_run_plan_event_store.py -q
```

## Deferred Items

- Market integration, scheduler-triggered execution, and background recurring execution.
- Full checkpoint/restore, resume orchestration, and durable recovery loops.
- Memory, recommendation, self-learning, and long-horizon optimization features.
- Full frontend page work beyond existing API and CLI compatibility coverage.
- Multi-agent execution redesign, broad workflow-semantic rewrites, or a second execution mainline.
