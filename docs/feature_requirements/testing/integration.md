# Integration Testing

## Purpose

Define the P1 integration testing boundary for cross-module behavior between frontend-facing APIs, backend services, shared contracts, and audit persistence.

## P1 Module Coverage

| Flow | Frontend module | Backend modules | Shared contract |
| ---- | --------------- | --------------- | --------------- |
| Chat starts run | [Chat and Run Console](../frontend/modules/chat_and_run_console.md) | [Chat and Run API](../backend/modules/chat_and_run_api.md), [Run Kernel](../backend/modules/run_kernel.md) | [Run](../shared_contracts/schemas/run_plan_event.md#run) |
| Plan action updates run | [Plan Control](../frontend/modules/plan_control.md) | [Planning and Coordination](../backend/modules/planning_and_coordination.md), [Run Kernel](../backend/modules/run_kernel.md) | [Plan](../shared_contracts/schemas/run_plan_event.md#plan), [RunEvent](../shared_contracts/schemas/run_plan_event.md#runevent) |
| Timeline reads audit | [Run Timeline and Audit](../frontend/modules/run_timeline_and_audit.md) | [Audit Trace and Artifacts](../backend/modules/audit_trace_and_artifacts.md) | [RunEvent](../shared_contracts/schemas/run_plan_event.md#runevent), [Checkpoint](../shared_contracts/schemas/run_plan_event.md#checkpoint) |
| Artifact/relation links | [Run Timeline and Audit](../frontend/modules/run_timeline_and_audit.md) | [Audit Trace and Artifacts](../backend/modules/audit_trace_and_artifacts.md) | [ArtifactRef](../shared_contracts/schemas/run_plan_event.md#artifactref), [AuditRelationRef](../shared_contracts/schemas/run_plan_event.md#auditrelationref) |

## What should be tested now

- Chat request creates or resumes a session, persists message, creates/attaches run, and returns shared contract shapes.
- Plan generation and plan action APIs update run state/stage and emit plan events consistently.
- Event stream or event query output matches shared contract shapes and preserves sequence ordering.
- Checkpoint and artifact references are visible through run/audit APIs.
- P1 skill reuse or creation path emits traceable plan/event/audit data when the backend path exists.
- Environment metadata is visible without exposing secrets.

## Minimum Test Matrix

| Integration path | Minimum assertion |
| ---------------- | ----------------- |
| Chat -> Run | API response includes session, run reference, and persisted message order. |
| Plan -> RunEvent | Plan approval/replan changes run state/stage and emits ordered events. |
| RunEvent -> Timeline | Timeline data is sorted and contains safe display fields. |
| Checkpoint -> Audit | Checkpoint refs are queryable from run details and timeline data. |
| Artifact/Relation -> UI | Artifact and relation refs link by ids and safe labels only. |

## What is deferred

- Market end-to-end publish/install flows.
- Scheduler recurring execution and recovery flows.
- Memory/feedback/recommendation pipelines.
- Self-learning and skill optimization loops.

## Related frontend/backend/shared modules

- [Chat and Run Console](../frontend/modules/chat_and_run_console.md)
- [Plan Control](../frontend/modules/plan_control.md)
- [Run Timeline and Audit](../frontend/modules/run_timeline_and_audit.md)
- [Run Kernel](../backend/modules/run_kernel.md)
- [Chat and Run API](../backend/modules/chat_and_run_api.md)
- [Planning and Coordination](../backend/modules/planning_and_coordination.md)
- [Audit Trace and Artifacts](../backend/modules/audit_trace_and_artifacts.md)
- [Run / Plan / Event contract](../shared_contracts/schemas/run_plan_event.md)

## Governance Boundary

- [Governance principles](../governance/principles.md)
- [Reference boundary](../governance/reference_boundary.md)
- [Core function requirements index](../roadmap/core_function_requirements.md)
