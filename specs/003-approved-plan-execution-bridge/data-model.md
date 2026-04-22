# Data Model: Approved Plan Execution Bridge

## Run

**Purpose**: Existing execution spine that now owns the approved-to-execute bridge.

**Relevant Existing Fields**:

- `run_id`
- `goal`
- `status`
- `stage`
- `shared_context`
- `started_at`
- `updated_at`
- `finished_at`

**State / Stage Behavior for This Slice**:

- Before approval: `waiting_input/plan_build`
- Bridge accepted and started: `running/subagent_execute`
- Bridge running: stays `running/subagent_execute`
- Bridge completed successfully: `completed/done`
- Bridge failed before or during execution: `failed/done`

**Validation Rules**:

- Approve path still requires the run to be awaiting confirmation before any bridge attempt starts.
- Terminal runs must end in exactly one terminal state.
- Existing reject and replan transitions remain valid and separate from the bridge.

## Plan

**Purpose**: Existing approved plan remains the user control object and the authorization boundary for execution.

**Relevant Existing Fields**:

- `plan_id`
- `run_id`
- `version`
- `status`
- `summary`
- `steps`
- `planner_mode`
- `planner_fallback_reason`

**Behavior for This Slice**:

- `Plan.status=approved` is preserved even if the bridge later fails to start or complete.
- Planner source metadata remains unchanged and is not converted into execution-specific semantics.
- The bridge may project approved plan steps into bounded execution-step progress, but it does not require one-to-one runtime fidelity for every plan step.

## ApprovedExecutionBridgeRequest

**Purpose**: Internal bridge input owned by the run kernel.

**Fields**:

- `run_id`
- `plan_id`
- `plan_version`
- `task_goal`
- `plan_summary`
- `plan_steps`
- `planner_mode`
- `session_id`

**Validation Rules**:

- Derived only after approval validation succeeds.
- Uses bounded summaries and existing plan metadata only.
- Does not contain prompt text, raw provider response, or private runtime context.

## ApprovedExecutionBridgeResult

**Purpose**: Internal normalized output from the execution adapter back into the run bridge.

**Fields**:

- `started`: whether execution actually started
- `completed`: whether execution reached successful terminal completion
- `failure_category`: bounded safe category when unsuccessful
- `failure_summary`: bounded user/audit-safe summary
- `step_results`: bounded progress records
- `artifact_refs`: safe output references
- `relation_refs`: safe audit relationship references
- `result_summary`: bounded structured completion summary

**Validation Rules**:

- `failure_category` must come from the bounded bridge-safe category set.
- `failure_summary` must be short and redaction-safe.
- `artifact_refs` and `relation_refs` must already satisfy shared contract validation before persistence.

## ExecutionProgressRecord

**Purpose**: Bridge-owned progress unit used to emit run-centric execution events.

**Fields**:

- `step_id`: stable bridge step id or projected plan step id
- `plan_step_id`: optional original plan step id
- `title`: short user-visible title
- `status`: `started`, `completed`, or `failed`
- `summary`: bounded safe summary
- `artifact_ids`: optional produced artifact ids

**Validation Rules**:

- Records must be ordered.
- Summaries must remain small and safe for direct event payload use.
- Progress records must not expose raw tool invocation output or internal workflow traces.

## ExecutionBridgeFailureCategory

**Purpose**: Stable bounded classification for approve-path bridge degradation and failure.

**Allowed Values**:

- `bridge_unavailable`
- `unsupported_plan`
- `runtime_failure`

**Usage**:

- Appears in execution-failure event payloads and in run-failure safe payload summaries if needed.
- May have richer internal diagnostics, but only the bounded category crosses shared boundaries.

## RunEvent Additions

**Existing Event Types Reused**:

- `plan.approved`
- `run.state_changed`
- `run.stage_changed`
- `run.completed`
- `run.failed`
- `artifact.created`
- `audit.relation_recorded`

**Additive Event Types**:

- `execution.started`
- `execution.step_started`
- `execution.step_completed`
- `execution.step_failed`

**Execution Event Payload Fields**:

- `plan_id`
- `plan_version`
- `step_id`
- `plan_step_id`
- `step_title`
- `failure_category`
- `reason_summary`
- `artifact_ids`
- `result_summary`

**Validation Rules**:

- All payload fields are optional-by-event and bounded.
- Payload values must be redactable and safe for ordered timeline display.

## ArtifactRef Usage

**Purpose**: Preserve output discoverability without changing audit response shape.

**Types Used**:

- Existing `result`
- Existing `log` only for safe execution-log summary material if produced

**Validation Rules**:

- `content_ref` must be a controlled reference, not a raw private payload.
- Raw local paths must be redacted or replaced by controlled references before persistence.

## AuditRelationRef Usage

**Purpose**: Explain what the bridge used or produced through the existing audit model.

**Relation Types Used**:

- Existing `produced_artifact`
- Existing `uses_skill` when a stable skill id is available
- Existing `uses_tool` only when the bridge can safely expose a stable public tool id

**Validation Rules**:

- No raw internal workflow step ids or provider-specific identifiers are exposed unless already safe and stable.
