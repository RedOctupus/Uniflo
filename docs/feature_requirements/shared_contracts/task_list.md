# 共享契约清单

> 本文保留第一轮 `P1-Core Platform` shared contracts 拆分任务，作为已完成 baseline 的参考入口。
>
> `007-p1-closeout-and-acceptance-hardening` 完成后，这里的未勾选 `P1` 条目不应再被直接理解为“P1 尚未完成”；当前后续重点已经转向 post-P1 的 skill 对象与资产对象收口。
>
> 当前 post-P1 的 shared contract 顺序应以 roadmap 文档为准：
>
> 1. 已完成：skill creation framework contracts
> 2. 已完成：first-level skill retrieval / acquisition contracts
> 3. 已完成：second-level skill minimum assembly / execution contracts
> 4. 已完成：personal space minimum asset contracts
> 5. 已完成：second-level automatic composition / save contracts
> 6. 已完成：P2-6A main interaction routing / local second-level retrieval / confirmation gate contracts
> 7. 已完成：P2-6B/C/D parameter confirmation / execution / save-or-adjust / natural provider contracts
> 8. 已完成：second-level trigger execution contracts
> 9. 已完成：P2-8 complex multi-skill mainline closeout contracts
> 10. 已完成：P2-9 mainline reliability contracts
> 11. 已完成：P2-10 remote install/dependency contracts
> 12. 已完成：P2-11 LLM-agent dialog/tool argument policy contracts
> 13. 下一步：P2-12 second-level dataflow contracts、P2-13 renderer skill contracts，随后做 P2 final acceptance / closeout
> 14. P3：memory / recommendation / learning contracts
> 15. P4：identity / permission / market contracts

当前状态：`008` 已完成 creation contracts，`009` 已完成 acquisition contracts，`010` 已完成 second-level minimum assembly / execution contracts，`013` 已完成 personal space minimum asset contracts，`015` 已完成 second-level automatic composition / save contracts，`016`-`023` 已完成主交互、保存/调整、触发执行、复杂多一级 closeout 和 mainline reliability contracts，`024` 已完成 remote install/dependency contracts，`025` 已完成 LLM-agent dialog/tool argument policy contracts。下一步 shared contract 重点应进入 `P2-12` second-level dataflow contracts，之后进入 `P2-13` renderer skill contracts；P2 final acceptance / closeout 原则上不新增契约，除非验收发现 blocker。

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

- `P2-7` 之外的完整 Scheduler job、recurring run、长期 recovery policy。
- `P3` conversation memory、global cross-conversation memory、memory pack、feedback、recommendation、self-learning update。
- `P4` identity、permission、Market item、publish request、install request、review state、trust marker。
