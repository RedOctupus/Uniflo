# 共享契约清单

> 本文保留第一轮 `P1-Core Platform` shared contracts 拆分任务，作为已完成 baseline 的参考入口。
>
> `007-p1-closeout-and-acceptance-hardening` 完成后，这里的未勾选 `P1` 条目不应再被直接理解为“P1 尚未完成”；当前后续重点已经转向 post-P1 的 skill 对象与资产对象收口。
>
> 当前 post-P1 的 shared contract 顺序应以 roadmap 文档为准：
>
> 1. skill creation framework contracts
> 2. first-level skill retrieval / acquisition contracts
> 3. second-level skill minimum assembly / execution contracts
> 4. second-level skill retrieval / acquisition contracts
> 5. asset lifecycle minimum contracts
> 6. market / scheduler contracts
> 7. orchestration / memory / recommendation contracts

当前状态：`SkillCreationRequest/Result/Failure` 已由 `008` 完成；`SkillAcquisitionRequest/Result/ExplanationStep` 已由 `009` 完成。下一步 shared contract 重点应进入 second-level skill minimum assembly / execution。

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
