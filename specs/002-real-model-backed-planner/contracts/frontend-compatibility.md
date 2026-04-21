# Frontend Compatibility: Real Model Backed Planner

## Current Frontend Requirement

No frontend implementation is required for this slice.

## API Compatibility

Existing frontend or future frontend consumers can continue reading:

- `response.ok`
- `response.run`
- `response.plan`
- `plan.plan_id`
- `plan.run_id`
- `plan.version`
- `plan.status`
- `plan.summary`
- `plan.steps`
- `plan.risks`
- `plan.confirmation_required`

## Planner Source Display

Future UI may show planner source using one of:

- `plan.planner_mode`, if the schema includes a plan-level source marker.
- `plan.created` / `plan.replanned` event payload `planner_mode`, if source marker remains event-only.

Allowed display categories:

- `llm`: model-backed plan.
- `rule_fallback`: deterministic fallback plan.

Do not display provider, model, prompt, raw output, stack trace, or credential details.

## No UI Changes This Slice

This slice does not require:

- A new plan page.
- A prompt viewer.
- A model debug panel.
- A new approval/reject/replan UI.
- Frontend handling for provider errors.
- Scheduler, market, memory, recommendation, feedback, or skill lifecycle UI.

