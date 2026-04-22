# CLI Contract: Approved Plan Execution Bridge

## Compatibility Requirement

The existing `run-plan` CLI command family remains the validation surface:

- `run-plan create`
- `run-plan action`
- `run-plan status`
- `run-plan plan`
- `run-plan events`

No new mandatory CLI subcommand is required for this slice.

## `run-plan create`

**Output shape**: unchanged.

```json
{
  "ok": true,
  "run_id": "run_...",
  "plan_id": "plan_...",
  "plan_version": 1,
  "run_state": "awaiting_confirmation",
  "run_stage": "confirm"
}
```

## `run-plan action --action approve`

**Output shape**: unchanged.

Bridge start example:

```json
{
  "ok": true,
  "run_id": "run_...",
  "plan_id": "plan_...",
  "plan_version": 1,
  "plan_status": "approved",
  "run_state": "running",
  "run_stage": "execute",
  "event_seq": 8,
  "event_type": "plan.approved"
}
```

Bridge failure example:

```json
{
  "ok": true,
  "run_id": "run_...",
  "plan_id": "plan_...",
  "plan_version": 1,
  "plan_status": "approved",
  "run_state": "failed",
  "run_stage": "complete",
  "event_seq": 8,
  "event_type": "plan.approved"
}
```

## `run-plan status`

**Output shape**: unchanged.

Execution completion path:

```json
{
  "ok": true,
  "run": {
    "run_id": "run_...",
    "state": "completed",
    "stage": "complete"
  }
}
```

Execution failure path:

```json
{
  "ok": true,
  "run": {
    "run_id": "run_...",
    "state": "failed",
    "stage": "complete"
  }
}
```

## `run-plan events`

**Output shape**: unchanged array of ordered events.

The CLI consumer must be able to observe new execution event types without any new envelope:

- `execution.started`
- `execution.step_started`
- `execution.step_completed`
- `execution.step_failed`

## Error Handling

The CLI continues to return non-zero exit codes with JSON error envelopes for:

- unknown run ids
- stale plan versions
- illegal plan actions
- missing plans

Bridge failure after approval is not a CLI transport error; it is represented as a successful approve response followed by `failed/complete` run state in follow-up status and event queries.
