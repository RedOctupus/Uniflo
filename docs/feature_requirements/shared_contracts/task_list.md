# 共享契约清单

> 本文是 shared contracts 并行开发入口。当前只组织 `P1-Core Platform` 任务；Market、Scheduler、Memory、Feedback、Recommendation 和 self-learning schema 继续作为 roadmap / deferred。

## P1 Schema 入口

- [Run / Plan / Event Shared Contract](./schemas/run_plan_event.md)
- Frontend modules: [chat](../frontend/modules/chat_and_run_console.md), [plan](../frontend/modules/plan_control.md), [timeline](../frontend/modules/run_timeline_and_audit.md)
- Backend modules: [run kernel](../backend/modules/run_kernel.md), [chat API](../backend/modules/chat_and_run_api.md), [planning](../backend/modules/planning_and_coordination.md), [audit](../backend/modules/audit_trace_and_artifacts.md)
- Testing: [unit/service](../testing/unit_and_service.md), [integration](../testing/integration.md), [e2e flows](../testing/e2e_flows.md)

## Module: Run / Plan / Event Shared Contract

Schema doc: [run_plan_event.md](./schemas/run_plan_event.md)

- [ ] P1: Stabilize `Run` required fields, `RunState`, `RunStage`, and source/target enums; consumers: frontend chat/timeline, backend run kernel/chat API; tests: [unit/service](../testing/unit_and_service.md).
- [ ] P1: Stabilize `Plan`, `PlanStep`, `PlanStatus`, `PlanStepStatus`, and `PlanAction`; consumers: frontend plan control, backend planning; tests: [integration](../testing/integration.md).
- [ ] P1: Stabilize `RunEvent` ordering, event types, visibility, and payload redaction boundary; consumers: frontend chat/timeline, backend audit; tests: [integration](../testing/integration.md).
- [ ] P1: Stabilize `Checkpoint` minimum reference fields and status semantics; consumers: frontend timeline, backend run/audit; tests: [unit/service](../testing/unit_and_service.md).
- [ ] P1: Stabilize `RunEnvironment` reference fields without secrets, raw credentials, or unrestricted local paths; consumers: backend run kernel/audit, frontend timeline; tests: [unit/service](../testing/unit_and_service.md).
- [ ] P1: Stabilize `ArtifactRef` and `AuditRelationRef` as safe references rather than embedded private payloads; consumers: frontend timeline, backend audit; tests: [integration](../testing/integration.md).
- [ ] P1: Document deletion, redaction, and shareability expectations for all P1 contract objects; governance: [principles](../governance/principles.md), [reference boundary](../governance/reference_boundary.md); tests: [e2e flows](../testing/e2e_flows.md).

## Deferred

- Market item, publish request, install request, review state, trust marker.
- Scheduler job, recurring run, recovery policy.
- User memory, asset memory, memory pack, feedback, recommendation, self-learning update.
