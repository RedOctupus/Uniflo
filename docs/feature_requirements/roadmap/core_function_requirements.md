# Core Function Requirements Index

> 本文是跨模块核心功能需求索引，用于连接 capability matrices、未来模块文档、task list 和 deferred roadmap。它不再是唯一开发入口，也不再承担完整详规职责。

## 1. 文档定位说明

本索引用于回答三个问题：

1. 哪些能力属于当前平台底座，应该优先拆成 frontend / backend / shared_contracts / testing 模块文档。
2. 哪些能力属于平台扩展，应保留为 roadmap 输入，等待 P1 稳定后再拆。
3. 哪些能力属于长期演化，当前只保留方向和依赖边界。

实际开发入口仍然是：

- [backend task list](../backend/task_list.md)
- [frontend task list](../frontend/task_list.md)
- [shared contracts task list](../shared_contracts/task_list.md)
- [testing task list](../testing/task_list.md)

原大文档的详细条目已保留为历史参考：[core_function_requirements_detail_legacy.md](../archive/core_function_requirements_detail_legacy.md)。后续拆模块时，可以从该历史稿抽取字段、代码落点、输入输出和验收标准，但不应继续把它作为主开发入口。

## 2. 如何与 Capability Matrices 配合使用

优先级来源以两个 capability matrix 为准：

- [Implementation Framework Core Function Matrix](./capability_matrices/implementation_framework_core_function_matrix.md)：定义底层能力、当前完成情况和主要缺口。
- [User Interaction Core Function Matrix](./capability_matrices/user_interaction_core_function_matrix.md)：定义用户可见闭环、交互目标和体验缺口。

使用顺序：

1. 先从 capability matrix 确认能力属于 `P1-Core Platform`、`P2-Platform Expansion` 还是 `P3-Long-term Evolution`。
2. 再在本文按能力域查找未来模块归属。
3. P1 能力进入 frontend / backend / shared_contracts / testing 的模块拆分。
4. P2 和 P3 暂时只进入 roadmap / deferred，不创建详细模块文档。

## 3. 三层优先级说明

| 优先级层级 | 定义 | 当前处理方式 |
| ---------- | ---- | ------------ |
| `P1-Core Platform` | 不做这些能力，Uniflo 平台底座不成立。 | 优先拆分成跨 frontend / backend / shared_contracts / testing 的模块文档。 |
| `P2-Platform Expansion` | 平台底座成立后应补强的扩展能力。 | 暂时保留为 roadmap 输入，不在当前轮次展开详规。 |
| `P3-Long-term Evolution` | 长期演化方向，当前不应作为近期主开发目标。 | 只保留方向、依赖和 deferred 边界，避免过早设计。 |

当前只建议优先拆分 `P1-Core Platform` 相关模块。P2 和 P3 先保留为 roadmap / deferred 输入。后续 frontend / backend / shared_contracts / testing 的模块化应先围绕 P1 展开。

## 4. P1-Core Platform 能力总览

P1 是当前最适合进入第四步模块拆分的范围。

> `007-p1-closeout-and-acceptance-hardening` 已将当前仓库的 P1 完成声明正式收口为：
> `create -> plan -> auto skill select/bind -> approve -> execute -> checkpoint query -> recover`
>
> 这里的 P1 完成，指当前已落地并完成验收固化的 run-owned 主链能力，并不等同于 chat / market / scheduler 等所有入口都已完全统一，也不包括 P2/P3 能力。

| 能力域 | P1 能力 | 主要交付边界 |
| ------ | ------- | ------------ |
| Run 主线 | 统一 `Run` 对象、Run 入口统一收口、会话创建、消息流转、流式返回、会话恢复、RunEnvironment 绑定与隔离 | 所有主要入口进入统一运行主线，前后端共享 run/session 状态。 |
| Plan 控制 | 需求解析、参数抽取、执行计划生成、计划确认、打回、计划编辑、重规划 | 用户执行前能看到结构化计划，并能控制执行。 |
| Event / Audit | `RunEvent`、阶段级时间线、Task/Chat 持久化、Run 级审计、能力关系追踪、轨迹查询 API | 运行过程可追踪、可回放、可被前端展示。 |
| Checkpoint / Restore | `RunState` / `RunStage`、`RunCheckpoint`、基础暂停/恢复语义 | 长任务和中断执行具备状态记录和恢复基础。 |
| Skill / Asset | 二级 Skill 正式对象、二级 Skill 检索、命中解释、二级 Skill 执行、二级 Skill 创建、一级 Skill registry、依赖解析、远程安装、本地创建、注册入库、质量校验、artifact 基础 | 平台能复用、创建、解释和沉淀 Skill 资产。 |
| Testing | Run 主线、Plan、Event、Checkpoint、Skill/Asset 的单元、服务、集成和基础 e2e 验证 | P1 用户闭环有可重复验证基础。 |

P1 暂不要求把 Market、Scheduler、Memory、Recommendation 做成完整平台能力，但相关字段可以在 Run / Event / Skill / Asset 契约中预留最小引用。

## 5. P2-Platform Expansion 能力总览

P2 是平台底座成立后的扩展能力，当前不建议先创建详细模块文档。

| 能力域 | P2 能力 | 暂缓原因 |
| ------ | ------- | -------- |
| Skill / Asset | 保存为个人二级 Skill 资产、个人空间一级/二级 Skill 管理、Skill 生命周期管理、资产详情、运行历史基础 | 依赖 P1 的正式 Skill 对象、Run 关联、Artifact 和审计基础。 |
| Market | 市场发布、市场浏览、市场安装、市场可信信息展示、第三方依赖治理、发布前检查 | 依赖 P1 的资产对象、质量校验和来源追踪。 |
| Scheduler / Recovery | 定时任务定义与存储、Scheduler 触发执行、任务控制、定时任务运行历史、失败恢复 | 依赖 P1 的 Run 状态机、RunEvent、Checkpoint 和审计查询。 |
| Event / Audit | 更完整的关系图谱、依赖可视化、市场/调度事件查询 | 依赖 P1 事件模型和 run-centric 查询稳定。 |
| Testing | Market、Scheduler、资产生命周期的集成和 e2e 验证 | 需要 P2 产品能力形成后再补强。 |

