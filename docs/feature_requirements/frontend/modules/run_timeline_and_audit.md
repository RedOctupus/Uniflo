# Run Timeline and Audit

## Purpose

Define the P1 frontend surface for making `RunEvent`, checkpoints, artifacts, and audit relationships visible enough to debug and recover core platform runs.

## In Scope

- Timeline display for run stages and ordered events.
- Basic checkpoint and restore-state indicators.
- Links between session, run, artifacts, and skill/tool usage where available.
- Read-only audit and replay-oriented views.

## Out of Scope

- Scheduler-specific history dashboards.
- Market governance audit workflows.
- Long-term asset performance analytics.
- Feedback, recommendation, memory, or self-learning history.

## Related Shared Contracts

- [Run / Plan / Event contract](../../shared_contracts/schemas/run_plan_event.md)
- [Core function requirements index](../../roadmap/core_function_requirements.md)
- [User interaction matrix](../../roadmap/capability_matrices/user_interaction_core_function_matrix.md)

## Related Backend Capabilities

- [Audit trace and artifacts](../../backend/modules/audit_trace_and_artifacts.md)
- [Run kernel](../../backend/modules/run_kernel.md)
- [Chat and Run API](../../backend/modules/chat_and_run_api.md)

## Governance Boundary

- [Governance principles](../../governance/principles.md)
- [Reference boundary](../../governance/reference_boundary.md)

This module is limited to P1 observability and audit visibility.

## Minimum Acceptance Signals

- Events render in ascending `RunEvent.seq` order with timestamp, stage, event type, and safe display payload.
- Timeline grouping can distinguish intake, plan, confirm, execute, checkpoint, audit, and complete stages.
- Run details expose enough state to distinguish created, awaiting confirmation, running, paused, failed, completed, and cancelled paths.
- Checkpoint references are visible with status and creation time without promising full scheduler recovery.
- Artifact and relation links use `ArtifactRef` and `AuditRelationRef` identifiers instead of raw paths or payloads.
- Missing, redacted, or deleted audit data is shown explicitly as unavailable.
- Market governance, scheduler history, memory, feedback, and recommendation audit views remain deferred.
