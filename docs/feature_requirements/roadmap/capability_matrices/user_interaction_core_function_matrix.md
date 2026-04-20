# User Interaction Core Function Matrix

> 本文现在是 capability map / roadmap input，用于说明用户可见能力、交互闭环和主要缺口；它不再作为主任务入口。实际开发入口见 [frontend](../../frontend/README.md)、[backend](../../backend/README.md)、[shared_contracts](../../shared_contracts/README.md) 和 [testing](../../testing/README.md)。

## 目的

本文从用户交互主线角度，整理 Uniflo 作为“二级 Skill 平台”必须具备的核心功能点，并补充：

## 融合原则

为同时吸收 DeerFlow 与 Hermes-agent 的优势，本文中的用户交互统一遵循以下边界：

1. 用户输入后先进入统一 `Run`，再进入结构化分析与计划生成
2. `Memory` 以“召回、注入、解释、写回”的方式参与交互，但不替代 `Run` 主线
3. `Skill` 作为可复用资产呈现，用户看到的是资产与运行结果，而不是底层角色实现
4. 计划、确认、执行、恢复、总结构成完整交互闭环
5. 多角色协作应表现为可理解的阶段与过程，而不是内部实现细节
6. 个性化只影响推荐、召回和提示风格，不破坏统一治理和交互一致性

- 当前完成情况
- 与先进理念的对应关系
- 当前主要缺口

主线依据：

1. 用户在对话框输入需求
2. 系统优先检索用户个人空间中已有的二级 Skill
3. 若无合适二级 Skill，则动态创建二级 Skill 完成任务
4. 创建过程中若缺失一级 Skill，则优先远程检索安装；若仍不存在，则本地创建
5. 新创建的二级 Skill 完成任务后，提示保存到个人空间
6. 用户可从市场安装一级/二级 Skill 到个人空间
7. 用户也可将个人空间中的一级/二级 Skill 发布到市场
8. 用户可基于 Skill 创建定时任务，并管理执行情况

## 优先级分层说明

| 优先级层级 | 定义 | 当前用途 |
| ---------- | ---- | -------- |
| `P1-Core Platform` | 不做这些能力，Uniflo 平台底座不成立。 | 优先进入 frontend / backend / shared_contracts / testing 的模块化拆分。 |
| `P2-Platform Expansion` | 平台底座成立后需要补强的扩展能力。 | 保留为 roadmap 输入，等待 P1 边界稳定后再拆。 |
| `P3-Long-term Evolution` | 长期演化方向，当前不应作为近期主开发目标。 | 只保留能力意图、依赖关系和 deferred 边界。 |

## 完成情况定义

| 完成情况   | 含义                                                    |
| ---------- | ------------------------------------------------------- |
| `已完成`   | 已有正式入口、基本实现和可依赖能力                      |
| `部分完成` | 已有后端或原型能力，但交互闭环未完全打通                |
| `未开始`   | 仅有文档目标、原型想法或缺少正式实现                    |
| `需重构`   | 有实现，但不符合当前 `Run` 主线或正式语义，后续需要收口 |

## 功能矩阵