P2 可以继续保留在 roadmap、task list 和 archive legacy plan 中，但当前不作为模块拆分优先范围。

## 6. P3-Long-term Evolution 能力总览

P3 是长期演化方向，当前只保留能力意图和依赖边界。

| 能力域 | P3 能力 | 暂缓原因 |
| ------ | ------- | -------- |
| Memory / Feedback / Recommendation | User Memory、Asset Memory、主动记忆召回、用户画像、记忆检索与注入、记忆默认参与决策、记忆写回 | 依赖稳定的 Run Summary、Asset History、Feedback 数据和推荐输入。 |
| Memory / Feedback / Recommendation | 结果反馈采集、推荐与排序、推荐解释、经验记忆回写、Skill 自我改进 | 需要先有足够可靠的运行历史、资产生命周期和反馈对象。 |
| Run 主线 | 运行总结驱动的记忆回写、运行总结闭环到推荐、经验驱动自我学习闭环 | 属于 Run 结束后的学习层，不应阻塞 P1 主线。 |
| Plan 控制 | 记忆影响当前决策的可解释展示、基于总结的一键再执行 | 依赖 P1 Plan 和 P3 Memory 同时稳定。 |

P3 不进入当前详细模块拆分。后续只有在 P1/P2 的数据链路稳定后，才适合拆成 memory、feedback、recommendation 模块。

## 7. 从能力域到未来模块的映射关系

| 能力域 | 未来 backend 模块方向 | 未来 frontend 模块方向 | 未来 shared contracts 方向 | 未来 testing 方向 | 当前优先级 |
| ------ | -------------------- | ---------------------- | --------------------------- | ---------------- | ---------- |
| Run 主线 | `run_kernel`、`chat_and_run_api` | `chat_and_run_console` | `run_plan_event` | run service / API / e2e | P1 |
| Plan 控制 | `planning_and_coordination` | `plan_control` | `plan`、`approval`、`replan` | plan control service / UI flow | P1 |
| Event / Audit | `audit_trace_and_artifacts` | `run_timeline_and_audit` | `run_event`、`audit_event`、`relation` | event order / replay / query | P1 |
| Checkpoint / Restore | `run_kernel`、`scheduler_recovery` 的基础对象 | `run_timeline_and_audit` 的恢复状态展示 | `checkpoint`、`run_state`、`restore_ref` | checkpoint / restore path | P1 |
| Skill / Asset | `skill_reuse_and_creation`、`asset_management` | `personal_space_and_assets` 的 P1 子集、`CapabilityInfo` | `skill_asset_market` 的 skill/asset 子集 | skill route / asset creation / quality gate | P1 -> P2 |
| Market | `market_governance` | `market_and_governance_ui` | `skill_asset_market` 的 market 子集 | market integration / governance tests | P2 |
| Scheduler / Recovery | `scheduler_recovery` | `scheduler_and_history` | `schedule`、`job_run`、`recovery` | scheduler integration / recovery e2e | P2 |
| Memory / Feedback / Recommendation | `memory_feedback_recommendation` | `feedback_memory_and_recommendation` | `memory`、`feedback`、`recommendation` | recommendation / learning loop tests | P3 |

当前不需要创建这些模块文档；本表只定义第四步拆分时的目标边界。

## 8. 当前建议优先进入模块拆分的范围

第四步建议只拆 P1，并控制在以下最小范围：

1. Run 主线：统一 Run 对象、入口收口、会话/消息/流式返回、RunEnvironment 最小绑定。
2. Plan 控制：结构化 Plan、确认/打回/编辑/重规划、前端 Plan 控制入口。
3. Event / Audit：RunEvent、阶段时间线、run-centric 审计查询、能力关系追踪最小视图。
4. Checkpoint / Restore：RunState、RunStage、RunCheckpoint、基础恢复语义。
5. Skill / Asset 的 P1 子集：二级 Skill 正式对象、检索、命中解释、执行、创建、一级 Skill 依赖补齐、质量校验、artifact 基础。
6. Testing：围绕上述 P1 能力建立单元、服务、集成和最小 e2e 验收。

不建议第四步拆 Market、Scheduler、Memory、Feedback、Recommendation 的详细模块文档。它们可以保留简短占位或 roadmap 链接，但不应展开完整需求。

## 9. Deferred / Roadmap 边界说明

以下内容当前仍是 roadmap / deferred：

- Market 完整发布、安装、审核、可信标记和第三方依赖治理。
- Scheduler 的生产级触发、运行历史、失败恢复和常驻任务运营。
- Memory 的长期用户画像、主动召回、记忆注入、记忆写回。
- Feedback / Recommendation 的反馈采集、排序、推荐解释和自学习闭环。
- Skill 自我改进、总结驱动再执行、运行总结闭环到推荐。

暂缓原因：

- 它们依赖 P1 的统一 Run、Plan、Event、Checkpoint、Skill/Asset 对象先稳定。
- 过早展开会把文档重新拉回“大总需求 + 多阶段混排”的状态，削弱前后端并行开发边界。
- 当前重构目标是先建立可拆分、可导航、可验证的 P1 平台底座。

后续当 P1 模块文档稳定后，再从 P2 中选择 Market、Scheduler 或 Asset Lifecycle 进入下一轮拆分；P3 应最后进入。
