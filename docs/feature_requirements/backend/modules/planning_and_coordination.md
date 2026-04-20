# Planning and Coordination

## Purpose

Define the P1 backend capability for turning a request into a structured plan, exposing control points, and coordinating planner/resolver/creator/executor responsibilities within a run.

## In Scope

- Requirement parsing and missing-information signals.
- Structured plan generation.
- Plan confirmation, rejection, edit, and replan request handling.
- Minimal coordinator/subtask boundaries needed for P1 skill reuse and creation.
- Emitting plan-related events and audit records.

## Out of Scope

- Memory-driven planning personalization.
- Recommendation ranking beyond P1 skill candidate explanation.
- Market governance workflows.
- Scheduler recovery coordination.

## Main Entities / APIs / Services

- `Plan`
- `PlanStep`
- `PlanDecision`
- `PlanAction`
- `SubAgentTask`
- planner, resolver, creator, executor, and coordinator service boundaries.

## Related Shared Contracts

- [Run / Plan / Event contract](../../shared_contracts/schemas/run_plan_event.md)
- [Core function requirements index](../../roadmap/core_function_requirements.md)
- [Implementation framework matrix](../../roadmap/capability_matrices/implementation_framework_core_function_matrix.md)

## Governance Boundary

- [Governance principles](../../governance/principles.md)
- [Reference boundary](../../governance/reference_boundary.md)

## Minimum Acceptance Signals

- A plan is returned as structured `Plan` data before execution when P1 control is required.
- Missing information is represented as plan/intake state, not as unstructured assistant prose only.
- Approve, reject, edit, and replan requests validate `plan_id`, `version`, `run_id`, and allowed next action.
- User plan actions produce auditable `RunEvent` records and update run state/stage consistently.
- Replanning preserves traceability to the previous plan version, user reason, and superseded status.
- Coordinator/subtask data is sufficient for frontend progress display without exposing internal-only prompts or chain-of-thought.
- P3 memory/recommendation inputs are not required for plan decisions in P1.
