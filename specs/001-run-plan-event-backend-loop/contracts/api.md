# API Contract: Run Plan Event Backend Loop

This contract documents the backend-verifiable surface for the current slice. Exact route names may be adjusted during implementation, but the request/response fields and validation behavior must remain equivalent.

## Create Run and Plan

`POST /api/runs`

Request:

```json
{
  "task": "Summarize this goal into an execution plan",
  "session_id": "optional-session-id",
  "owner_id": "default_user",
  "source": "chat",
  "target_type": "prompt"
}
```

Response:

```json
{
  "ok": true,
  "run": {
    "run_id": "run_...",
    "session_id": "optional-session-id",
    "owner_id": "default_user",
    "source": "chat",
    "target_type": "prompt",
    "state": "awaiting_confirmation",
    "stage": "confirm",
    "created_at": "2026-04-20T00:00:00Z",
    "updated_at": "2026-04-20T00:00:00Z"
  },
  "plan": {
    "plan_id": "plan_...",
    "run_id": "run_...",
    "version": 1,
    "status": "awaiting_confirmation",
    "summary": "Short plan summary",
    "steps": [
      {
        "step_id": "step_1",
        "title": "Understand request",
        "description": "Optional safe description",
        "depends_on": [],
        "status": "pending",
        "assigned_role": "planner",
        "expected_output": "Structured plan"
      }
    ],
    "risks": [],
    "confirmation_required": true,
    "created_at": "2026-04-20T00:00:00Z",
    "updated_at": "2026-04-20T00:00:00Z"
  }
}
```

Validation:

- Empty task returns validation error.
- Unsupported source or target type returns validation error.
- Response must include both run and plan for successful creation.

## Get Run Status

`GET /api/runs/{run_id}`

Response:

```json
{
  "ok": true,
  "run": {
    "run_id": "run_...",
    "session_id": "optional-session-id",
    "owner_id": "default_user",
    "source": "chat",
    "target_type": "prompt",
    "state": "awaiting_confirmation",
    "stage": "confirm",
    "created_at": "2026-04-20T00:00:00Z",
    "updated_at": "2026-04-20T00:00:00Z",
    "artifact_refs": [],
    "relation_refs": []
  }
}
```

Validation:

- Unknown `run_id` returns not found.
- Response must not require frontend reconstruction from events alone.

## Get Current Plan

`GET /api/runs/{run_id}/plan`

Response:

```json
{
  "ok": true,
  "plan": {
    "plan_id": "plan_...",
    "run_id": "run_...",
    "version": 1,
    "status": "awaiting_confirmation",
    "summary": "Short plan summary",
    "steps": [],
    "risks": [],
    "confirmation_required": true,
    "created_at": "2026-04-20T00:00:00Z",
    "updated_at": "2026-04-20T00:00:00Z"
  }
}
```

Validation:

- Missing plan returns an explicit not found or unavailable response.
- Latest plan must preserve version and supersession trace when replanned.

## Apply Plan Action

`POST /api/runs/{run_id}/plan/actions`

Request:

```json
{
  "plan_id": "plan_...",
  "version": 1,
  "action": "approve",
  "reason": "optional safe reason"
}
```

Supported action values:

- `approve`
- `reject`
- `replan`

Deferred action:

- `edit` must return explicit unsupported/deferred behavior unless implemented later by tasks.

Response:

```json
{
  "ok": true,
  "run": {
    "run_id": "run_...",
    "state": "running",
    "stage": "execute",
    "updated_at": "2026-04-20T00:00:00Z"
  },
  "plan": {
    "plan_id": "plan_...",
    "run_id": "run_...",
    "version": 1,
    "status": "approved",
    "updated_at": "2026-04-20T00:00:00Z"
  },
  "event": {
    "event_id": "evt_...",
    "run_id": "run_...",
    "event_type": "plan.approved",
    "seq": 5,
    "visibility": "audit"
  }
}
```

Validation:

- Mismatched `run_id`, missing `plan_id`, missing version, or stale version fails without mutation.
- Illegal action for the current plan status fails without mutation.
- Duplicate action returns deterministic idempotent success or conflict.

## Get Event Timeline

`GET /api/runs/{run_id}/events`

Response:

```json
{
  "ok": true,
  "events": [
    {
      "event_id": "evt_...",
      "run_id": "run_...",
      "session_id": "optional-session-id",
      "event_type": "run.created",
      "stage": "intake",
      "state": "created",
      "seq": 1,
      "timestamp": "2026-04-20T00:00:00Z",
      "payload": {},
      "visibility": "audit"
    }
  ]
}
```

Validation:

- Events are sorted by strictly increasing `seq`.
- Payloads are small structured values and must not expose secrets, raw files, or unrestricted local paths.

## Get Audit Summary

`GET /api/runs/{run_id}/audit`

Response:

```json
{
  "ok": true,
  "run_id": "run_...",
  "checkpoints": [],
  "artifact_refs": [],
  "relation_refs": [
    {
      "relation_id": "rel_...",
      "run_id": "run_...",
      "from_type": "run",
      "from_id": "run_...",
      "to_type": "plan",
      "to_id": "plan_...",
      "relation_type": "has_plan",
      "visibility": "audit",
      "created_at": "2026-04-20T00:00:00Z"
    }
  ]
}
```

Validation:

- Empty arrays are valid.
- Unavailable/deferred data is explicit rather than silently omitted.
- References use identifiers and safe labels only.
