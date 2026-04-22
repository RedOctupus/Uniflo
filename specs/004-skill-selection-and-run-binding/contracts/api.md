# API Contract: Skill Selection and Run Binding

## Compatibility Requirement

This slice preserves the existing top-level route set and response envelopes:

- `POST /api/runs`
- `POST /api/runs/{run_id}/plan/actions`
- `GET /api/runs/{run_id}`
- `GET /api/runs/{run_id}/plan`
- `GET /api/runs/{run_id}/events`
- `GET /api/runs/{run_id}/audit`

No new mandatory route is required.

## POST /api/runs

**Request**: unchanged.

**Response**: unchanged top-level shape. The returned run may already include a bound `second_level_skill_id` through the existing run contract field if selection succeeded during plan creation.

Example:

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

The approve route does not gain new selector-policy input. It consumes the current run state and current plan version exactly as before.

**Response**: unchanged top-level shape.

- If a valid skill was already bound, `003` bridge reuses it.
- If no valid binding exists, subsequent run state and events expose the bounded selector-related outcome compatibly.

## GET /api/runs/{run_id}

**Response shape**: unchanged.

The existing run representation may reflect:

- `second_level_skill_id` set on successful binding
- unchanged `state` and `stage` of `awaiting_confirmation/confirm` before approval

No new top-level selector object is required.

## GET /api/runs/{run_id}/events

**Response shape**: unchanged ordered event list.

This slice may add safe selector event types, for example:

```json
{
  "event_type": "run.skill_bound",
  "payload": {
    "plan_id": "plan_...",
    "plan_version": 1,
    "selected_skill_id": "skills/default/meituan-travel",
    "reason_summary": "single active candidate matched current travel/content request"
  }
}
```

```json
{
  "event_type": "skill.selection_failed",
  "payload": {
    "plan_id": "plan_...",
    "plan_version": 1,
    "failure_category": "ambiguous_skill_match",
    "reason_summary": "multiple active skills remained materially tied"
  }
}
```

## GET /api/runs/{run_id}/audit

**Response shape**: unchanged.

The following arrays remain present even when empty:

- `checkpoints`
- `artifact_refs`
- `relation_refs`

This slice may populate:

- `uses_skill` relation refs for successful binding
- no new required audit envelope

## Prohibited Payload Data

Selector-related API responses must not expose:

- prompts or raw planner/provider content
- secrets, tokens, or keys
- unrestricted local paths
- raw stack traces
- raw workflow traces
- remote market search/install details that are outside this slice
