# Feature Specification: Approved Plan Execution Bridge

**Feature Branch**: `003-approved-plan-execution-bridge`  
**Created**: 2026-04-22  
**Status**: Draft  
**Input**: User description: "把用户 approve 计划之后的状态，从当前最小 handoff，推进到一个最小可验证的执行桥接；让 approved plan 能进入统一执行入口，而不是只停留在确认完成后的挂起状态；优先复用现有 skill / tool / execution 能力，不新增第二套执行主线；为执行开始、步骤推进、执行完成、执行失败补齐最小必要的 RunEvent / Audit 可观测性；保持现有 create / status / plan / events / audit / CLI / API 兼容性；保持安全边界，不暴露 prompt、密钥、原始 provider 响应、链路内部私有上下文；保留明确 fallback / 降级路径，使执行桥接不可用时系统仍处于可解释、可审计状态。"

## Product Fit & Scope *(mandatory)*

**Uniflo Goal Alignment**: This slice advances Uniflo's P1 run-centric foundation from "plan-first with manual approval" to "approved plan enters one unified execution start path." It strengthens the core promise that user intent becomes a controllable `Run`, then a structured `Plan`, then a traceable execution attempt, without introducing a second runtime track or reopening deferred platform areas.

**Problem / Context**: `001-run-plan-event-backend-loop` established the backend-first run-plan-event control loop and intentionally allowed approval to stop at a minimal handoff boundary. `002-real-model-backed-planner` then improved plan quality while preserving that same boundary and compatibility surface. The repository now has a clearer plan object and approve/reject/replan controls, but approval still mostly means a state advance into `running/execute` rather than a verifiable execution start through one owned run-centric bridge.

**Why This Slice Now**: This is the most reasonable next P1 step because the system already has:

- a stable run creation and plan control surface from `001`
- more credible approved plans from `002`
- existing skill / tool / execution capabilities elsewhere in the repository
- audit and event queries that can now be extended to cover execution start and outcome

Adding a minimal execution bridge closes the biggest current product gap without requiring Market, Scheduler, Memory, Recommendation, self-learning, a new frontend page, or a multi-agent redesign.

**Relationship to `001-run-plan-event-backend-loop`**:

- `003` depends on `001`'s `Run`, `Plan`, `RunEvent`, audit query, API, and CLI compatibility surface.
- `003` does not replace `001`'s run-centric lifecycle; it fills in the next step after `plan.approved`.
- `003` keeps reject and replan behavior from `001` intact unless execution start observability requires additive event coverage.

**Relationship to `002-real-model-backed-planner`**:

- `003` depends on `002` only as the current planning quality baseline and planner fallback boundary.
- `003` must accept approved plans regardless of whether they came from `planner_mode=llm` or `planner_mode=rule_fallback`.
- `003` must not move planner prompt/provider semantics into execution payloads, events, or audit surfaces.

**Naming Note**: The slice keeps the requested name `approved-plan-execution-bridge` because the gap is specifically the bridge between confirmed plan state and unified execution start. A broader "execution kernel" or "run execution" name would imply scope beyond this P1 slice.

**In Scope**:

- Turn `approve` on an awaiting-confirmation plan into a real attempt to enter the existing unified execution path.
- Define the minimum run-state and run-stage behavior after approval for success-to-start, in-progress execution, execution completion, and execution failure.
- Reuse existing skill / tool / execution capabilities through one run-owned bridge rather than creating a parallel runtime entry.
- Add the minimum required run-centric execution observability: execution start, step progress, execution completion, execution failure, and safe fallback markers.
- Keep `POST /api/runs`, run status, current plan, events, audit summary, and CLI contract shapes compatible.
- Keep shared contract changes additive and run-centric.
- Preserve safe degradation when execution bridging is unavailable, unsupported, or fails before completion.

**Out of Scope**:

- New Market, Scheduler, Memory, Recommendation, feedback, self-learning, or long-term learning semantics.
- A second execution orchestrator, new formal workflow business object, or rewriting approved-run behavior back into historical `workflow` semantics.
- Full checkpoint / restore / resume / replay closure.
- Rich runtime plan editing, dynamic replanning during execution, or complete plan-step dependency scheduling.
- A new dedicated frontend page or full timeline UI redesign.
- Multi-agent protocol expansion, coordinator/subagent refactor, or a full role-system rewrite.
- Full skill lifecycle work beyond reuse of already available execution capabilities.

**External References** *(required if inspired by another project)*:

- `001-run-plan-event-backend-loop` -> Extend -> Preserve the run-plan-event contract and add the missing approved-to-execute bridge.
- `002-real-model-backed-planner` -> Extend -> Treat all approved plans uniformly regardless of planner source and keep planner privacy boundaries.
- Roadmap and capability matrices -> Adapt -> Keep this slice inside `P1-Core Platform` and explicitly defer Market, Scheduler, Memory, Recommendation, self-learning, and full frontend work.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Approve and Start Execution (Priority: P1)

As a user or developer who approves a plan, I need the approved plan to enter a real run-owned execution start path, so approval means more than a nominal state flip.

**Why this priority**: This is the missing bridge between the completed plan-control loop and an actually usable run mainline.

**Independent Test**: Create a run, approve its current plan, and verify that the run no longer stops at confirmation only; instead it either starts execution through the unified bridge or fails with explicit safe auditability.

**Acceptance Scenarios**:

1. **Given** a run in `awaiting_confirmation/confirm` with a current plan in `awaiting_confirmation`, **When** the user approves that plan, **Then** the plan becomes `approved` and the system immediately attempts the execution bridge through the run mainline.
2. **Given** the execution bridge accepts the approved plan, **When** execution starts, **Then** the run leaves confirmation and enters `running/execute` with ordered execution-start observability.
3. **Given** the execution bridge cannot start safely, **When** approval is processed, **Then** the plan remains traceably approved, the run reaches a clear failed outcome, and the event/audit trail explains the safe fallback category.

---

### User Story 2 - Observe Minimal Execution Progress (Priority: P1)

As a user or developer inspecting a run after approval, I need to see execution start, bounded step progress, and terminal outcome through the existing events and audit surfaces, so I can understand what happened without hidden runtime details.

**Why this priority**: A bridge without observability would recreate the same ambiguity that `001` removed for planning.

**Independent Test**: Approve a plan that triggers the bridge, then query run status, events, and audit summary to verify ordered progress and a safe terminal result.

**Acceptance Scenarios**:

1. **Given** execution starts successfully, **When** the events timeline is queried, **Then** it includes approval, run state/stage transition, execution start, and bounded step progress events in deterministic order.
2. **Given** execution completes through the bridge, **When** run status and audit are queried, **Then** the run is terminally completed, the terminal event is present, and related artifact or relation references are returned through existing fields.
3. **Given** execution fails during bridge-owned work, **When** run status and events are queried, **Then** the run is terminally failed, the failure is recorded with a safe summary/category, and no private runtime context is exposed.

---

### User Story 3 - Preserve Existing Control Surfaces (Priority: P2)

As a CLI/API consumer already using the `001` and `002` contract surface, I need execution bridging to stay additive, so create/status/plan/events/audit flows continue to work without breaking payload shape expectations.

**Why this priority**: Compatibility is a hard requirement, but it depends on the execution bridge semantics being stable first.

**Independent Test**: Re-run existing create/approve/status/plan/events/audit API and CLI checks and verify response shapes remain compatible while showing the new execution outcome semantics.

**Acceptance Scenarios**:

1. **Given** an existing `POST /api/runs` consumer, **When** a new run is created, **Then** the top-level response shape remains unchanged.
2. **Given** an existing approve action consumer, **When** plan approval triggers execution bridging, **Then** the approve response remains shape-compatible and subsequent status/event queries reveal the new execution outcome.
3. **Given** a current plan created by `planner_mode=llm` or `planner_mode=rule_fallback`, **When** it is approved, **Then** the same execution bridge contract applies without exposing planner internals.

### Edge Cases

- Approval is retried after the plan is already approved, rejected, replanning, or superseded.
- The approved plan cannot be mapped onto the minimal supported execution bridge range.
- Execution capability is temporarily unavailable, misconfigured, or blocked by a safe precondition.
- The bridge starts but one execution step fails before any final result is produced.
- The bridge produces a degraded or partial result that is explainable but not a full success.
- Execution emits internal provider/tool errors containing secrets, local paths, prompt fragments, or raw private context.
- Existing event consumers encounter new execution-related event types and must still process the ordered timeline safely.

## Core Workflow *(mandatory)*

- **Trigger**: A user or developer applies `approve` to the current plan of a run that is awaiting confirmation.
- **Main path**:
  1. Validate `run_id`, `plan_id`, `version`, plan status, and run confirmation state exactly as in the current control loop.
  2. Mark the plan approved and append the existing plan approval event.
  3. Pass the approved plan into one run-owned execution bridge that decides whether the current approved plan fits the minimum supported execution range.
  4. If the bridge accepts the plan, transition the run from confirmation to `running/execute`, bind any minimum safe execution context already required by existing capabilities, and append execution-start observability.
  5. Reuse existing skill / tool / execution capability through the bridge to process the minimum supported execution work.
  6. Emit bounded progress events at step granularity that reflect plan-step or bridge-step advancement, not raw tool chatter.
  7. On success, persist safe result references, emit terminal completion observability, and return a terminally completed run through existing status/audit surfaces.
  8. On failure or unsupported bridge conditions, emit safe failure observability, move the run to a clear failed terminal state, and keep the full run/plan/event/audit trail queryable.
