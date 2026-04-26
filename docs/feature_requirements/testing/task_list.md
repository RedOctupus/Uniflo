# 测试清单

> 本文保留第一轮 `P1-Core Platform` 测试拆分任务，作为已完成 baseline 的参考入口。
>
> `007-p1-closeout-and-acceptance-hardening` 完成后，这里的未勾选 `P1` 条目不应再被直接理解为“P1 尚未完成”；当前后续测试重点应围绕 post-P1 的 skill 对象闭环逐步扩展。
>
> 当前 post-P1 的测试顺序应以 roadmap 文档为准：
>
> 1. 已完成：通用 skill creation framework + 最小创建样例
> 2. 已完成：一级 skill 检索与获取闭环
> 3. 已完成：二级 skill 最小组装 / 执行闭环
> 4. 已完成：skill lifecycle 模块边界和个人空间最小资产化
> 5. 已完成：二级 skill 自动编排创建保存
> 6. 已完成：`P2-6A` 自然语言主交互路由、本地二级 skill 检索、未命中回退 P2-5
> 7. 已完成：`P2-6B/C/D` 参数确认执行、执行后保存/调整、自然语言真实可用性收尾
> 8. 已完成：`P2-7` 二级 skill 触发执行
> 9. 已完成：`P2-8` 复杂多一级 skill 主链路 closeout
> 10. 已完成：`P2-9` 主链路可靠性收尾
> 11. 已完成：`P2-10` 远程 skill 安装与依赖执行收尾
> 12. 已完成：`P2-11` LLM-agent dialog 与 tool argument policy
> 13. 下一步：`P2-12` 二级数据流联动、`P2-13` first-level renderer skill，随后做 P2 final acceptance / closeout
> 14. P3：memory、recommendation、learning、更广 recovery
> 15. P4：identity、permission、Market

当前状态：`008` 已覆盖 creation framework；`009` 与 `014` 已覆盖一级 skill acquisition 和远程 usability hardening；`010` 已覆盖二级 skill 最小组装 / 执行；`013` 已覆盖个人空间最小资产化；`015` 已覆盖 P2-5 二级 skill 自动编排创建保存；`016`-`023` 已覆盖主交互路由、参数确认执行、保存/调整、触发执行、复杂多一级主链路 closeout 和主链路可靠性真实场景回归；`024` 已覆盖远程 skill 安装、identity matching、依赖确认/安装和执行验证；`025` 已覆盖 LLM-agent dialog 与 tool argument policy。下一步测试重点应进入 `P2-12` 二级数据流联动执行，之后覆盖 `P2-13` renderer skill 和 P2 final acceptance / closeout。

## P1 测试入口

- [Unit and Service Testing](./unit_and_service.md)
- [Integration Testing](./integration.md)
- [E2E Flows](./e2e_flows.md)
- Shared contract: [Run / Plan / Event](../shared_contracts/schemas/run_plan_event.md)

## Module: Unit and Service Testing

Testing doc: [unit_and_service.md](./unit_and_service.md)

- [ ] P1: Test Run creation, required fields, state/stage transitions, terminal states, and illegal transition handling; backend: [Run Kernel](../backend/modules/run_kernel.md); contract: [Run](../shared_contracts/schemas/run_plan_event.md#run).
- [ ] P1: Test message persistence, session ordering, and chat-run reference construction; backend: [Chat and Run API](../backend/modules/chat_and_run_api.md); contract: [RunEvent](../shared_contracts/schemas/run_plan_event.md#runevent).
- [ ] P1: Test Plan shape, plan action validation, version handling, and superseded/replanning status; backend: [Planning and Coordination](../backend/modules/planning_and_coordination.md); contract: [Plan](../shared_contracts/schemas/run_plan_event.md#plan).
- [ ] P1: Test event append/query ordering, checkpoint reference fields, artifact refs, and audit relation refs; backend: [Audit Trace and Artifacts](../backend/modules/audit_trace_and_artifacts.md); contract: [RunEvent](../shared_contracts/schemas/run_plan_event.md#runevent).
- [ ] P1: Test privacy/redaction boundaries for environment, event payload, artifact refs, and relation refs; contract: [Run / Plan / Event](../shared_contracts/schemas/run_plan_event.md).

## Module: Integration Testing

Testing doc: [integration.md](./integration.md)

- [ ] P1: Verify chat request creates or resumes session, persists message, creates/attaches run, and returns shared contract shapes; frontend: [Chat and Run Console](../frontend/modules/chat_and_run_console.md); backend: [Chat and Run API](../backend/modules/chat_and_run_api.md).
- [ ] P1: Verify plan generation and plan action APIs update run state/stage and emit plan events consistently; frontend: [Plan Control](../frontend/modules/plan_control.md); backend: [Planning and Coordination](../backend/modules/planning_and_coordination.md).
- [ ] P1: Verify timeline/audit query returns ordered events, checkpoints, artifacts, and relations in shared contract shapes; frontend: [Run Timeline and Audit](../frontend/modules/run_timeline_and_audit.md); backend: [Audit Trace and Artifacts](../backend/modules/audit_trace_and_artifacts.md).
- [ ] P1: Verify RunEnvironment metadata is bound and exposed without secrets; backend: [Run Kernel](../backend/modules/run_kernel.md); contract: [RunEnvironment](../shared_contracts/schemas/run_plan_event.md#runenvironment).

## Module: E2E Flows

Testing doc: [e2e_flows.md](./e2e_flows.md)

- [ ] P1: User submits a chat task, sees linked run state, and can refresh without losing messages or run reference.
- [ ] P1: User receives structured plan, approves or requests replan, and sees resulting run state update.
- [ ] P1: User opens run timeline and sees ordered events, checkpoint refs, artifact refs, and final state.
- [ ] P1: Failure path shows distinct request, stream, backend run, and missing audit states.
- [ ] P1: P1 skill reuse/creation path exposes source/explanation/audit signals when available, without requiring market or memory features.

## Deferred

- 完整 Scheduler recurring execution and recovery tests；`P2-7` 只覆盖二级 skill 最小触发执行。
- `P3` memory、feedback、recommendation、self-learning tests。
- `P4` identity、permission、Market publish/install/governance tests。
- Long-term asset analytics tests.
