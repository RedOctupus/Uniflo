# Feature Specification: Checkpoint Minimum And Recovery Boundary

**Feature Branch**: `006-checkpoint-minimum-and-recovery-boundary`  
**Created**: 2026-04-23  
**Status**: Draft  
**Input**: User description: "Implement `006-checkpoint-minimum-and-recovery-boundary` as a strict extension of the existing `Run -> Plan -> auto bind -> approve -> execute` mainline from `003`-`005`, without adding a second orchestration path. Introduce a minimal run-owned checkpoint model for the real approve/execute path, make checkpoints queryable and auditable through the existing run status/events/audit surfaces, and add one controlled recovery action that restores a run only to an explicitly supported boundary."

## Product Fit & Scope *(mandatory)*

**Uniflo Goal Alignment**: This slice advances Uniflo's P1 run-centric backbone from a one-shot approve-to-execute path into a minimally recoverable execution mainline. It strengthens the platform promise that a `Run` remains queryable, explainable, and auditable even when execution fails, while keeping recovery inside one owned run lifecycle instead of pushing failure semantics into scheduler, workflow, or hidden runtime state.

**Relationship to `003-approved-plan-execution-bridge`**:

- `006` extends `003` by adding checkpoint and bounded recovery semantics to the same approve-to-execute bridge.
- `006` must not introduce a second execution path, alternate runtime owner, or new public business object.
- `006` must keep `003` execution events, audit refs, privacy boundaries, and failure categories compatible.

**Relationship to `004-skill-selection-and-run-binding`**:

- `006` must preserve `run.second_level_skill_id` as the bound single skill consumed by the execution bridge.
- `006` must allow recovery only when the currently approved plan and bound skill are still valid for the same run.
- `006` must not expand into multi-skill recovery or selection redesign.

**Relationship to `005-skill-capability-driven-routing`**:

- `006` depends on the `005` mainline where create-time auto-binding and approve-time execution already work through capability-driven routing.
- `006` must keep create -> auto bind -> approve -> execute behavior compatible for both normal and recovered executions.
- `006` must not pull checkpoint semantics into legacy manifest migration or router fairness work beyond additive audit context.

**In Scope**:

- Define a minimal, additive `RunCheckpoint` model for the real approve/execute path.
- Record checkpoints only at explicit run-owned boundaries on the current mainline.
- Expose checkpoint metadata through existing run audit and timeline surfaces in a safe, bounded way.
- Add one controlled run-owned recovery action that restores from an eligible checkpoint into the same execution bridge path.
- Invalidate or supersede outdated checkpoints when replan or later run state makes them unsafe.
- Keep API, CLI, audit, events, and privacy compatibility additive only.
- Keep legacy checkpoint helpers either aligned with or clearly secondary to the real mainline checkpoint model.

**Out of Scope**:

- Scheduler, background replay, retry orchestration, or job-run recovery systems.
- Full runtime snapshots, sandbox transcripts, provider payload storage, or environment dump persistence.
- Multi-agent recovery graphs, plan-step replay graphs, or multi-skill restore semantics.
- Memory, recommendation, self-learning, market, or frontend redesign work.
- Reintroducing new public business semantics under legacy `workflow` terminology.

**External References** *(required if inspired by another project)*:

- `003-approved-plan-execution-bridge` -> Extend -> Add checkpoint and bounded recovery semantics to the existing run-owned execute bridge.
- `004-skill-selection-and-run-binding` -> Preserve -> Keep single-skill binding as execution precondition for both normal and recovered runs.
- `005-skill-capability-driven-routing` -> Preserve -> Keep capability-driven run binding and execution compatibility while adding additive checkpoint observability.
- Roadmap `Checkpoint / Restore` capability -> Adapt -> Implement only the minimum P1 run-state, checkpoint, and restore boundary required for current mainline auditability.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Record Checkpoints On The Real Mainline (Priority: P1)

As a user or developer inspecting a run after approval, I need explicit checkpoints recorded on the real approve/execute path, so I can tell what boundary the run crossed and what recovery options are available without inferring hidden runtime state.

**Why this priority**: Without real-path checkpoints, `Run` remains linear and difficult to explain when execution fails, which leaves the current P1 mainline operationally incomplete.

