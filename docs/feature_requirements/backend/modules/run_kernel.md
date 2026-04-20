# Run Kernel

## Purpose

Define the P1 backend foundation for a unified `Run` lifecycle, including run creation, state/stage transitions, environment binding, checkpoint references, and event emission.

## In Scope

- Unified `Run` object and lifecycle rules.
- Entry-source binding for chat and P1 skill execution/creation flows.
- `RunState` / `RunStage` transition semantics.
- Minimal `RunEnvironment` binding and isolation metadata.
- Checkpoint reference creation and restore metadata boundaries.
- Emitting P1 `RunEvent` records for state changes and execution milestones.

## Out of Scope

- Production scheduler orchestration and recurring job execution.
- Market publish/install lifecycle.
- Memory writeback, feedback learning, recommendation, and self-learning.
- Full sandbox replay implementation beyond P1 environment references.

## Main Entities / APIs / Services

- `Run`
- `RunRequest`
- `RunContext`
- `RunState`
- `RunStage`
- `RunEnvironment`
- `RunCheckpoint`
- `RunEvent`
- run creation, state transition, stage transition, checkpoint reference, and event append services.

## Related Shared Contracts

- [Run / Plan / Event contract](../../shared_contracts/schemas/run_plan_event.md)
- [Core function requirements index](../../roadmap/core_function_requirements.md)
- [Implementation framework matrix](../../roadmap/capability_matrices/implementation_framework_core_function_matrix.md)

## Governance Boundary

- [Governance principles](../../governance/principles.md)
- [Reference boundary](../../governance/reference_boundary.md)

## Minimum Acceptance Signals

- Chat and P1 skill flows create or attach to a `Run` with required identity, source, owner, state, and stage fields.
- Illegal `RunState` / `RunStage` transitions are rejected or recorded as failed transitions instead of silently mutating state.
- Every state or stage transition emits an ordered `RunEvent`.
- Environment metadata is bound before execution-dependent work starts and excludes secrets or raw credentials.
- Checkpoint references can be created at stage boundaries and queried by `run_id`.
- Terminal runs have one clear terminal state: `failed`, `completed`, or `cancelled`.
- P2 sources such as market and scheduler are not required to be fully implemented, but they must not bypass the run lifecycle when later introduced.
