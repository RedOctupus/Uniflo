# Research: Approved Plan Execution Bridge

## Decision 1: Put the execution bridge entry inside `modules/orchestration/run/`

**Decision**: Add the minimum bridge entry as a run-owned component under `modules/orchestration/run/`, with `RunEngine.apply_plan_action(... approve ...)` delegating into a dedicated execution bridge object instead of directly mutating the run to `running/subagent_execute`.

**Rationale**:

- Current code already makes `RunEngine` the owner of approve/reject/replan validation, state transitions, and event emission.
- The repository guidance and feature spec both require `Run` to remain the only formal execution mainline.
- API routes, CLI wrappers, and stores are already thin adapters and should stay that way.

**Alternatives considered**:

- Put bridge policy in API route handlers: rejected because route handlers must stay thin and cannot own orchestration.
- Put bridge policy in `RunStore`: rejected because persistence must not absorb business logic.
- Reuse historical workflow routes as the public entry: rejected because it would reintroduce non-run-centric business semantics.

## Decision 2: Keep the supported execution range deliberately narrow

**Decision**: The P1 bridge covers only one approved plan for one current run and bridges it into one immediate one-shot execution attempt. It does not require full plan-step dependency scheduling, scheduler integration, checkpoint restore, human re-entry loops, or exact runtime fidelity for every plan step.

**Rationale**:

- The spec explicitly limits scope to the smallest approved-to-execution closed loop.
- The current repository already has a plan loop and existing execution capabilities, but not a stable plan-driven execution kernel.
- A narrow bridge can be validated through current API, CLI, event, and audit surfaces without opening broader product areas.

**Alternatives considered**:

- Execute every approved `PlanStep` as an explicit runtime step graph: rejected as too large for this slice.
- Introduce checkpoint/recovery semantics now: rejected because the feature explicitly defers full restore closure.
- Expand into recurring or scheduled runs: rejected because Scheduler remains P2.

## Decision 3: Reuse existing execution capability through an adapter, not a second orchestration path

**Decision**: Add one narrow adapter/translator layer that hides existing execution internals behind bridge-safe input/output. The bridge owns policy, state transitions, and event semantics; the adapter only invokes existing execution capability and translates results.

**Rationale**:

- Current reusable capability already exists in `modules/business_logic/services/executor.py`, `modules/orchestration/skill_runtime/tools.py`, and the workflow runner stack.
- Existing workflow-oriented execution logic can be reused as implementation detail, but the public contract must remain run-centric.
- A translator layer prevents workflow trace objects, raw tool/runtime payloads, and skill-runtime internals from leaking into `RunEvent` and audit surfaces.

**Alternatives considered**:

- Directly call workflow runner objects from API/CLI: rejected because it would leak historical workflow semantics across boundaries.
- Build a brand-new execution stack: rejected because the feature forbids a second mainline.
- Call the current executor primitives directly from `RunEngine` without translation: rejected because it would mix bridge policy with low-level runtime adaptation.

## Decision 4: Keep run lifecycle transitions additive and explicit

**Decision**: Use these internal transitions:

- `waiting_input/plan_build` -> `running/subagent_execute` when bridge start succeeds
- `running/subagent_execute` stays stable during bounded execution progress
- `running/subagent_execute` -> `completed/done` on success
- `waiting_input/plan_build` -> `failed/done` when bridge cannot start safely after approval
- `running/subagent_execute` -> `failed/done` on runtime execution failure

Contract-facing mappings remain the current P1 projection:

- `awaiting_confirmation/confirm` before approval
- `running/execute` after bridge start
- `completed/complete` on success
- `failed/complete` on failure

**Rationale**:

- These transitions align with the current enum mapping in `shared/schemas/run.py`.
- They require the fewest additive changes to `RunEngine._validate_transition(...)`.
- They preserve terminal clarity while keeping state/stage vocabulary unchanged for existing consumers.

**Alternatives considered**:

- Add new run states or stages for bridge-only semantics: rejected because the slice can fit within existing enums.
- Keep failed bridge attempts in `awaiting_confirmation`: rejected because the spec requires an explicit outcome after approval.

## Decision 5: Add only the minimum new event taxonomy