| 阶段 | 用户可见功能 | 优先级层级 | 说明 | 对应先进理念 | 对应底层实现 | 完成情况 | 当前依据 | 主要缺口 |
| ---- | ------------ | ---------- | ---- | ------------ | ------------ | -------- | -------- | -------- |
| 1 | 对话框输入任务目标 | `P1-Core Platform` | 用户以自然语言提出任务需求 | DeerFlow 的统一 Run 主线、流式编排入口与会话连续性 | 对话入口（会话创建、消息流转、流式返回、会话恢复） | `已完成` | 已有 chat 页面和 API 主链 | 后续需进一步统一到 `Run` 语义 |
| 1.1 | 进入统一 Run 主线 | `P1-Core Platform` | 用户一旦输入需求即进入统一 run | DeerFlow 的单一运行主线与系统级编排入口 | 统一 `Run` 对象、RunState / RunStage | `未开始` | 当前 chat 仍是入口之一，尚未完全 run-centric | 缺 Run 入口统一收口、状态联动和页面切换 |
| 2 | 执行前追问缺失信息 | `P1-Core Platform` | 在信息不足时先澄清关键参数 | DeerFlow 的计划前澄清、执行前控制面与风险收敛 | 需求解析与参数抽取、执行计划生成 | `部分完成` | 已有 follow_up / missing_info 基础语义 | 追问策略仍需更稳、更结构化 |
| 3 | 展示执行计划并允许确认 | `P1-Core Platform` | 在执行前告诉用户将复用什么、创建什么、补齐什么 | DeerFlow 的 plan-first / human-in-the-loop / humans steer / 可控执行 | 执行计划生成、计划确认与打回机制、RunState / RunStage、RunEvent | `未开始` | 当前主链以直接执行为主 | 缺显式 plan 对象、前端确认交互、计划编辑能力 |
| 3.1 | 计划编辑与重规划 | `P1-Core Platform` | 用户可修改计划并触发重规划 | DeerFlow 的中间态控制与计划重构 | 执行计划生成、计划确认与打回机制 | `未开始` | 当前无正式 plan 编辑流 | 缺编辑后的重新计算、版本对比和提交动作 |
| 4 | 检索个人空间已有二级 Skill | `P1-Core Platform` | 优先复用用户已有资产 | DeerFlow 的历史经验复用与能力优先策略、复用优先 | 二级 Skill 检索引擎、二级 Skill 正式对象 | `部分完成` | 已有二级 Skill 资产表和 API 雏形 | 命中规则、前端选择和完整联调不足 |
| 5 | 展示命中原因 | `P1-Core Platform` | 告诉用户为什么选择了某个二级 Skill | DeerFlow 的可解释规划、决策透明性与候选对比 | Skill 命中解释器、能力关系追踪、轨迹查询 API | `未开始` | 当前缺正式命中解释层 | 缺命中评分、命中理由、替代候选展示 |
| 6 | 用已有二级 Skill 执行任务 | `P1-Core Platform` | 命中后直接运行任务并返回结果 | DeerFlow 的统一执行闭环与结果可回看 | 二级 Skill 执行引擎、统一 Run 对象、Run 级审计 | `部分完成` | 已有 chat/task 主链和执行基础 | 仍未完全统一为二级 Skill 的正式 `Run` 执行 |
| 7 | 动态创建二级 Skill | `P1-Core Platform` | 没有合适二级 Skill 时自动创建并执行 | DeerFlow 的规划、编排、子任务分解与动态收敛 | 二级 Skill 创建引擎、一级 Skill 依赖解析、本地创建一级 Skill | `部分完成` | 现有 workflow/runner 已能做一定程度动态组织 | 二级 Skill 正式对象、创建过程和结果表达仍不完整 |
| 8 | 创建过程可视化 | `P1-Core Platform` | 展示分析依赖、补齐一级 Skill、构造步骤等过程 | Harness 的 trace 可见；DeerFlow 的阶段化流程、事件时间线 | RunEvent 事件流、Run 级审计、能力关系追踪、轨迹查询 API | `部分完成` | 已有 trace 和部分状态 | 缺面向用户的阶段视图和可读表达 |
| 8.1 | 运行阶段时间线 | `P1-Core Platform` | 以时间线展示 plan / execute / recover / complete | DeerFlow 的过程可见性与中间态透明 | RunEvent 事件流、阶段级可观测时间线 | `未开始` | 当前缺阶段级前端时间线 | 缺事件聚合、状态说明和阶段标签 |
| 9 | 远程补齐缺失一级 Skill | `P1-Core Platform` | 发现缺失一级 Skill 时优先远程检索和安装 | Hermes 的 skill acquisition | 远程检索与安装、Skill Registry、注册与入库 | `部分完成` | 已有 remote skill source / installation 基础 | 失败回退、稳定性和用户提示仍需补强 |
| 10 | 本地创建一级 Skill | `P1-Core Platform` | 远程无结果时本地创建一级 Skill | Hermes 的 automated skill creation | 本地创建一级 Skill、Skill 质量校验、注册与入库 | `部分完成` | workflow 测试已覆盖 create local skill 轨迹 | 缺正式产品入口、创建质量控制和可管理资产化 |
| 11 | 告知 Skill 来源 | `P1-Core Platform` | 向用户说明新增 Skill 来自远程安装还是本地创建 | Harness 的来源透明与审计、可追溯来源链路 | 注册与入库、能力关系追踪、Run 级审计 | `部分完成` | 资产表中已有 `installed_from_market_id` 等来源字段 | 缺统一前端展示和来源说明文案 |
| 12 | 返回结构化结果 | `P1-Core Platform` | 任务完成后返回可读、可沉淀的结果 | Harness 的可验证结果输出与结果可回看 | Artifact 产物系统、Run Summary / Post-run Reflection | `部分完成` | 已有结果对象和结果展示基础 | 结果表达仍偏历史 workflow 语义 |
| 12.1 | 展示运行总结与复用建议 | `P3-Long-term Evolution` | 自动给出本次 run 的总结、失败原因和复用机会 | Hermes 的经验提炼、DeerFlow 的结果回看与复用导向总结 | Run Summary / Post-run Reflection、推荐与排序、经验驱动的自我学习闭环、记忆回写与知识固化 | `未开始` | 当前缺 run 结束后的总结展示 | 缺 summary 入口、建议生成和前端展示 |
| 12.2 | 总结驱动再执行 | `P3-Long-term Evolution` | 用户可基于总结直接发起下一轮 run | DeerFlow 的经验闭环与连续任务推进 | Run Summary / Post-run Reflection、经验驱动的自我学习闭环 | `未开始` | 当前总结和下一次执行尚未联动 | 缺从 summary 一键再执行的入口 |
| 13 | 提示保存新建二级 Skill | `P2-Platform Expansion` | 若本次执行形成新二级 Skill，提示保存到个人空间 | Hermes 的能力沉淀与可复用资产固化 | 保存为个人二级 Skill 资产、二级 Skill 正式对象 | `部分完成` | 已有“保存为应用”原型方向和后端基础 | 保存建议触发规则、UI 闭环和命名编辑仍不足 |
| 14 | 保存前预览与编辑 | `P1-Core Platform` | 保存前展示名称、描述、依赖、适用场景并允许修改 | Harness 的显式约束、计划后确认与质量门禁 | Skill 质量校验、Artifact 产物系统、二级 Skill 正式对象 | `未开始` | 当前缺正式保存前预览层 | 缺预览对象、前端编辑、校验规则 |
| 15 | 个人空间管理二级 Skill | `P2-Platform Expansion` | 查看、搜索、管理个人二级 Skill | Hermes 的 persistent personal space、资产可复用管理 | 个人空间一级/二级 Skill 管理、保存为个人二级 Skill 资产 | `部分完成` | 我的应用页已有原型和部分接口 | 缺依赖展示、使用历史、编辑和状态管理 |
| 16 | 个人空间管理一级 Skill | `P2-Platform Expansion` | 查看、搜索、管理个人一级 Skill | Hermes 的长期能力管理、可信能力池治理 | Skill Registry、注册与入库、Skill 生命周期管理 | `部分完成` | user skill asset 已有基础表和 API 雏形 | 缺完整管理页、来源/版本/状态治理 |
| 17 | 查看 Skill 运行历史 | `P3-Long-term Evolution` | 在个人空间看到某个 Skill 的历史运行和效果 | Harness 的反馈闭环；Hermes 的长期记忆与经验沉淀 | Asset Memory、Run 级审计、能力关系追踪、轨迹查询 API、记忆回写与知识固化 | `未开始` | 当前无正式资产视角历史页 | 缺资产到 run 的正式关联查询 |
| 17.1 | 反馈驱动 Skill 优化 | `P3-Long-term Evolution` | 根据运行历史、失败模式和用户反馈优化 Skill | Hermes 的自我成长闭环、DeerFlow 的持续改进回路 | 结果反馈采集、推荐与排序、Skill 自我改进、经验记忆回写 | `未开始` | 当前缺反馈到 skill 更新链路 | 缺版本迭代、重排和自动改进机制 |
| 18 | 浏览市场中的 Skill | `P2-Platform Expansion` | 在市场页查看一级/二级 Skill | 平台资产流通、可信能力分发 | 市场浏览与安装、市场治理 | `部分完成` | 后端 market item 和部分前端原型已存在 | 搜索、筛选、详情和正式联调仍不足 |
| 18.1 | 浏览 Skill 关系与依赖图 | `P2-Platform Expansion` | 查看 Skill 与一级依赖、历史运行、引用关系的结构化图谱 | Hermes 的 knowledge graph、DeerFlow 的关系透明性 | Skill 运行历史、个人空间管理 Skill、查看市场可信信息 | `未开始` | 当前缺统一关系图展示 | 缺关系图查询、图谱布局和前端可视化 |
| 19 | 安装市场 Skill 到个人空间 | `P2-Platform Expansion` | 将市场资产安装到自己的个人空间 | 平台分发能力 | 市场浏览与安装、注册与入库 | `部分完成` | 已有安装 API 和基础表结构 | 去重、安装状态、前端联动仍需完善 |
| 20 | 查看市场可信信息 | `P2-Platform Expansion` | 市场项展示作者、版本、依赖、来源、状态 | Harness 的治理和信任建设、来源透明与风险可见 | 市场治理、第三方依赖治理、Skill 生命周期管理 | `部分完成` | MarketItem 已有部分元数据字段 | 缺更强元数据、验证状态和可信标记 UI |
| 21 | 从个人空间发布到市场 | `P2-Platform Expansion` | 发布个人一级/二级 Skill 到市场 | 平台化共享闭环、可信分发与治理 | 市场发布、市场治理、Skill 生命周期管理 | `部分完成` | 已有 publish API 和 market item 雏形 | 发布策略、审核状态、前端发布流程仍不足 |
| 22 | 发布前自动检查 | `P2-Platform Expansion` | 发布前校验依赖、描述、测试、元数据完整性 | Harness 的质量门槛、可信发布门禁 | Skill 质量校验、市场治理、第三方依赖治理 | `未开始` | 当前未见正式发布门禁 | 缺校验器、错误提示、发布阻断规则 |
| 23 | 创建定时任务 | `P2-Platform Expansion` | 基于某个 Skill 创建周期任务 | Hermes 的 always-on agent、DeerFlow 的长期运行能力 | 定时任务定义与存储、Scheduler 触发执行、统一 Run 对象 | `部分完成` | background job 表、API 和 scheduler 骨架存在 | 还未形成稳定的正式执行闭环 |
| 23.1 | 查看定时任务运行历史 | `P2-Platform Expansion` | 展示每次触发、失败原因、恢复记录和结果 | Hermes 的常驻可观测性、DeerFlow 的可追踪长任务执行 | 定时任务运行历史与恢复、RunEvent、Run 级审计 | `未开始` | 当前缺 scheduler 运行历史页 | 缺事件流、失败原因和恢复结果展示 |
| 24 | 管理定时任务 | `P2-Platform Expansion` | 查看任务列表、状态、历史，支持暂停/恢复/删除 | 长期任务生命周期管理、可控运行与恢复 | Scheduler 触发执行、任务控制、RunState / RunStage | `部分完成` | 已有 pause/resume/cancel 基础能力 | 前端后台运行页和详情联调不完整 |
| 25 | 定时任务失败可恢复 | `P2-Platform Expansion` | 失败后支持重试、续跑、查看失败原因 | Harness 的可观测运行、DeerFlow 的中断续跑能力 | 失败恢复机制、RunCheckpoint、定时任务运行历史与恢复 | `部分完成` | 有基础状态切换和 scheduler 触发 | checkpoint、恢复点、重试策略不完整 |
| 26 | 用户反馈与学习 | `P3-Long-term Evolution` | 用户对结果、Skill、市场项提供反馈 | Harness 的反馈回路；Hermes 的持续演化；DeerFlow 的闭环优化 | 结果反馈采集、推荐与排序、Skill 自我改进、经验记忆回写、用户画像与人格连续性 | `未开始` | 当前缺正式反馈闭环 | 缺反馈对象、存储、推荐和优化使用链路 |
| 26.1 | 主动召回历史并解释为什么 | `P3-Long-term Evolution` | 系统在执行前主动展示相关历史、偏好和推荐理由 | Hermes 的主动长期记忆、DeerFlow 的前置经验复用 | 主动记忆召回、记忆检索与注入、用户画像与人格连续性 | `未开始` | 当前缺召回展示与解释链路 | 缺召回排序、解释生成和前端展示 |
| 26.2 | 记忆影响当前决策 | `P3-Long-term Evolution` | 系统显式说明历史记忆如何影响本次计划与执行 | DeerFlow 的记忆默认驱动决策 | 记忆检索与注入、用户画像与人格连续性 | `未开始` | 当前记忆影响路径不可见 | 缺“为什么影响本次任务”的解释层 |

## 当前最关键的交互闭环缺口

如果只从用户交互主线看，当前最需要补强的是：

1. 执行前计划展示与确认
2. 二级 Skill 命中原因解释
3. 新建二级 Skill 的保存前预览与编辑
4. 一级/二级 Skill 个人空间管理的完整联动
5. 市场发布前检查与市场可信信息展示
6. 定时任务失败恢复和历史可视化

## 相关参考

- [run_kernel_design.md](../../../local/architecture/run_kernel_design.md)
- [project_completion_status_matrix.md](../../../local/architecture/project_completion_status_matrix.md)
- [next_stage_development_master_plan.md](../../../local/architecture/next_stage_development_master_plan.md)
- [phase_3_second_level_skill_assets_guide.md](../../../local/architecture/phase_3_second_level_skill_assets_guide.md)
- [phase_4_market_and_data_integration_guide.md](../../../local/architecture/phase_4_market_and_data_integration_guide.md)
- [phase_5_background_and_recovery_guide.md](../../../local/architecture/phase_5_background_and_recovery_guide.md)
- [phase_6_frontend_e2e_and_governance_guide.md](../../../local/architecture/phase_6_frontend_e2e_and_governance_guide.md)
