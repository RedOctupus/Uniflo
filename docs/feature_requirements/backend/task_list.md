# 后端改造清单

> 本文保留第一轮 `P1-Core Platform` 后端拆分任务，作为已完成 baseline 的参考入口。
>
> `007-p1-closeout-and-acceptance-hardening` 完成后，这里的未勾选 `P1` 条目不应再被直接理解为“P1 尚未完成”；它们中有一部分已经由 `001`-`007` 的当前实现以不同切片方式收口，另一部分则属于 post-P1 扩展。
>
> 当前 post-P1 的后续顺序应以 roadmap 文档为准：
>
> 1. 通用 skill creation framework + 最小创建样例
> 2. 一级 skill 检索与获取闭环（local -> remote -> create）
> 3. 二级 skill 最小组装 / 执行闭环
> 4. 二级 skill 检索与获取闭环
> 5. 最小资产化
> 6. Market / Scheduler 最小扩展
> 7. 二级 skill 自动编排与长期学习

当前状态：`P2-1` 已由 `008` 完成，`P2-2` 已由 `009` 完成。下一切片应从 `P2-3` 二级 skill 最小组装 / 执行闭环开始。

## P1 模块入口

- [Run Kernel](./modules/run_kernel.md)
- [Chat and Run API](./modules/chat_and_run_api.md)
- [Planning and Coordination](./modules/planning_and_coordination.md)
- [Audit Trace and Artifacts](./modules/audit_trace_and_artifacts.md)
- Shared contract: [Run / Plan / Event](../shared_contracts/schemas/run_plan_event.md)
- Testing: [unit/service](../testing/unit_and_service.md), [integration](../testing/integration.md), [e2e flows](../testing/e2e_flows.md)

## Module: Run Kernel

Module doc: [run_kernel.md](./modules/run_kernel.md)

- [ ] P1: Ensure chat and P1 skill flows create or attach to `Run` with required identity, source, owner, state, and stage fields; contract: [Run](../shared_contracts/schemas/run_plan_event.md#run); tests: [unit/service](../testing/unit_and_service.md).
- [ ] P1: Validate `RunState` / `RunStage` transitions and reject or record illegal transitions deterministically; contract: [Run](../shared_contracts/schemas/run_plan_event.md#run); tests: [unit/service](../testing/unit_and_service.md).
- [ ] P1: Emit ordered `RunEvent` records for run creation, state changes, stage changes, checkpoints, failure, and completion; contract: [RunEvent](../shared_contracts/schemas/run_plan_event.md#runevent); tests: [integration](../testing/integration.md).
- [ ] P1: Bind `RunEnvironment` metadata before execution-dependent work starts while excluding secrets and raw credentials; contract: [RunEnvironment](../shared_contracts/schemas/run_plan_event.md#runenvironment); tests: [unit/service](../testing/unit_and_service.md).
- [ ] P1: Create checkpoint references at stage boundaries and expose them by `run_id`; contract: [Checkpoint](../shared_contracts/schemas/run_plan_event.md#checkpoint); tests: [integration](../testing/integration.md).

## Module: Chat and Run API

Module doc: [chat_and_run_api.md](./modules/chat_and_run_api.md)

- [ ] P1: Persist user messages with session identity and ordering before planning or execution continues; contract: [RunEvent](../shared_contracts/schemas/run_plan_event.md#runevent); tests: [unit/service](../testing/unit_and_service.md).
- [ ] P1: Return `RunReference` with `run_id`, state, and stage when creating or continuing a chat task; contract: [Run](../shared_contracts/schemas/run_plan_event.md#run); tests: [integration](../testing/integration.md).
- [ ] P1: Provide session reload API with ordered messages and run references without requiring frontend event reconstruction; contract: [Run](../shared_contracts/schemas/run_plan_event.md#run); tests: [integration](../testing/integration.md).
- [ ] P1: Expose stream or event-polling responses using `RunEvent`-compatible shapes and deterministic failure states; contract: [RunEvent](../shared_contracts/schemas/run_plan_event.md#runevent); tests: [e2e flows](../testing/e2e_flows.md).

## Module: Planning and Coordination

Module doc: [planning_and_coordination.md](./modules/planning_and_coordination.md)

- [ ] P1: Return structured `Plan` data before execution when plan control is required; contract: [Plan](../shared_contracts/schemas/run_plan_event.md#plan); tests: [unit/service](../testing/unit_and_service.md).
- [ ] P1: Represent missing information through structured plan/intake state instead of prose-only assistant output; contract: [Plan](../shared_contracts/schemas/run_plan_event.md#plan); tests: [integration](../testing/integration.md).
- [ ] P1: Validate approve, reject, edit, and replan requests with `plan_id`, `version`, `run_id`, and allowed next action; contract: [Plan](../shared_contracts/schemas/run_plan_event.md#plan); tests: [unit/service](../testing/unit_and_service.md).
- [ ] P1: Emit auditable events for plan creation, plan action request, approval, rejection, and replanning; contract: [RunEvent](../shared_contracts/schemas/run_plan_event.md#runevent); tests: [integration](../testing/integration.md).
- [ ] P1: Preserve previous plan version, reason, and superseded status during replanning; contract: [Plan](../shared_contracts/schemas/run_plan_event.md#plan); tests: [unit/service](../testing/unit_and_service.md).

## Module: Audit Trace and Artifacts

Module doc: [audit_trace_and_artifacts.md](./modules/audit_trace_and_artifacts.md)

- [ ] P1: Append or reject events deterministically when sequence conflicts occur; contract: [RunEvent](../shared_contracts/schemas/run_plan_event.md#runevent); tests: [unit/service](../testing/unit_and_service.md).
- [ ] P1: Query events by `run_id` in deterministic `seq` order with bounded result behavior; contract: [RunEvent](../shared_contracts/schemas/run_plan_event.md#runevent); tests: [integration](../testing/integration.md).
- [ ] P1: Expose run details with state, stage, checkpoint refs, artifact refs, and relation refs; contract: [Run](../shared_contracts/schemas/run_plan_event.md#run), [ArtifactRef](../shared_contracts/schemas/run_plan_event.md#artifactref), [AuditRelationRef](../shared_contracts/schemas/run_plan_event.md#auditrelationref); tests: [integration](../testing/integration.md).
- [ ] P1: Ensure artifact references do not expose raw private content or local paths as the only identifier; contract: [ArtifactRef](../shared_contracts/schemas/run_plan_event.md#artifactref); tests: [unit/service](../testing/unit_and_service.md).
- [ ] P1: Represent missing, redacted, deleted, or partial audit data explicitly; contract: [RunEvent](../shared_contracts/schemas/run_plan_event.md#runevent); tests: [e2e flows](../testing/e2e_flows.md).

## Deferred

- Market publish/install/governance services.
- Scheduler recurring job execution and recovery policy.
- Memory, feedback, recommendation, and self-learning services.
- Full asset lifecycle management beyond P1 skill/run/artifact references.
