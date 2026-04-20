# Audit Trace and Artifacts

## Purpose

Define the P1 backend capability for recording, querying, and exposing run events, audit records, checkpoints, artifacts, and basic capability relationships.

## In Scope

- `RunEvent` append and query behavior.
- Run audit summary and details.
- Checkpoint and artifact references.
- Session/run/artifact/skill relation queries needed by P1 UI.
- Ordered replay-oriented data for frontend timeline and tests.

## Out of Scope

- Market governance audit workflows.
- Scheduler-specific operational history.
- Long-term asset memory and performance analytics.
- Feedback/recommendation/self-learning histories.

## Main Entities / APIs / Services

- `RunEvent`
- `RunCheckpoint`
- `Artifact`
- `AuditRelation`
- `RunAuditSummary`
- event store, run store, artifact store, relation query, and public audit API.

## Related Shared Contracts

- [Run / Plan / Event contract](../../shared_contracts/schemas/run_plan_event.md)
- [Core function requirements index](../../roadmap/core_function_requirements.md)
- [Implementation framework matrix](../../roadmap/capability_matrices/implementation_framework_core_function_matrix.md)

## Governance Boundary

- [Governance principles](../../governance/principles.md)
- [Reference boundary](../../governance/reference_boundary.md)

## Minimum Acceptance Signals

- Events can be appended idempotently or rejected deterministically when sequence conflicts occur.
- Events can be queried by `run_id` in deterministic `seq` order with pagination or bounded result behavior.
- Run details expose current state, stage, checkpoint refs, artifact refs, and relation refs using shared contract shapes.
- Artifact references never expose raw private content or local paths as the only retrievable identifier.
- Audit relations are explicit enough to explain which skill, tool, plan, artifact, or subtask was involved.
- Missing, redacted, deleted, or partial audit data is represented explicitly.
- Market governance history, scheduler history, memory history, feedback, and recommendation analytics remain deferred.