- **Affected modules**:
  - `modules/orchestration/run/` owns run lifecycle, approval-to-execution bridge decisions, and state/stage changes.
  - `modules/business_logic/services/` may be reused for execution-capability adapters or bounded translation into existing executor interfaces.
  - `modules/audit_trace/store/` persists additive event/audit/reference data but does not own execution business decisions.
  - `shared/schemas/` may receive additive contract fields or event enums only where required for compatibility-safe observability.
  - `apps/` API and CLI entrypoints stay thin and remain contract consumers, not execution-policy owners.
  - Existing legacy or workflow-oriented executors may be reused behind the bridge as implementation detail only; they must not become the new public business semantic owner.
- **Failure and partial-result behavior**:
  - Approval validation failures still behave as in `001`.
  - Bridge-unavailable, unsupported-plan, safe-precondition, or runtime execution failures must leave the system in an explicit queryable state, not a silent handoff or hidden hang.
  - Events and audit records must use bounded summaries, safe categories, and reference objects rather than raw prompt, provider response, credential, stack trace, or unrestricted local path content.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST treat `approve` as the start of an execution bridge attempt, not only as a nominal transition away from confirmation.
- **FR-002**: System MUST keep current approve validation rules for `run_id`, `plan_id`, `version`, plan status, and run confirmation state.
- **FR-003**: System MUST preserve `Plan.status=approved` as the authoritative result of user approval even if execution start later fails.
- **FR-004**: System MUST transition a successfully bridged run out of `awaiting_confirmation/confirm` and into `running/execute`.
- **FR-005**: System MUST transition a run to a clear terminal failure outcome when execution bridging cannot start or cannot complete safely.
- **FR-006**: System MUST define the minimum supported execution range as a single approved-plan bridge into the existing one-shot execution path for the current run, without introducing recurring scheduling, resume loops, checkpoints-as-control-flow, or multi-agent orchestration requirements.
- **FR-007**: System MUST reuse existing skill / tool / execution capabilities through one run-owned bridge and MUST NOT introduce a second execution mainline.
- **FR-008**: System MUST keep execution-bridge business logic inside the run kernel and planning/execution coordination boundary; API routes, CLI wrappers, stores, and persistence adapters MUST NOT own bridge policy or workflow business decisions.
- **FR-009**: System MUST allow reuse of existing workflow-oriented executors only behind an adapter that preserves run-centric public semantics.
- **FR-010**: System MUST emit the existing plan approval and run state/stage change events for successful bridge start.
- **FR-011**: System MUST add minimum execution observability for execution start, bounded step progress, and execution failure at run-event level.
- **FR-012**: System MUST continue to use existing terminal run observability for completion and failure, with additive execution metadata only when safe and necessary.
- **FR-013**: System MUST keep execution progress observability bounded to plan-step or bridge-step level and MUST NOT expose raw provider deltas, prompt text, full tool stdout/stderr, raw sandbox transcripts, or private chain context in event payloads.
- **FR-014**: System MUST record enough audit relation or artifact reference data to explain execution outputs when produced, while keeping the existing audit response shape compatible.
- **FR-015**: System MUST preserve compatibility for `create`, `status`, `plan`, `events`, `audit`, CLI, and API surfaces; any shared contract additions MUST be additive and optional for existing consumers.
- **FR-016**: System MUST apply the same bridge semantics regardless of whether the approved plan came from `planner_mode=llm` or `planner_mode=rule_fallback`.
- **FR-017**: System MUST support a clear degradation path when the execution bridge is unavailable, unsupported for the approved plan, or blocked by safe prerequisites.
- **FR-018**: System MUST classify bridge degradation and failure with safe bounded categories or summaries that are suitable for audit and user-facing debugging.
- **FR-019**: System MUST keep prompt text, API keys, provider responses, unrestricted local paths, private runtime snapshots, and internal-only execution context out of run, event, plan, and audit payloads.
- **FR-020**: System MUST NOT reintroduce new public business semantics under historical `workflow` terminology; public contracts remain `Run`, `Plan`, `RunEvent`, `ArtifactRef`, and `AuditRelationRef`.
- **FR-021**: System MUST leave reject and replan flows compatible with `001` and `002`, except for additive compatibility needed to coexist with the new approve-to-execute bridge.
- **FR-022**: System MUST provide deterministic tests for bridge start success, bridge-unavailable fallback, runtime execution failure, terminal completion, and payload privacy boundaries.