**Independent Test**: Create a run, let it auto-bind a skill, approve the current plan, and verify that the run timeline and audit surfaces contain bounded checkpoint metadata for approval and execution outcomes.

**Acceptance Scenarios**:

1. **Given** a run awaiting confirmation with a current plan in `awaiting_confirmation`, **When** the user approves the plan, **Then** the system records an approval-boundary checkpoint before execution bridge processing continues.
2. **Given** execution starts successfully for an approved run, **When** run events and audit are queried, **Then** the system exposes an execution-boundary checkpoint with bounded metadata explaining the boundary and recovery eligibility.
3. **Given** execution completes or fails, **When** audit is queried, **Then** the system exposes terminal checkpoint metadata that remains compatible with existing artifact and relation references.

---

### User Story 2 - Recover From An Eligible Checkpoint Through The Same Mainline (Priority: P1)

As a developer handling a failed run, I need one controlled recovery action that restores the run from an eligible checkpoint into the same approve/execute bridge, so recovery is explicit, auditable, and does not create a second execution path.

**Why this priority**: The main value of this slice is not checkpoint storage alone, but a bounded recovery action that proves the checkpoint model is operationally meaningful.

**Independent Test**: Force a controlled bridge-unavailable or runtime-failure path, query the latest eligible checkpoint for the current approved plan version, invoke recovery, and verify the run re-enters the same execution bridge without changing the plan model or skill binding semantics.

**Acceptance Scenarios**:

1. **Given** a run failed after an approved plan and has an eligible pre-execution checkpoint for the current plan version, **When** the recovery action is invoked, **Then** the run restores bounded shared context and re-enters the existing execution bridge path.
2. **Given** a checkpoint is stale, invalidated, mismatched to the run, or not recovery-eligible, **When** recovery is requested, **Then** the action is rejected with an explicit bounded reason and no hidden mutation.
3. **Given** recovery succeeds, **When** the run timeline is queried, **Then** recovery request and recovery result events are present and explainable without leaking private runtime details.

---

### User Story 3 - Keep Checkpoint Semantics Compatible And Privacy-Safe (Priority: P2)

As a maintainer preserving `003`-`005`, I need checkpoint and recovery changes to remain additive, privacy-safe, and compatible with existing API, CLI, audit, and event consumers, so this slice improves observability without breaking the established mainline.

**Why this priority**: The slice crosses shared schema, persistence, engine, and transport surfaces; compatibility and privacy regression would be worse than having no checkpoint feature.

**Independent Test**: Run the direct run-engine, API, CLI, audit, and privacy regressions for create -> bind -> approve -> execute, then verify checkpoint fields are additive and bounded.

**Acceptance Scenarios**:

1. **Given** existing status, events, and audit consumers, **When** checkpoint metadata is added, **Then** envelopes remain compatible and new fields are optional.
2. **Given** checkpoint or recovery events include summaries, **When** payloads are inspected, **Then** they do not expose prompt text, secrets, raw provider responses, unrestricted local paths, or private runtime context.
3. **Given** legacy checkpoint helpers still exist, **When** maintainers inspect the codebase, **Then** the real approve/execute checkpoint model is the authoritative business path and the older helpers are either aligned or clearly compatibility-only.

### Edge Cases

- What happens when recovery is requested for a checkpoint tied to a superseded plan version?
- What happens when a run has multiple checkpoints but only an older one is recovery-eligible by policy?
- How does the system behave when execution never starts and the bridge fails before an execution-boundary checkpoint can be created?
- How does the system handle a successful recovery request whose re-entered bridge fails again?
- What happens when checkpoint metadata exists in older rows that only have stage and shared context snapshot fields?

## Core Workflow *(mandatory)*

Describe the primary workflow, state transitions, and affected modules in
Uniflo terms. Include data sources, Skill / Agent orchestration, sharing,
provenance, privacy, desensitization, permission, and audit behavior when
applicable.

