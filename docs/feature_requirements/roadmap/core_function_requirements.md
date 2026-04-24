# 跨模块核心功能需求索引

本文档用于给出当前优先级、跨模块能力域、P1 已完成边界，以及 post-P1 的实现顺序索引。

它不再充当唯一开发入口。具体开发应分别进入：

- [前端任务入口](../frontend/README.md)
- [后端任务入口](../backend/README.md)
- [共享契约入口](../shared_contracts/README.md)
- [测试入口](../testing/README.md)

## 当前优先级

- `P1`：run-owned 主链已经完成并在 [P1 Closeout And Acceptance](../../architecture/p1_closeout_and_acceptance.md) 中正式收口。
- `P2`：已完成二级 skill 自动编排创建保存；后续继续完善触发执行、本地检索复用。
- `P3`：在核心二级 skill 闭环稳定后，进入 memory、recommendation、learning、更广 checkpoint/recovery 等智能化与长期运行能力。
- `P4`：在用户登录、身份、权限具备后，再做 Market 发布、安装、治理和远程分发。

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
- 二级 skill 自动编排创建保存
- 定时或条件触发执行
- memory / feedback / recommendation / learning
- 用户登录、Market 发布与治理

## 已完成的 P2 基础

| 切片 | 状态 | 当前事实 |
| --- | --- | --- |
| `P2-1` Skill Creation Framework | `complete` | `008` 已提供 controlled creation framework、最小创建样例、注册、eligibility 和最小执行验证。 |
| `P2-2` First-level Skill Acquisition | `complete` | `009` 已提供本地检索、远程检索/确认安装、创建 fallback、解释链路。`014` 已加固真实远程 skill usability verification，避免 false `remote_install`。 |
| `P2-3` Second-level Minimum Assembly / Execution | `complete` | `010` 已提供正式二级 skill definition、显式一级 refs 组装、本地持久化、执行、artifact/audit 关联。 |
| `P2-4A` Skill Lifecycle Boundary | `complete` | `012` 已将 skill lifecycle 从 `data_ingest` 拆到 `modules/skill_lifecycle`。 |
| `P2-4` Personal Space Minimum Assetization | `complete` | `013` 已提供 `modules/personal_space`，可保存、list/detail/update/disable/delete/execute 二级 skill 个人资产。 |
| `P2-5` Second-level Automatic Composition And Save | `complete` | `015` 已提供从自然语言需求自动生成、执行验证并保存二级 skill 的最小闭环。 |

## 当前能力域拆分

| 能力域 | 当前事实边界 | 说明 |
| --- | --- | --- |
| Run Mainline | `P1` 已完成 | 以 run 为主对象的 create/plan/approve/execute/checkpoint/recover 主链已经成立。 |
| Skill Supply | `P2` 已完成基础 | 一级 skill creation / acquisition / remote verification 已形成可复用供给链。 |
| Second-level Skill Object | `P2` 已完成基础 | 二级 skill 已是可持久化、可加载、可执行的对象，不是一次 run 结果。 |
| Personal Space | `P2` 已完成基础 | 本地用户个人空间可保存和复用二级 skill asset。 |
| Core Automation | `P2` 已完成自动创建保存 | 触发执行、本地检索复用仍是后续 Uniflo 核心能力。 |
| Intelligence | `P3` | memory、recommendation、learning、feedback、更广 recovery。 |
| Identity / Market | `P4` | 登录、权限、发布、安装、治理、远程分发；没有身份系统前不做 Market 主线。 |

## P2 剩余正确顺序

### 1. `P2-5` 二级 Skill 自动编排创建保存 - 已完成

目标：让 Uniflo 能从自然语言需求自动生成可复用二级 skill，并保存为可复用对象。

`015` 已完成：

- 根据用户自然语言需求自动拆解任务。
- 自动选择或获取所需一级 skill。
- 自动生成二级 skill definition。
- 自动建立显式 step、输入输出映射、失败策略和最小执行验证。
- 执行成功后保存到个人空间，或给出明确保存决策。
- 支持通过生成的二级 skill 和个人空间资产立即执行验证。

边界：

- 不做 Market。
- 不做用户登录。
- 不做 recommendation / learning。
- 不把自动编排扩成自学习系统。

### 2. `P2-6` 二级 Skill 触发执行

目标：让已保存的二级 skill 能被定时或特定条件触发执行。

必须包含：

- 为个人空间中的二级 skill 创建最小触发任务。
- 支持定时触发和最小条件触发。
- 支持启用、暂停、删除触发任务。
- 触发后进入现有二级 skill execution path。
- 记录最小运行历史、失败原因和关联 run / artifact。

边界：

- 不做完整 Scheduler 平台。
- 不做 Market。
- 不做长期自动恢复策略。
- 不做 recommendation / learning 驱动的主动触发。

### 3. `P2-7` 本地二级 Skill 检索与复用

目标：用户提出需求时，先查本地是否已有二级 skill 能满足需求；没有则进入 `P2-5` 自动创建。

必须包含：

- 检索个人空间二级 skill asset。
- 检索本地二级 skill definition 的 `name / description / user_goal / intent / tags / capability summary`。
- 输出候选匹配解释。
- 命中时执行已存在二级 skill。
- 未命中时直接进入自动编排创建。

边界：

- 不引入 memory 作为检索前置。
- 不做 Market 检索。
- 不做推荐排序或学习。

## P3 正确顺序

### 1. `P3-1` Memory Baseline

目标：建立对话内和跨对话的基础记忆，但不做学习。

必须包含：

