# API Contract: Real Model Backed Planner

## Compatibility Requirement

`POST /api/runs` keeps the same top-level response shape introduced by `001-run-plan-event-backend-loop`:

```json
{
  "ok": true,
  "run": {},
  "plan": {}
}
```

No route rename is introduced for this slice.

## POST /api/runs

**Request**: unchanged.

```json
{
  "task": "Plan a three-day Shanghai family trip with food and museum options",
  "session_id": "optional-session-id",
  "owner_id": "default_user",
  "source": "chat",
  "target_type": "prompt"
}
```

**Response**: unchanged top-level shape. The `plan` remains the existing `Plan` contract. It may include safe planner source metadata.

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
    "run_id": "run_...",
    "version": 1,
    "status": "awaiting_confirmation",
    "summary": "Task-specific plan summary",
    "steps": [
      {
        "step_id": "step_1",
        "title": "Clarify travel constraints",
        "description": "Review destination, dates, family constraints, and preferred pacing.",
        "depends_on": [],
        "status": "pending",
        "assigned_role": "planner",
        "expected_output": "Confirmed planning assumptions"
      }
    ],
    "risks": [],
    "confirmation_required": true,
    "planner_mode": "llm"
  }
}
```

If the implementation chooses event-only source marking for compatibility, `planner_mode` may be absent from the response plan and must be present in `plan.created` event payload instead.

## Fallback Response

Fallback still returns HTTP success for valid task submissions because fallback is expected degraded behavior.

```json
{
  "ok": true,
  "run": {},
  "plan": {
    "plan_id": "plan_...",
    "run_id": "run_...",
    "version": 1,
    "status": "awaiting_confirmation",
    "summary": "Plan for: user task",
    "steps": [],
    "risks": [],
    "confirmation_required": true,
    "planner_mode": "rule_fallback"
  }
}
```

Do not expose fallback exception text, provider responses, stack traces, prompts, keys, or hidden context.

## POST /api/runs/{run_id}/plan/actions

Request shape remains unchanged. For `action = "replan"`, the existing action route calls the same planner entrypoint used by initial plan generation.

```json
{
  "plan_id": "plan_...",
  "version": 1,
  "action": "replan",
  "reason": "Make the plan more suitable for a family with a toddler.",
  "requested_by": "default_user"
}
```

Response top-level shape remains unchanged:

```json
{
  "ok": true,
  "run": {},
  "plan": {
    "plan_id": "plan_...",
    "run_id": "run_...",
    "version": 2,
    "status": "awaiting_confirmation",
    "supersedes_plan_id": "plan_previous",
    "planner_mode": "llm"
  },
  "event": {
    "event_id": "evt_...",
    "run_id": "run_...",
    "event_type": "plan.replanned",
    "seq": 10,
    "visibility": "audit"
  }
}
```

## Event Source Metadata

`plan.created` and `plan.replanned` events may include:

```json
{
  "plan_id": "plan_...",
  "version": 1,
  "planner_mode": "llm"
}
```

Fallback events may include only safe category data:

```json
{
  "plan_id": "plan_...",
  "version": 1,
  "planner_mode": "rule_fallback",
  "fallback_reason": "invalid_json"
}
```

## Prohibited Response Data

Responses and event payloads must not include:

- Raw prompt text.
- Chain-of-thought or hidden reasoning.
- API keys, tokens, provider credentials, or env var values.
- Raw provider responses.
- Provider stack traces or exception messages.
- Unrestricted local filesystem paths.
- Full previous plan JSON or full event history.