- **Trigger**: A user creates a run, receives a current plan, approves it, and the existing run-owned execution bridge starts; if execution later fails within the supported recovery scope, a developer or caller invokes the run-owned recovery action for the latest eligible checkpoint.
- **Main path**:
  1. `create_run_for_task(...)` produces a run, plan, selection outcome, and waiting-for-confirmation state exactly as in `005`.
  2. `apply_plan_action(... approve ...)` marks the plan approved and records an approval-boundary checkpoint for the current run and plan version.
  3. The run enters the existing approved-plan execution bridge; if execution starts, the engine records an execution-boundary checkpoint with bounded recovery metadata.
  4. If execution completes, the engine records a terminal completion-boundary checkpoint; if execution fails in a supported way, it records a failure-boundary checkpoint and marks recovery eligibility according to policy.
  5. Audit and timeline queries return checkpoint metadata, artifact refs, relation refs, and recovery hints through existing run-centric surfaces.
  6. If recovery is requested for the latest eligible checkpoint tied to the current approved plan, the engine validates the boundary, restores bounded shared context, emits recovery events, and re-enters the same execution bridge path.
- **Affected modules**:
  - `modules/orchestration/run/engine.py`
  - `modules/orchestration/run/execution_bridge.py`
  - `modules/audit_trace/store/run_store.py`
  - `shared/schemas/run.py`
  - existing API/CLI surfaces under `apps/` and related tests
  - `docs/architecture/followups/` for any intentionally deferred recovery expansion
- **Failure and partial-result behavior**:
  - Recovery is rejected for stale plan versions, mismatched checkpoints, ineligible checkpoints, invalidated checkpoints, or unsupported terminal states.
  - Checkpoint payloads remain bounded and privacy-safe; no raw provider/tool/runtime transcripts are stored.
  - Existing artifact and relation refs continue to be queryable even when recovery is unavailable.
  - A second failure after recovery remains auditably visible and does not trigger hidden retry loops.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST define an additive run-owned checkpoint model with the minimum fields: `checkpoint_id`, `run_id`, `plan_id`, `plan_version`, `checkpoint_kind`, `stage`, `state`, `status`, `summary`, `recovery_action`, `recovery_eligible`, `recovery_reason`, `shared_context_snapshot`, `artifact_ref_ids`, `relation_ref_ids`, `created_at`, and optional `superseded_at`.
- **FR-002**: System MUST keep the checkpoint model lightweight and MUST NOT persist raw tool transcripts, prompt text, provider payloads, unrestricted runtime snapshots, or environment dumps inside checkpoint records.
- **FR-003**: System MUST create checkpoints only on explicit boundaries of the real approve/execute mainline, not on every event or tool step.
- **FR-004**: System MUST record an approval-boundary checkpoint after plan approval is accepted and before execution bridge processing continues.
- **FR-005**: System MUST record an execution-boundary checkpoint when execution starts successfully and bounded execution context is available.
- **FR-006**: System MUST record either a completion-boundary checkpoint or a failure-boundary checkpoint as the terminal checkpoint for a started execution attempt.
- **FR-007**: System MUST keep `Run`, `Plan`, and `run.second_level_skill_id` as the authoritative public business objects and MUST NOT introduce a second execution mainline for recovery.
- **FR-008**: System MUST expose checkpoint metadata through existing run audit and timeline surfaces using additive optional fields only.
- **FR-009**: System MUST provide one controlled run-owned recovery action that restores from an eligible checkpoint into the same approved-plan execution bridge path.
- **FR-010**: System MUST restore only from the latest recovery-eligible checkpoint tied to the current approved plan version unless the caller names a specific eligible checkpoint that is also the latest eligible checkpoint.
- **FR-011**: System MUST reject recovery when the checkpoint does not belong to the run, is not recovery-eligible, is invalidated or superseded, belongs to a stale or superseded plan version, or the run is in a terminal-completed state with no allowed recovery action.
- **FR-012**: System MUST rehydrate only bounded shared context during recovery and MUST place the run into a deterministic pre-execution recovery state before re-entering the bridge.
- **FR-013**: System MUST emit additive, bounded recovery lifecycle events for recovery request and recovery result.
- **FR-014**: System MUST classify checkpoint status using a bounded model sufficient to distinguish available, superseded, and invalidated boundaries.
- **FR-015**: System MUST classify recovery action using a bounded model sufficient to distinguish `re-enter_execution_bridge`, `retry_execution_from_approved_boundary`, and `none`.
- **FR-016**: System MUST invalidate or supersede prior checkpoints when a replan or later state transition makes earlier boundaries unsafe for recovery.
- **FR-017**: System MUST keep existing create/status/plan/events/audit/API/CLI contracts from `003`-`005` compatible; any new checkpoint or recovery fields MUST be additive and optional.
- **FR-018**: System MUST preserve the current create -> auto bind -> approve -> execute happy path for capability-driven single-skill runs without requiring recovery.
- **FR-019**: System MUST keep checkpoint and recovery payloads privacy-safe by redacting prompt text, secrets, unrestricted local paths, raw provider responses, and internal-only runtime context.
- **FR-020**: System MUST support deterministic tests for approval-boundary checkpoint creation, execution-boundary checkpoint creation, failure-boundary checkpoint creation, checkpoint invalidation on replan, recovery rejection cases, recovery success, and bounded payload privacy.
- **FR-021**: System MUST either align existing legacy checkpoint helpers with the new bounded checkpoint model or clearly limit them to compatibility-only behavior so the real approve/execute path remains authoritative.
- **FR-022**: System MUST support a real validation path proving planner-backed create -> bind -> approve -> execute still works and that a controlled failure can be recovered through the same run-owned bridge.

