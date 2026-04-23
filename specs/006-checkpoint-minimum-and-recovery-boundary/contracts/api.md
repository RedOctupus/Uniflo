# API Contract: Checkpoint Minimum And Recovery Boundary

## Compatibility Requirement

This slice preserves the existing route set and top-level response envelopes for:

- `POST /api/runs`
- `POST /api/runs/{run_id}/plan/actions`
- `GET /api/runs/{run_id}`
- `GET /api/runs/{run_id}/plan`
- `GET /api/runs/{run_id}/events`
- `GET /api/runs/{run_id}/audit`

It adds one new run-owned recovery route:

- `POST /api/runs/{run_id}/checkpoints/{checkpoint_id}/recover`

All new checkpoint and recovery fields are additive and optional for older consumers.

## Existing Run Routes

### `POST /api/runs`

**Request**: unchanged.

**Response**: unchanged envelope.

Expected additive behavior:

- create path still auto-binds a single skill when applicable
- no checkpoint is required at create time
- recovery support does not alter the initial envelope

### `POST /api/runs/{run_id}/plan/actions`

**Request**: unchanged.

**Response**: unchanged envelope.

Expected additive behavior for `action=approve`:

- plan approval still returns `{run, plan, event}`
- approve path now records approval-boundary checkpoint metadata internally
- later run/event/audit queries expose the checkpoint additively

Expected additive behavior for `action=replan`:

- any prior checkpoints tied to superseded plan versions become invalidated or superseded
- response envelope remains unchanged

### `GET /api/runs/{run_id}/events`

**Response shape**: unchanged ordered event list.

Additive event families allowed:

- `checkpoint.created`
- `checkpoint.recovery_requested`
- `checkpoint.recovered`
- `checkpoint.recovery_failed`

Allowed payload additions:

- `checkpoint_id`
- `plan_id`
- `plan_version`
- `checkpoint_kind`
- `recovery_action`
- `recovery_eligible`
- bounded `reason_summary`

Disallowed payload additions:

- raw planner/provider output
- prompt text
- unrestricted file paths
- secrets or tokens
- private runtime blobs

### `GET /api/runs/{run_id}/audit`

**Response shape**: unchanged top-level envelope.

Expected additive checkpoint item shape:

```json
{
  "checkpoint_id": "chk_x",
  "run_id": "run_x",
  "plan_id": "plan_x",
  "plan_version": 1,
  "checkpoint_kind": "approval_boundary",
  "stage": "plan_build",
  "state": "awaiting_confirmation",
  "status": "available",
  "summary": "Last approved execution boundary.",
  "recovery_action": "re_enter_execution_bridge",
  "recovery_eligible": true,
  "recovery_reason": null,
  "artifact_ref_ids": [],
  "relation_ref_ids": [],
  "created_at": "2026-04-23T00:00:00Z",
  "superseded_at": null
}
```

Legacy rows may omit additive fields; older consumers must still treat checkpoint items as optional metadata.

## New Recovery Route

### `POST /api/runs/{run_id}/checkpoints/{checkpoint_id}/recover`

**Purpose**: Perform one controlled, run-owned recovery action for the named checkpoint boundary.

**Request body**:

```json
{
  "requested_by": "default_user"
}
```

`requested_by` is optional if the current API conventions already default it.

**Success response**:

- same top-level shape as other run action responses:
  - `run`
  - `plan`
  - `event`

**Expected behavior**:

- validate that the checkpoint belongs to the run
- validate that the checkpoint is the latest eligible checkpoint for the current approved plan version
- restore bounded run context
- re-enter the same approved-plan execution bridge
- return the updated run, current plan, and summary recovery event

**Failure behavior**:

- return a bounded client-visible error when the checkpoint is mismatched, stale, invalidated, not recovery-eligible, or unsupported for the run's current state
- do not mutate run or plan state on rejected recovery

## Privacy Requirement

No API response introduced by this slice may expose:

- prompt text
- raw provider responses
- raw tool transcripts
- unrestricted local filesystem paths
- secrets, tokens, or credentials
- internal-only runtime context not already safe for run-centric audit exposure
