# P1 Closeout And Acceptance

## Purpose

本文是 `007-p1-closeout-and-acceptance-hardening` 的正式收尾文档，用于说明：

- `001`-`006` 各自完成了什么
- 当前仓库已经具备哪些 P1 主链能力
- 本次 closeout 使用了哪些自动化验证与真实场景验证
- 哪些问题被明确归类为 follow-up
- 为什么当前可以宣告 P1 已完成

本文是当前主文档树中的权威 closeout 记录。执行层面的具体命令与复现实验步骤以 [specs/007-p1-closeout-and-acceptance-hardening/quickstart.md](../../specs/007-p1-closeout-and-acceptance-hardening/quickstart.md) 为准。

## P1 Complete Now

### `001`-`006` Delivered

| Slice | Delivered capability |
| --- | --- |
| `001-run-plan-event-backend-loop` | 建立最小 `Run -> Plan -> Event` 后端主链、run 状态查询、plan 控制、事件与审计基础。 |
| `002-real-model-backed-planner` | 把 planner 从最小规则输出推进到真实模型优先、规则 fallback 保底的结构化 planner。 |
| `003-approved-plan-execution-bridge` | 让 approved plan 进入统一 run-owned execution bridge，而不是停留在确认后的挂起边界。 |
| `004-skill-selection-and-run-binding` | 在 approve 前自动完成单一 skill 选择与 `run.second_level_skill_id` 绑定，消除人工预绑定依赖。 |
| `005-skill-capability-driven-routing` | 把 skill routing 主路径切到 capability metadata 驱动，保留兼容层但移除主路径平台偏置。 |
| `006-checkpoint-minimum-and-recovery-boundary` | 为当前主链补齐最小 checkpoint 查询能力和单一受控 recovery 动作，并复用同一 execution bridge。 |

### P1 Guarantees Now

当前仓库已能在同一条 run-owned 主链上完成以下 P1 闭环：

1. 以 `Run` 为主对象创建任务并生成结构化 plan。
2. 使用真实 planner 优先、规则 fallback 保底的 planning 语义。
3. 在确认前自动完成单一 skill 选择与 run 绑定。
4. 在 approve 后通过既有 execution bridge 执行，而不是走第二套执行主线。
5. 通过 status / plan / events / audit 查询当前 run 的主链状态。
6. 为该主链记录最小 checkpoint，并在受控边界上执行 recover。
7. 保持 timeline / audit / privacy 的 bounded 输出，不暴露 prompt、secret、raw provider payload 或内部运行时私有上下文。

### Accepted P1 Boundary

本次 closeout 所宣告的 P1 完成，指的是当前已经落地并被验证的主链：

`create -> plan -> auto skill select/bind -> approve -> execute -> checkpoint query -> recover`

它不意味着以下更大范围也已经完成：

- chat / session / run 的完全统一
- 多 skill 自动编排
- scheduler / background recovery
- memory / recommendation / self-learning
- frontend 大改或完整前端时间线体验

## Acceptance Evidence

### Automated Regression Gate

本次 P1 closeout 的固定回归集合以 [specs/007-p1-closeout-and-acceptance-hardening/quickstart.md](../../specs/007-p1-closeout-and-acceptance-hardening/quickstart.md) 为准，覆盖：

- planner
- auto skill selection / binding
- approve / reject / replan
- execution bridge
- timeline / audit / privacy
- checkpoint / recovery

最终执行结果：

- 首轮全量回归发现 1 个 blocker：`tests/service/test_run_plan_e2e_api.py` 仍按旧语义断言 approve 后停在 `running / execute`
- 当前主链的已接受终态是 `completed / complete`，因此将该测试更新为匹配现行 P1 合约，并补充 `run.completed` 断言
- 修正后先单测回归 `2 passed in 1.71s`
- 再跑完整 closeout gate，结果为 `135 passed in 1549.75s (0:25:49)`

这次 blocker 属于验收硬化中的最小回归修正，不涉及新增主功能或第二套执行路径。

### Real-Scene Validation

本次 closeout 的真实验证也以 `007` quickstart 为准，要求验证：

- real planner 不异常 fallback
- create -> plan -> auto bind -> approve -> execute 主链可用
- `skills/default/meituan-travel` 真实命中
- checkpoint 可查询
- recover 可用且复用同一 execution bridge

最终实际观察结果：

- 使用真实 planner 创建 run，观察到 `planner_mode=llm`，未出现异常 fallback
- `create -> plan` 后自动命中并绑定 `skills/default/meituan-travel`
- approve 后通过现有 execution bridge 直接完成执行，run 到达 `completed / complete`
- events / audit 中可见 `plan.created`、`skill.selection_succeeded`、`run.skill_bound`、`plan.approved`、`execution.started`、`execution.step_completed`、`artifact.created`、`run.completed`
- audit 中可查询 `approval_boundary`、`execution_boundary`、`completion_boundary`
- 使用受控故障场景验证 recovery：先清空 skill binding 触发失败，再从最新可恢复 `approval_boundary` 执行 recover，随后 run 重新进入同一 execution bridge 并完成
- recovery 后 events 中可见 `checkpoint.recovery_requested` 与 `checkpoint.recovered`，且最终仍回到 `run.completed`

这说明 P1 所要求的真实主链闭环已经在仓库当前实现上被实际复核通过。

## Accepted Residual Follow-ups

以下问题已被明确接受为 post-P1 follow-up，不阻断本次 P1 closeout：

- skill routing fairness 的进一步治理
- legacy capability manifest 的仓库级迁移
- routing residual hardcoding 的后续去硬编码
- checkpoint recovery lifecycle 的进一步扩展和 supersession 策略收敛

这些问题的权威入口见 [docs/architecture/followups/README.md](./followups/README.md)。

## Explicitly Not Part Of P1

以下内容不属于本次 P1 完成声明：

- Market 完整治理、发布、可信标记与第三方依赖治理闭环
- Scheduler 的生产级触发、运行历史和失败恢复
- User Memory / Asset Memory / Recommendation / Feedback 闭环
- 多角色协作协议、Coordinator/SubAgent 正式化
- chat、market、scheduler 等所有入口完全统一到同一 run 产品面
- 大范围 frontend 交互重构

## Why P1 Can Be Declared Complete

P1 现在可以宣告完成，是因为：

1. `001`-`006` 已经把最小可用的 run-plan-execute mainline 实际落到代码、API、CLI、audit 和测试中。
2. `007` 把这条主链的 status、roadmap、acceptance 和 follow-up 边界写成了仓库级明确事实，而不是继续停留在口头状态。
3. P1 所需的自动化回归和真实场景验证都被固定成了可重复执行的 acceptance runbook。
4. 任何在 closeout 中新发现的 broader issue 都会通过 follow-up 文档继续管理，而不是混入 P1 已完成范围。

基于以上事实，当前可以明确宣告：P1 已完成，后续工作进入 follow-up / P2+ 管理，而不再阻断 `001`-`006` 主链的验收结论。