**Decision**: Extend `RunEventType` additively with execution-oriented events:

- `execution.started`
- `execution.step_started`
- `execution.step_completed`
- `execution.step_failed`

Continue using existing:

- `plan.approved`
- `run.state_changed`
- `run.stage_changed`
- `run.completed`
- `run.failed`
- `artifact.created`
- `audit.relation_recorded`

**Rationale**:

- The contract already has room for ordered events and safe payloads.
- New event names give stable observability without needing new response envelopes.
- Reusing `run.completed` and `run.failed` keeps terminal semantics aligned with existing query surfaces.

**Alternatives considered**:

- Use only `run.state_changed` and `run.stage_changed`: rejected because it hides execution progress.
- Emit raw tool or provider events: rejected on privacy and scope grounds.
- Add a broad family of execution micro-events: rejected because the slice only needs bounded progress visibility.

## Decision 6: Keep shared schema changes additive and small

**Decision**: Limit shared schema changes to:

- additive `RunEventType` enum values for execution events
- an additive bounded failure-category enum for bridge-safe failure classification if the implementation needs a shared constant set
- no breaking changes to `Run`, `Plan`, `ContractRun`, `ArtifactRef`, or `AuditRelationRef`

Reuse existing enums/fields where possible:

- existing `PlanStepStatus` values for internal step projection
- existing `ArtifactType.result` and `ArtifactType.log`
- existing `AuditRelationType.uses_skill`, `AuditRelationType.produced_artifact`, and `AuditRelationType.uses_tool` only when safely available

**Rationale**:

- Current API and CLI routes already serialize plans, runs, events, and audit summaries successfully.
- The feature requires compatibility, not a contract rewrite.

**Alternatives considered**:

- Add a new top-level execution object to API responses: rejected because it would break the stable surface.
- Add new run states/stages just for bridge semantics: rejected as unnecessary churn.

## Decision 7: Bridge failures need bounded categories and safe terminal handling

**Decision**: Use three primary safe failure/degradation classes:

- `bridge_unavailable`: required bridge dependency is missing or disabled
- `unsupported_plan`: approved plan cannot be mapped into the minimum supported execution range
- `runtime_failure`: bridge started but execution failed before successful completion

Optional subcategories may be preserved internally, but user-facing event and audit payloads stay bounded and redactable.

**Rationale**:

- These classes match the feature spec and cover the real P1 decision points.
- They are simple enough for API, CLI, tests, and audit reasoning.

**Alternatives considered**:

- Surface raw exception classes or tool/provider errors: rejected on privacy and compatibility grounds.
- Collapse everything into one generic failure: rejected because it weakens auditability.

## Decision 8: Result references should use existing artifact and relation contracts

**Decision**: On successful bridge completion, persist only minimum safe references:

- `ArtifactRef` for result and optional execution-log summary artifact
- `AuditRelationRef` from run to produced artifact
- `AuditRelationRef` for directly used skill identifiers only when the adapter has a stable safe id

No raw execution transcript, prompt, provider payload, or unrestricted local path is stored in event payloads.

**Rationale**:

- Existing audit summary already returns `artifact_refs` and `relation_refs`.
- Existing shared contracts already define `produced_artifact` and `uses_skill`.

**Alternatives considered**:

- Put result bodies directly into `RunEvent.payload`: rejected due privacy and payload size concerns.
- Add a new audit response shape: rejected due compatibility requirements.

## Decision 9: Validation should be regression-first

**Decision**: Keep the validation strategy centered on the existing test surface and extend it with:

- run-engine unit/service tests for approve-to-bridge transitions
- API tests for approve/status/events/audit after execution success and failure
- CLI tests for approve/status/events after execution success and failure
- privacy tests for redaction and non-disclosure in events and audit summary
- store tests for new event ordering and additive event persistence

**Rationale**:

- `001` and `002` already created a stable regression surface around create/status/plan/events/audit and planner privacy.
- This slice should prove new behavior without changing acceptance surfaces.

**Alternatives considered**:

- Depend on frontend validation: rejected because frontend is explicitly out of scope.
- Depend only on unit tests: rejected because route/CLI compatibility is a hard requirement.
