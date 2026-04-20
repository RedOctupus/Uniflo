# Plan Control

## Purpose

Define the P1 frontend surface for showing a structured plan before execution and allowing the user to confirm, reject, edit, or request replanning.

## In Scope

- Rendering structured plan steps, dependencies, risks, and confirmation points.
- User actions for approve, reject, edit, and replan.
- Displaying plan version or replan status when available.
- Mapping plan actions to run state/stage transitions.

## Out of Scope

- Market publishing approval flows.
- Scheduler pause/resume controls beyond generic P1 run state display.
- Memory-driven personalization of plan content.
- Recommendation or self-learning explanations.

## Related Shared Contracts

- [Run / Plan / Event contract](../../shared_contracts/schemas/run_plan_event.md)
- [Core function requirements index](../../roadmap/core_function_requirements.md)
- [Implementation framework matrix](../../roadmap/capability_matrices/implementation_framework_core_function_matrix.md)

## Related Backend Capabilities

- [Planning and coordination](../../backend/modules/planning_and_coordination.md)
- [Run kernel](../../backend/modules/run_kernel.md)
- [Chat and Run API](../../backend/modules/chat_and_run_api.md)

## Governance Boundary

- [Governance principles](../../governance/principles.md)
- [Reference boundary](../../governance/reference_boundary.md)

This module covers P1 plan control only. Deferred P2/P3 plan influences can be referenced but not specified here.

## Minimum Acceptance Signals

- The frontend renders `Plan.summary`, ordered `PlanStep` items, dependency hints, and confirmation status from structured data only.
- Approve, reject, edit, and replan actions map to explicit `PlanAction` values and send the current `plan_id` and `version`.
- Plan status changes are reflected through allowed `PlanStatus` values and visible in the run state/stage context.
- Replanned or superseded plans remain distinguishable from the active plan.
- Controls are disabled when required plan fields, run identity, or allowed next actions are missing.
- Plan-related errors preserve the user's last submitted edit text until the backend returns a final state.
- Memory-driven or recommendation-driven plan changes remain out of scope and are not presented as P1 behavior.