### Key Entities *(include if feature involves data)*

- **Execution Bridge Attempt**: The bounded approval-to-execution handoff owned by the run lifecycle. It decides whether and how an approved plan can enter the minimum supported execution path.
- **Execution Step Progress**: The minimal user-visible progress unit for this slice. It maps to approved-plan or bridge-owned steps and is intentionally coarser than raw tool or provider activity.
- **Execution Outcome**: The run-visible terminal outcome of a bridged approval attempt: completed, failed, or degraded-but-explainable within the current run.
- **Bridge Fallback Category**: A safe, bounded reason that explains why execution bridging could not start or continue, without leaking internal runtime details.
- **Execution Artifact Reference**: A safe reference to a produced result, log summary, or bounded output object already supported by the run-centric audit model.

### Governance Requirements *(include if applicable)*

- **GR-001**: This feature MUST remain inside `P1-Core Platform` and MUST NOT expand into Market, Scheduler, Memory, Recommendation, feedback, self-learning, or full frontend page scope.
- **GR-002**: `Run` remains the only formal execution mainline. No new second public execution object or formal workflow semantic may bypass it.
- **GR-003**: Shared contracts remain the cross-boundary authority; any new execution observability must fit the existing run-centric contract model additively.
- **GR-004**: Planner privacy boundaries from `002` remain intact throughout approval and execution; planner internals are not execution payloads.
- **GR-005**: Auditability must improve, not regress: bridge success, bridge refusal, runtime failure, and terminal outcome must all be queryable through existing run-centric surfaces.
- **GR-006**: Existing persistence and route modules may store and expose data, but they must not absorb new business orchestration logic that belongs in the run kernel / planning boundary.

### Explicit Event Scope

- **Required now**:
  - existing `plan.approved`
  - existing `run.state_changed`
  - existing `run.stage_changed`
  - additive execution-start event
  - additive bounded step-progress events for started/completed/failed progress
  - existing `run.completed`
  - existing `run.failed`
- **Explicitly not required now**:
  - token or message deltas for execution internals
  - raw tool invocation transcripts
  - scheduler trigger/retry/recovery events
  - checkpoint resume lifecycle events
  - detailed multi-agent assignment events beyond already existing optional references
  - prompt/provider debug events

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An approved plan no longer stops at an ambiguous handoff; 100% of covered approve-path tests either start the unified execution bridge or end in an explicit failed outcome with safe auditability.
- **SC-002**: Existing create/status/plan/events/audit API and CLI compatibility tests from `001` and planner compatibility tests from `002` continue to pass with additive execution observability enabled.
- **SC-003**: Covered approve-path executions produce an ordered timeline containing approval, execution start, and terminal completion or failure for every tested run.
- **SC-004**: At least one success path and one bridge-unavailable or runtime-failure path are independently verifiable through run status, current plan, events, and audit queries without a frontend page.
- **SC-005**: Validation tests show that no execution event or audit payload exposes prompt text, secrets, raw provider responses, unrestricted local file paths, or internal-only runtime context.
- **SC-006**: The minimum bridge scope remains bounded: no acceptance test for this slice requires scheduler orchestration, checkpoint restore, memory injection, recommendation, or multi-agent protocol expansion.

### Independent Acceptance Signals

- **AC-001**: Given a run awaiting confirmation, approving its current plan causes an immediate execution bridge attempt through the run mainline.
- **AC-002**: Given bridge acceptance, the run moves to `running/execute` and emits ordered execution-start observability.
- **AC-003**: Given execution success, the run reaches a completed terminal state and exposes safe result references through existing run/audit surfaces.
- **AC-004**: Given bridge refusal or runtime execution failure, the run reaches a failed terminal state with safe bounded diagnostic visibility.
- **AC-005**: Given existing API and CLI consumers, the response shapes remain compatible while subsequent queries reveal the new execution semantics.
- **AC-006**: Given plans from either planner source mode, the same execution bridge semantics and privacy guarantees apply.

## Assumptions

- `001-run-plan-event-backend-loop` and `002-real-model-backed-planner` are the current stable baseline and remain the compatibility target for this slice.
- The first acceptable bridge is intentionally narrow: one current run, one current approved plan, one immediate execution attempt, and no requirement for full recovery orchestration.
- Existing repository execution capabilities are reusable enough to support a minimal bridge, even if some paths must degrade safely when not applicable.
- Step-level execution observability in this slice may map to bridge-owned execution units instead of every low-level tool or skill substep.
- Existing frontend work is not required for acceptance as long as current shared contract consumers can read the additive state and event data later.
- Additive shared contract updates are allowed when necessary, but removal or semantic redefinition of current run-centric fields is out of scope.
