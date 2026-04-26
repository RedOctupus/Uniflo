# 后端改造清单

> 本文保留第一轮 `P1-Core Platform` 后端拆分任务，作为已完成 baseline 的参考入口。
>
> `007-p1-closeout-and-acceptance-hardening` 完成后，这里的未勾选 `P1` 条目不应再被直接理解为“P1 尚未完成”；它们中有一部分已经由 `001`-`007` 的当前实现以不同切片方式收口，另一部分则属于 post-P1 扩展。
>
> 当前 post-P1 的后续顺序应以 roadmap 文档为准：
>
> 1. 已完成：通用 skill creation framework + 最小创建样例
> 2. 已完成：一级 skill 检索与获取闭环（local -> remote -> create）
> 3. 已完成：二级 skill 最小组装 / 执行闭环
> 4. 已完成：skill lifecycle 模块边界调整
> 5. 已完成：最小资产化 / 个人空间
> 6. 已完成：二级 skill 自动编排创建保存
> 7. 已完成：`P2-6A` 自然语言主交互路由、本地二级 skill 检索、未命中回退 P2-5
> 8. 已完成：`P2-6B/C/D` 参数确认执行、执行后保存/调整、自然语言真实可用性收尾
> 9. 已完成：`P2-7` 二级 skill 触发执行
> 10. 已完成：`P2-8` 复杂多一级 skill 主链路 closeout
> 11. 已完成：`P2-9` 主链路可靠性收尾
> 12. 已完成：`P2-10` 远程 skill 安装与依赖执行收尾
> 13. 已完成：`P2-11` LLM-agent dialog 与 tool argument policy
> 14. 下一步：`P2-12` 二级数据流联动、`P2-13` first-level renderer skill，随后做 P2 final acceptance / closeout
> 15. P3：memory / recommendation / learning / 更广 recovery
> 16. P4：用户登录 / 身份 / 权限 / Market

当前状态：`P2-1` 到 `P2-11` 已完成。下一切片应进入 `P2-12` 二级数据流联动执行；之后按 `P2-13` renderer skill 和 P2 final acceptance / closeout 收口。P2-11 已将 dialog intent、tool argument、skill input 和 provider config mapping 收敛到统一 policy，并保留规则作为安全护栏、schema 校验、降级和审计证据。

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

- `P2-7` 之外的完整 Scheduler 平台和长期 recovery policy。
- `P3` memory baseline/routing、feedback、recommendation、self-learning services。
- `P4` user login、identity、permission、Market publish/install/governance services。
- Personal space 的完整历史视图、依赖展示和资产分析。
