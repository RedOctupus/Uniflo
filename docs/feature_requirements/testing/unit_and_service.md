# Unit and Service Testing

## Purpose

Define the P1 unit and service testing boundary for Run, Plan, Event/Audit, Checkpoint/Restore, and P1 Skill/Asset foundations.

## P1 Module Coverage

| Area | Frontend module | Backend module | Shared contract |
| ---- | --------------- | -------------- | --------------- |
| Run lifecycle | [Chat and Run Console](../frontend/modules/chat_and_run_console.md) | [Run Kernel](../backend/modules/run_kernel.md) | [Run](../shared_contracts/schemas/run_plan_event.md#run) |
| Chat/session API | [Chat and Run Console](../frontend/modules/chat_and_run_console.md) | [Chat and Run API](../backend/modules/chat_and_run_api.md) | [RunEvent](../shared_contracts/schemas/run_plan_event.md#runevent) |
| Plan control | [Plan Control](../frontend/modules/plan_control.md) | [Planning and Coordination](../backend/modules/planning_and_coordination.md) | [Plan](../shared_contracts/schemas/run_plan_event.md#plan) |
| Audit/timeline data | [Run Timeline and Audit](../frontend/modules/run_timeline_and_audit.md) | [Audit Trace and Artifacts](../backend/modules/audit_trace_and_artifacts.md) | [RunEvent](../shared_contracts/schemas/run_plan_event.md#runevent), [ArtifactRef](../shared_contracts/schemas/run_plan_event.md#artifactref), [AuditRelationRef](../shared_contracts/schemas/run_plan_event.md#auditrelationref) |
| Checkpoint/environment | [Run Timeline and Audit](../frontend/modules/run_timeline_and_audit.md) | [Run Kernel](../backend/modules/run_kernel.md) | [Checkpoint](../shared_contracts/schemas/run_plan_event.md#checkpoint), [RunEnvironment](../shared_contracts/schemas/run_plan_event.md#runenvironment) |

## What should be tested now

- Run creation, required fields, state transitions, stage transitions, terminal states, and illegal transition handling.
- Session/message persistence and ordered retrieval.
- Plan output shape, plan action validation, version handling, superseded status, and replan metadata.
- RunEvent append/query order and sequence conflict handling.
- Checkpoint reference creation and restore metadata handling.
- Environment, event payload, artifact ref, and relation ref privacy/redaction boundaries.
- P1 skill route/explanation/creation/quality-gate service boundaries where already exposed.

## Minimum Test Matrix

| Test target | Minimum assertion |
| ----------- | ----------------- |
| `Run` | Required identity, source, owner, state, and stage are present; terminal state is singular. |
| `Plan` | Plan actions reject missing or stale `plan_id` / `version` / `run_id`. |
| `RunEvent` | Events are deterministic by `seq`; sequence conflict is rejected or handled explicitly. |
| `Checkpoint` | Checkpoint refs include `run_id`, stage, status, and safe context reference. |
| `RunEnvironment` | No secrets, raw credentials, or unrestricted local paths are persisted. |
| `ArtifactRef` / `AuditRelationRef` | References use identifiers and safe labels, not raw private content. |

## What is deferred

- Market publish/install/governance tests.
- Scheduler production recovery tests.
- Memory, feedback, recommendation, and self-learning tests.
- Long-term asset analytics tests.

## Related frontend/backend/shared modules

- [Run Kernel](../backend/modules/run_kernel.md)
- [Chat and Run API](../backend/modules/chat_and_run_api.md)
- [Planning and Coordination](../backend/modules/planning_and_coordination.md)
- [Audit Trace and Artifacts](../backend/modules/audit_trace_and_artifacts.md)
- [Run / Plan / Event contract](../shared_contracts/schemas/run_plan_event.md)

## Governance Boundary

- [Governance principles](../governance/principles.md)
- [Reference boundary](../governance/reference_boundary.md)
- [Core function requirements index](../roadmap/core_function_requirements.md)
