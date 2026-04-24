# 跨模块核心功能需求索引

本文档用于给出当前三层优先级、跨模块能力域、P1 已完成边界，以及 post-P1 的实现顺序索引。

它不再充当唯一开发入口。具体开发应分别进入：

- [前端任务入口](../frontend/README.md)
- [后端任务入口](../backend/README.md)
- [共享契约入口](../shared_contracts/README.md)
- [测试入口](../testing/README.md)

## 当前三层优先级

- `P1`：run-owned 主链已经完成并在 [P1 Closeout And Acceptance](../../architecture/p1_closeout_and_acceptance.md) 中正式收口。
- `P2`：围绕 skill 建立“创建、检索、获取、组装、执行、保存”的稳定复用闭环。
- `P3`：在 P2 skill 对象稳定后，再进入自动编排、长期运行、记忆、推荐和学习闭环。

## P1 已完成边界

`007` 完成后，P1 的 accepted mainline 是：

`create -> plan -> auto skill select/bind -> approve -> execute -> checkpoint query -> recover`

P1 已保证：

- 统一以 `Run` 作为执行主对象
- 真实 planner 可生成 plan
- approve 后可进入真实 execution bridge
- 单 skill 自动选择与绑定可工作
- capability-driven routing baseline 已建立
- event / audit / artifact / relation 可查询
- 最小 checkpoint / recover 已接入主链

P1 不包含：

- Chat / Session / Run 的完全统一
- 一级 / 二级 skill 的完整平台化对象体系
- 完整 Market / Scheduler
- 二级 skill 自动编排
- memory / feedback / recommendation / learning

## 当前能力域拆分

| 能力域 | 当前事实边界 | 说明 |
| --- | --- | --- |
| Run Mainline | `P1` 已完成 | 以 run 为主对象的 create/plan/approve/execute/checkpoint/recover 主链已经成立。 |
| Skill Routing Baseline | `P1` 已完成 | 单 skill 自动选择、capability-driven routing、最小解释与审计已在运行时成立。 |
| Skill Reuse And Supply | `P2` 主线 | 需要补齐 skill 创建底座、一级 skill 获取闭环、二级 skill 组装、最小资产化、Market/Scheduler 基础与完整二级 skill 检索。 |
| Platform Expansion | `P2` 后段 | Market / Scheduler 进入最小平台扩展，但不应先于 skill 复用闭环。 |
| Orchestration And Intelligence | `P3` | 二级 skill 自动编排、更广恢复策略、memory、recommendation、learning。 |

## P2 的正确顺序

P2 不应再被理解为“先资产化”或“先做大市场扩展”。当前应按下面顺序推进：

1. **通用 Skill Creation Framework + 最小创建样例**
   - skill schema / manifest
   - 目录与元数据生成
   - 注册入库
   - 最小校验
   - 最小执行验证
   - 一个最小一级 skill 创建穿透样例
2. **一级 Skill 检索与获取闭环**
   - 先检索本地已有一级 skill
   - 本地没有，再检索远程一级 skill
   - 远程命中则下载安装
   - 远程也没有，再触发一级 skill 创建
   - 输出命中 / 未命中 / 下载 / 创建原因解释
   - 当前状态：`009` 已完成正式 service/public API/runtime tool 合同与 deterministic fake remote 验证
3. **二级 Skill 最小组装 / 执行闭环**
   - 将已有一级 skill 组装为最小可执行的二级 skill
   - 建立最小输入输出契约、执行入口、source run / artifact / audit 关联
4. **最小资产化 / 个人空间**
   - 只有当二级 skill 已具备明确可复用语义时，保存才有意义
   - 当前状态：`013` 进入本地个人空间最小资产化，保存的是 P2-3 `second_level_skill_id` 引用，不是 run 结果
5. **Market / Scheduler 最小扩展**
   - 作为 P2 后段平台扩展，而不是前段前置条件
6. **完整二级 Skill 检索与获取闭环**
   - 用户需求先尝试直接命中二级 skill
   - 未命中时再回退到一级 skill 检索与获取闭环
   - 使用一级 skill 组装二级 skill 完成任务
   - 任务完成后再询问是否保存
   - 该链路必须等待本地资产池和 Market 能力具备后再做，避免只做本地一半检索

## P3 的正确顺序

P3 在 P2 skill 对象稳定后，再进入更复杂的自动化与智能化：

- 二级 skill 自动编排
- 多 skill pipeline / 依赖图 / 中间产物传递
- 自动重试 / 替换 / 回退
- 更广 checkpoint / recovery lifecycle
- memory / feedback / recommendation
- 学习与持续优化

## 跨模块映射

| 主题 | backend | frontend | shared contracts | testing | 优先级 |
| --- | --- | --- | --- | --- | --- |
| P1 Mainline | `run_kernel` / `chat_and_run_api` / `planning_and_coordination` / `audit_trace_and_artifacts` | `chat_and_run_console` / `plan_control` / `run_timeline_and_audit` | `run_plan_event` | P1 mainline regression | `P1-complete` |
| Skill Creation Framework | skill creator / registry / validation 基础 | 最小创建样例入口 | skill creation contracts | framework + sample tests | `P2-1-complete` |
| First-level Skill Retrieval And Acquisition | local/remote retrieval, install, create fallback | 检索/下载/创建解释入口 | retrieval / acquisition contracts | retrieval/acquisition tests | `P2-2-complete` |
| Second-level Skill Minimum Assembly | second-level assembly / execution entry | 组装与执行交互面 | second-level assembly contracts | assembly/execution tests | `P2-3-complete` |
| Asset Lifecycle Minimum | `modules/personal_space` save/list/detail/update/disable/delete/execute | 个人空间与最小保存复用面 | personal-space contracts | asset lifecycle tests | `P2-4-active` |
| Market / Scheduler Minimum | market / scheduler minimal services | market / scheduler UI | market / scheduler contracts | market / scheduler tests | `P2-5` |
| Second-level Skill Retrieval | second-level retrieval / fallback to first-level chain | 需求先命中二级 skill 的交互面 | second-level retrieval contracts | second-level retrieval tests | `P2-6` |
| Orchestration / Memory / Recommendation | orchestration / memory / learning | orchestration / recommendation UI | orchestration / memory contracts | orchestration / learning tests | `P3` |

## 当前开发判断

对当前仓库，最重要的事实边界是：

- 不应再把未完成的 skill 平台化目标误算成 `P1` 未完成
- `P2` 不应直接跳到二级 skill 自动编排，也不应做只有本地半链路的二级检索
- `P2` 应围绕“先 creation framework，再一级 retrieval/acquisition，再二级 assembly，再 assetization，再 Market/Scheduler 基础，最后完整二级 retrieval/acquisition”的闭环推进
- `P3` 才负责真正的自动编排与智能演化

## Follow-up 关系

post-P1 的已知 follow-up 仍应留在 [docs/architecture/followups/README.md](../../architecture/followups/README.md) 管理，包括但不限于：

- routing fairness / residual hardcoding 清理
- legacy capability manifest 迁移
- checkpoint recovery lifecycle 扩展

这些 follow-up 不应反向改写当前 P1 完成声明，也不应在 P2 第一刀中被顺手扩大成大重构。
