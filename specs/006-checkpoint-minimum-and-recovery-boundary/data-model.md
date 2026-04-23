# Data Model: Checkpoint Minimum And Recovery Boundary

## RunCheckpoint

**Purpose**: The run-owned, minimal boundary record for the real approve/execute mainline.

**Existing Fields**:

- `checkpoint_id`
- `run_id`
- `stage`
- `shared_context_snapshot`
- `created_at`

**New Additive Fields**:

- `plan_id: str | None`
- `plan_version: int | None`
- `state: RunState | None`
- `checkpoint_kind: CheckpointKind`
- `status: CheckpointStatus`
- `summary: str | None`
- `recovery_action: CheckpointRecoveryAction`
- `recovery_eligible: bool`
- `recovery_reason: str | None`
- `artifact_ref_ids: list[str]`
- `relation_ref_ids: list[str]`
- `superseded_at: datetime | None`

**Validation Rules**:

- Old rows with only the legacy checkpoint fields must still deserialize.
- `summary` and `recovery_reason` must be bounded and privacy-safe.
- `artifact_ref_ids` and `relation_ref_ids` are explanatory references only; they must not become required for checkpoint validity.
- `plan_id` and `plan_version` are required for all new real-mainline checkpoints.

## CheckpointKind

**Purpose**: Explain why the checkpoint exists.

**Values**:

- `approval_boundary`
- `execution_boundary`
- `completion_boundary`
- `failure_boundary`
- legacy fallback values may remain readable if older rows need them

**Validation Rules**:

- New real-mainline checkpoints must always use one of the bounded explicit values above.
- Legacy checkpoint rows without a stored kind may be mapped to a safe default compatibility kind during load.

## CheckpointStatus

**Purpose**: Express whether the checkpoint is still actionable.

**Values**:

- `available`
- `superseded`
- `invalidated`

**Validation Rules**:

- Only `available` checkpoints may be recovery-eligible.
- Replan or later invalidating state transitions must flip prior checkpoints away from `available`.

## CheckpointRecoveryAction

**Purpose**: Describe the only supported recovery behavior for a checkpoint.

**Values**:

- `none`
- `re_enter_execution_bridge`
- `retry_execution_from_approved_boundary`

**Validation Rules**:

- `none` always implies `recovery_eligible = false`.
- `retry_execution_from_approved_boundary` is only meaningful when recovery is operationally anchored to the latest eligible approved boundary.

## CheckpointRecoveryRequest

**Purpose**: The bounded run-owned input used by API/CLI and engine recovery calls.

**Fields**:

- `run_id`
- `checkpoint_id`
- `requested_by`
- `requested_at`

**Validation Rules**:

- `run_id` and `checkpoint_id` must match one stored checkpoint.
- The request carries no raw executor or plan mutation payloads.

## CheckpointRecoveryResult

**Purpose**: The normalized result returned by recovery flows.

**Fields**:

- `run`
- `plan`
- `event`
- optional checkpoint summary fields if needed for API/CLI explanation

**Validation Rules**:

- Response shape should align with current run-plan action summaries.
- Failures must be explicit and bounded, not partial silent mutation.

## Run

**Purpose**: The authoritative public execution object whose current approved plan, state/stage, and bound skill govern checkpoint creation and recovery.

**Relevant Existing Fields**:

- `run_id`
- `status`
- `stage`
- `second_level_skill_id`
- `shared_context`
- `result_summary`

**Behavior for This Slice**:

- Recovery restores only bounded `shared_context` and run state/stage needed to re-enter the bridge.
- `second_level_skill_id` remains the execution binding reused after recovery.
- Completed runs remain terminal unless a supported recovery path exists by policy.

## Plan

**Purpose**: The versioned approval boundary that determines checkpoint validity.

**Relevant Existing Fields**:

- `plan_id`
- `run_id`
- `version`
- `status`
- `supersedes_plan_id`
- `superseded_by_plan_id`

**Behavior for This Slice**:

- New checkpoints bind to exactly one plan version.
- Replan invalidates or supersedes prior checkpoints from older plan versions.
- Recovery is allowed only when the checkpoint still matches the current approved plan.

## Event / Audit Payloads

**Purpose**: Preserve compatibility while surfacing bounded checkpoint and recovery visibility.

**Expected Additive Payload Elements**:

- checkpoint summaries:
  - `checkpoint_id`
  - `plan_id`
  - `plan_version`
  - `checkpoint_kind`
  - `status`
  - `recovery_action`
  - `recovery_eligible`
  - `recovery_reason`
- recovery events:
  - `checkpoint_id`
  - `requested_by`
  - `result`
  - bounded `reason_summary`

**Validation Rules**:

- Payloads remain privacy-safe and bounded.
- Checkpoint query output must stay additive to current audit envelope.
