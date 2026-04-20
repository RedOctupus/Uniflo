# E2E Flows

## Purpose

Define the minimum P1 end-to-end flows that prove the platform foundation works from user action through frontend state, backend run lifecycle, shared contracts, and audit visibility.

## P1 Module Coverage

| E2E flow | Frontend modules | Backend modules | Shared contract |
| -------- | ---------------- | --------------- | --------------- |
| Chat task with run state | [Chat and Run Console](../frontend/modules/chat_and_run_console.md) | [Chat and Run API](../backend/modules/chat_and_run_api.md), [Run Kernel](../backend/modules/run_kernel.md) | [Run](../shared_contracts/schemas/run_plan_event.md#run), [RunEvent](../shared_contracts/schemas/run_plan_event.md#runevent) |
| Plan confirmation | [Plan Control](../frontend/modules/plan_control.md) | [Planning and Coordination](../backend/modules/planning_and_coordination.md), [Run Kernel](../backend/modules/run_kernel.md) | [Plan](../shared_contracts/schemas/run_plan_event.md#plan) |
| Timeline and audit visibility | [Run Timeline and Audit](../frontend/modules/run_timeline_and_audit.md) | [Audit Trace and Artifacts](../backend/modules/audit_trace_and_artifacts.md) | [RunEvent](../shared_contracts/schemas/run_plan_event.md#runevent), [ArtifactRef](../shared_contracts/schemas/run_plan_event.md#artifactref), [AuditRelationRef](../shared_contracts/schemas/run_plan_event.md#auditrelationref) |

## What should be tested now

- User submits a chat task, receives a linked run, and can see progress or result state.
- User sees a structured plan and can confirm or request a controlled change.
- Run timeline shows ordered events and final state after execution.
- Refresh/reopen preserves session messages and run references.
- Failure path shows distinct request, stream, backend run, and missing audit states.
- P1 skill reuse or creation path produces visible source/explanation/audit signals when available.

## Minimum Test Matrix

| Scenario | Minimum acceptance |
| -------- | ------------------ |
| Happy path chat run | Submit task -> run created -> plan/result/progress visible -> final state shown. |
| Plan control path | Plan visible -> user approves or replans -> backend state/event update appears. |
| Recovery visibility path | Interrupted or failed run shows persisted messages, run state, and available checkpoint/audit refs. |
| Audit path | Timeline shows ordered events, artifact refs, relation refs, and safe unavailable states. |
| P1 skill path | Skill reuse/creation emits explainable source or relation signals without requiring market/memory features. |

## What is deferred

- Complete market lifecycle e2e.
- Scheduler recurring job e2e.
- Memory-driven personalization e2e.
- Feedback, recommendation, and self-learning e2e.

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