### Key Entities *(include if feature involves data)*

- **Run Checkpoint**: A bounded, run-owned record of a real execution boundary tied to one run and one plan version, including checkpoint kind, status, recovery metadata, and a bounded shared-context snapshot.
- **Checkpoint Recovery Action**: The single supported run-owned action that validates checkpoint eligibility, restores bounded state, and re-enters the approved-plan execution bridge without creating a second execution path.
- **Checkpoint Boundary Kind**: The classification that explains why a checkpoint exists, such as approval, execution start, completion, or failure.
- **Checkpoint Recovery Eligibility**: The bounded policy result that explains whether recovery is allowed for a checkpoint and why.

### Governance Requirements *(include if applicable)*

- **GR-001**: This feature MUST remain inside the current P1 run-centric boundary and MUST NOT expand into scheduler, background recovery orchestration, memory, recommendation, multi-agent recovery graphs, or frontend redesign.
- **GR-002**: `Run` remains the sole public execution mainline; checkpoint and recovery semantics MUST be owned by the run kernel rather than by legacy `workflow` concepts.
- **GR-003**: Auditability must improve, not regress: checkpoint creation, checkpoint invalidation, recovery request, recovery result, and terminal outcome must all be queryable through existing run-centric surfaces.
- **GR-004**: Privacy boundaries from `003`-`005` remain intact throughout checkpoint creation and recovery; bounded summaries are allowed, raw runtime internals are not.
- **GR-005**: The checkpoint model must stay minimal and explanatory; it must not become an implicit full replay engine or a substitute for a future scheduler/recovery subsystem.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In covered approve-path tests, 100% of successful approvals produce at least one approval-boundary checkpoint tied to the current run and plan version.
- **SC-002**: Covered execution-start and execution-failure tests produce queryable checkpoint metadata that explains the boundary and recovery eligibility without requiring direct database inspection.
- **SC-003**: Covered recovery tests re-enter the same approved-plan execution bridge path for eligible checkpoints and reject ineligible checkpoints without mutating run or plan state.
- **SC-004**: Existing `003`-`005` create/bind/approve/execute regression suites continue to pass with only additive checkpoint and recovery data present.
- **SC-005**: Validation tests confirm checkpoint and recovery payloads do not expose prompt text, secrets, raw provider responses, unrestricted paths, or private runtime blobs.
- **SC-006**: Real-scene validation proves planner-backed create -> auto bind -> approve -> execute still works and that a controlled failure can be recovered through the bounded run-owned recovery action.

## Assumptions

- `003`, `004`, and `005` are the stable compatibility baseline for this slice.
- `run.second_level_skill_id` remains the existing bound single skill reused by both normal execution and recovery.
- The first supported recovery policy restores from the latest eligible checkpoint for the current approved plan version; broader retry graphs remain out of scope.
- Older checkpoint rows may exist with only stage and shared-context snapshot data, so storage changes must be additive and tolerant of missing new fields.
- A second failure after recovery is acceptable so long as it remains explicit, auditable, and does not trigger hidden loops.