- Conversation memory：单个对话摘要、当前目标、已确认参数、已确认事实、使用过的 skill / 二级 skill、执行结果摘要、用户反馈。
- Global cross-conversation memory：跨对话的历史任务摘要、常用参数、常用二级 skill、重要事实、用户明确要求保留的信息、历史成功/失败记录。
- Memory extraction：从对话、run、执行结果中抽取结构化记忆。
- Memory retrieval：按当前需求召回相关记忆。
- Memory injection：把召回记忆注入 planning / acquisition / second-level skill reuse。
- 用户可显式保存、删除、禁用 memory。

边界：

- 不做推荐。
- 不做学习排序。
- 不自动改写用户偏好。

### 2. `P3-2` Memory Routing

目标：根据当前需求决定是否使用历史对话、历史参数或历史二级 skill。

必须包含：

- 通过 memory 找历史对话和历史参数。
- 通过 memory 辅助补参数。
- 通过 memory 辅助解释为什么复用某个二级 skill。
- 在本地二级 skill 检索、自动创建、询问用户之间做路由。

### 3. `P3-3` Recommendation

目标：基于已有对象和 memory 主动推荐，但不训练模型。

必须包含：

- 推荐已有本地二级 skill。
- 推荐保存当前成功组合。
- 推荐常用参数。
- 推荐触发任务。
- 推荐替换低质量 skill。

### 4. `P3-4` Learning

目标：根据反馈和执行结果调整未来行为。

必须包含：

- 根据用户反馈调整排序。
- 根据失败率降低 skill 权重。
- 根据成功率提升组合优先级。
- 根据用户偏好调整默认行为。
- 记录 provider / skill 质量趋势。

### 5. `P3-5` 更广 Checkpoint / Recovery

目标：把恢复能力从 P1 最小 run boundary 扩展到自动编排、二级 skill step、触发任务和远程 skill 替换。

必须包含：

- 二级 skill step-level checkpoint。
- 自动编排过程恢复。
- 触发任务失败恢复。
- remote skill 替换后恢复。
- 长任务中断恢复。

## P4 正确顺序

### 1. `P4-1` 用户登录 / 身份 / 权限

- 用户账户。
- 登录状态。
- 个人空间隔离。
- 发布权限。
- API 权限边界。

### 2. `P4-2` Market Minimum

- 发布个人二级 skill。
- 市场搜索 / 详情。
- 安装到个人空间。
- 作者、版本、来源、验证状态。
- 最小治理。

### 3. `P4-3` Market Governance

- 审核。
- 举报。
- 下架。
- 版本管理。
- 可信标记。
- provider 质量治理。

## 跨模块映射

| 主题 | backend | frontend | shared contracts | testing | 优先级 |
| --- | --- | --- | --- | --- | --- |
| P1 Mainline | `run_kernel` / `chat_and_run_api` / `planning_and_coordination` / `audit_trace_and_artifacts` | `chat_and_run_console` / `plan_control` / `run_timeline_and_audit` | `run_plan_event` | P1 mainline regression | `P1-complete` |
| Skill Creation Framework | `modules/skill_lifecycle` creation service | 最小创建样例入口 | skill creation contracts | framework + sample tests | `P2-1-complete` |
| First-level Skill Retrieval And Acquisition | `modules/skill_lifecycle` acquisition service | 检索/下载/创建解释入口 | retrieval / acquisition contracts | retrieval/acquisition tests | `P2-2-complete` |
| Second-level Skill Minimum Assembly | `modules/skill_lifecycle` second-level service | 组装与执行交互面 | second-level assembly contracts | assembly/execution tests | `P2-3-complete` |
| Personal Space Minimum | `modules/personal_space` save/list/detail/update/disable/delete/execute | 个人空间与最小保存复用面 | personal-space contracts | asset lifecycle tests | `P2-4-complete` |
| Second-level Automatic Composition And Save | `modules/skill_lifecycle` 自动编排创建、验证、保存 service | 自动创建/保存交互面 | auto-composition + save contracts | auto-compose + save tests | `P2-5-complete` |
| Second-level Trigger Execution | trigger service / run bridge | 触发任务管理与历史 | trigger contracts | trigger execution e2e | `P2-6` |
| Local Second-level Retrieval | 本地二级 skill / personal asset retrieval service | 需求命中与复用解释 | second-level retrieval contracts | retrieval/reuse tests | `P2-7` |
| Memory Baseline / Routing | memory extraction/store/retrieval/injection | memory 管理与解释 | memory contracts | memory retrieval/injection tests | `P3-1/2` |
| Recommendation / Learning | recommendation/feedback/quality services | 推荐与反馈交互 | feedback/recommendation contracts | recommendation/learning eval | `P3-3/4` |
| Identity / Market | auth / market services | login / market UI | identity / market contracts | market governance tests | `P4` |

## 当前开发判断

对当前仓库，最重要的事实边界是：

- 不应再把未完成的 skill 平台化目标误算成 `P1` 未完成。
- Market 已后置到 `P4`，因为它依赖用户登录、身份、权限和发布治理。
- `P2` 后续应优先补 Uniflo 核心能力：二级 skill 自动编排创建保存、触发执行、本地检索复用。
- `P3` 才进入 memory、recommendation、learning 和更广恢复策略。
- 本地二级 skill 检索应先基于 skill 自身 metadata，不应把 memory 作为前置依赖。

## Follow-up 关系

post-P1 的已知 follow-up 仍应留在 [docs/architecture/followups/README.md](../../architecture/followups/README.md) 管理，包括但不限于：

- routing fairness / residual hardcoding 清理
- legacy capability manifest 迁移
- checkpoint recovery lifecycle 扩展
- remote skill provider governance

这些 follow-up 不应反向改写当前 P1 完成声明，也不应在 P2 切片中顺手扩大成大重构。
