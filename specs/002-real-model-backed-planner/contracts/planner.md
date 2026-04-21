# Planner Contract: Real Model Backed Planner

## Public Planner Entry Point

The run engine calls one planner entrypoint for both initial planning and replan.

```text
build_plan(
  run_id,
  user_request,
  version=1,
  replan_context=None,
  llm_client=None
) -> Plan
```

The exact function/class shape may vary during implementation, but the boundary must preserve these responsibilities:

- Accept run id, user request, target version, and optional bounded replan context.
- Return a contract-valid `Plan`.
- Never raise model/provider errors to API callers when fallback can produce a plan.
- Use the current rule fallback on any model path failure.

## LLM Adapter Responsibility

The planner-owned LLM adapter:

- Reuses `modules/orchestration/runtime/llm_impl.py`.
- Builds messages from bounded `PlannerInput`.
- Calls the model with non-streaming output.
- Returns raw text only to the parser, not to route handlers or run engine.
- Supports fake injection for tests.

## Parser Responsibility

The parser:

- Extracts a JSON object.
- Validates the expected candidate shape.
- Generates backend-owned ids and statuses.
- Converts the candidate to `Plan` / `PlanStep`.
- Rejects unsafe or invalid content and signals fallback.

## Fallback Responsibility

Fallback:

- Calls the existing minimal rule-based plan builder.
- Marks planner source as `rule_fallback` where compatible.
- Uses safe fallback categories only.
- Does not expose raw error details.

## Replan Responsibility

Replan input may include:

- `reason_summary`.
- `previous_plan_id`.
- `previous_plan_version`.
- `previous_plan_summary`.
- Compact previous step titles.

Replan input must not include:

- Full previous plan JSON.
- Full event history.
- Full chat transcript.
- Raw prompts or raw model output.
- Secrets or local paths.

