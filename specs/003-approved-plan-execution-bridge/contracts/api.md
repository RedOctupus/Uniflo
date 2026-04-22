# API Contract: Approved Plan Execution Bridge

## Compatibility Requirement

This slice preserves the existing top-level route set and response envelopes:

- `POST /api/runs`
- `POST /api/runs/{run_id}/plan/actions`
- `GET /api/runs/{run_id}`
- `GET /api/runs/{run_id}/plan`
- `GET /api/runs/{run_id}/events`
- `GET /api/runs/{run_id}/audit`

No new mandatory route is required for this slice.

## POST /api/runs

**Request**: unchanged.

**Response**: unchanged top-level shape.

```json
{
  "ok": true,
  "run": {
    "run_id": "run_...",
    "state": "awaiting_confirmation",
    "stage": "confirm"
  },
  "plan": {
    "plan_id": "plan_...",
    "status": "awaiting_confirmation"
  }
}
```

## POST /api/runs/{run_id}/plan/actions with `action=approve`

**Request**: unchanged shape.

```json
{
  "plan_id": "plan_...",
  "version": 1,
  "action": "approve",
  "requested_by": "default_user"
}
```

**Response**: unchanged top-level shape, but the returned `run` may already reflect bridge start or bridge failure outcome.

Successful bridge start example:

```json
{
  "ok": true,
  "run": {
    "run_id": "run_...",
    "state": "running",
    "stage": "execute"
  },
  "plan": {
    "plan_id": "plan_...",
    "status": "approved"
  },
  "event": {
    "event_id": "evt_...",
    "run_id": "run_...",
    "event_type": "plan.approved",
    "seq": 8,
    "visibility": "audit"
  }
}
```

Bridge failure example:

```json
{
  "ok": true,
  "run": {
    "run_id": "run_...",
    "state": "failed",
    "stage": "complete"
  },
  "plan": {
    "plan_id": "plan_...",
    "status": "approved"
  },
  "event": {
    "event_id": "evt_...",
    "run_id": "run_...",
    "event_type": "plan.approved",
    "seq": 8,
    "visibility": "audit"
  }
}
```

## GET /api/runs/{run_id}

**Response shape**: unchanged.

Execution-bridge success path:

```json
{
  "ok": true,
  "run": {
    "run_id": "run_...",
    "state": "completed",
    "stage": "complete",
    "artifact_refs": [],
    "relation_refs": []
  }
}
```

Execution-bridge failure path:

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

## GET /api/runs/{run_id}/events

**Response shape**: unchanged ordered event list.

Execution bridge adds only safe event types and bounded payloads. Example event payloads:

```json
{
  "event_type": "execution.started",
  "payload": {
    "plan_id": "plan_...",
    "plan_version": 1
  }
}
```

```json
{
  "event_type": "execution.step_failed",
  "payload": {
    "step_id": "exec_step_1",
    "plan_step_id": "step_1",
    "failure_category": "runtime_failure",
    "reason_summary": "Skill execution failed safely."
  }
}
```

## GET /api/runs/{run_id}/audit

**Response shape**: unchanged.

The following arrays remain present even when empty:

- `checkpoints`
- `artifact_refs`
- `relation_refs`

Execution bridge may populate:

- produced result artifacts
- safe execution-log summary artifacts
- `produced_artifact` relations
- `uses_skill` relations when a stable safe skill id is available

## Prohibited Payload Data

Execution-bridge routes and queries must not expose:

- raw prompt text
- provider response bodies
- chain-of-thought or hidden reasoning
- API keys or tokens
- unrestricted local file paths
- raw workflow traces or internal-only step dumps
- full tool stdout/stderr or sandbox transcripts
