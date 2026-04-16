# Implementation Framework Core Function Matrix

## 目的

本文从底层实现框架角度，整理 Uniflo 为完成“对话驱动的二级 Skill 平台”所需要的核心能力，并补充：

## 融合原则

为同时吸收 DeerFlow 与 Hermes-agent 的优势，本文中的底层实现统一遵循以下边界：

1. `Run` 是系统唯一的执行主线，所有 chat / skill / market / scheduler / create 入口都必须收口到 `Run`
2. `Memory` 是 `Run` 的前置输入与后置输出，用于承载跨会话上下文、偏好、经验与写回
3. `Skill` 是 `Run` 的可复用资产化产物，不承担运行时调度主责
4. `Role / Coordinator / SubAgent` 负责一次 `Run` 内的协作与分工，不与 `Skill` 混用
5. `RunEnvironment` 绑定到 `Run` 生命周期，保证可复现、可隔离、可恢复
6. `Plan` 先于执行生成，并可被确认、编辑、重规划
7. `RunEvent`、`Checkpoint`、`Summary`、`Reflection` 共同构成可观测与可恢复闭环

- 当前完成情况
- 与先进理念的对应关系
- 当前主要缺口

与用户侧主线文档配套使用：

- [user_interaction_core_function_matrix.md](user_interaction_core_function_matrix.md)

## 完成情况定义

| 完成情况   | 含义                                              |
| ---------- | ------------------------------------------------- |
| `已完成`   | 已有正式代码对象、接口和基础验证                  |
| `部分完成` | 已有骨架、雏形或局部实现，但还未形成稳定平台能力  |
| `未开始`   | 当前无正式实现，或仅停留在文档/原型层             |
| `需重构`   | 当前有实现，但需要按 `Run` 主线或模块边界重新收口 |

## 功能矩阵

| 能力域        | 必须实现的底层功能                           | 说明                                                           | 对应先进理念                               | 对应用户体验 | 完成情况   | 当前依据                                              | 主要缺口                                     |
| ------------- | -------------------------------------------- | -------------------------------------------------------------- | ------------------------------------------ | ------------ | ---------- | ----------------------------------------------------- | -------------------------------------------- |
| 对话入口      | 会话创建、消息流转、流式返回、会话恢复       | 支撑用户从聊天入口发起需求                                     | DeerFlow 的统一 Run 主线、流式编排入口与会话连续性 | 对话框输入任务目标、会话恢复、流式输出 | `已完成`   | chat 页面、chat service、SSE 基础已存在               | 后续需与统一 `Run` 语义彻底对齐              |
| 记忆层        | Session Memory                               | 支撑单会话上下文保持                                           | DeerFlow 的短期上下文连续性与 run 内状态保留   | 续聊时恢复上下文 | `已完成`   | completion matrix 已标注完成                          | 仍偏基础，缺更强结构化摘要                   |
| 记忆层        | User Memory                                  | 保存用户长期偏好、习惯、常用 Skill                             | DeerFlow 的长期个性化执行与持续上下文驱动      | 系统记住用户偏好、长期个性化协作 | `未开始`   | 当前无正式用户记忆层                                  | 缺 schema、存储、检索和推荐使用链路          |
| 记忆层        | Asset Memory                                 | 记录二级 Skill 历史效果、适用场景和演化经验                    | DeerFlow 的经验沉淀与可复用运行资产            | 查看 Skill 运行历史、按效果排序推荐 | `未开始`   | 当前无正式资产记忆层                                  | 缺资产经验沉淀与召回机制                     |
| 记忆层        | 主动记忆召回                                 | 在规划/执行前主动召回相似会话、用户偏好和相关资产              | DeerFlow 的前置上下文注入与历史经验复用        | 自动召回相关历史与偏好 | `未开始`   | 当前缺统一召回服务                                      | 缺相似任务检索、记忆注入和召回排序           |
| 记忆层        | 用户画像与人格连续性                         | 汇聚长期偏好、协作风格、常用目标与历史习惯，形成稳定画像      | DeerFlow 的持续人格一致性与长期协作偏好保持    | 系统记住用户偏好、长期个性化协作 | `未开始`   | 当前仅有偏好与历史数据分散存在                        | 缺画像 schema、风格标签和跨会话注入链路      |
| 记忆层        | 记忆检索与注入                               | 将用户画像、历史会话、资产记忆检索结果注入 planner / executor | DeerFlow 的记忆驱动计划与执行决策             | 自动召回相关历史与偏好、展示运行总结与复用建议 | `未开始`   | 当前缺统一记忆检索与上下文注入层                      | 缺召回排序、注入时机和上下文拼装策略         |
| 记忆层        | 记忆默认参与决策                             | 在计划、执行、推荐阶段默认读取用户画像和历史 run/asset 经验   | DeerFlow 的记忆默认驱动执行与个性化           | 自动召回相关历史与偏好、展示运行总结与复用建议 | `未开始`   | 当前记忆更多是被动查询，尚未成为默认输入            | 缺默认注入、决策影响链路和行为策略           |
| 记忆层        | 记忆写回与知识固化                           | 将 run 经验、用户反馈和高频模式写回用户记忆与资产记忆         | DeerFlow 的经验闭环与持续学习                  | 自动召回相关历史与偏好、查看 Skill 运行历史 | `未开始`   | 当前缺经验到记忆层的写回机制                          | 缺写回策略、知识提纯和版本化存储             |
| 需求理解      | 需求解析与参数抽取                           | 识别意图、参数、缺失信息                                       | DeerFlow 的前置分析与计划前澄清               | 执行前追问缺失信息 | `部分完成` | 已有 planner / follow_up / missing_info 基础          | 中文口语、边界条件和鲁棒性仍需加强           |
| 计划层        | 执行计划生成                                 | 在执行前形成明确计划对象                                       | DeerFlow 的 planner、计划先行与显式控制面      | 展示执行计划并允许确认 | `部分完成` | 有 planning 相关目录和 prompt，但缺正式 plan 产品对象 | 缺可返回前端的结构化计划、可编辑性和确认流程 |
| 人机协同      | 计划确认与打回机制                           | 对关键计划支持人工确认、修改、重试                             | DeerFlow 的 HITL / humans-in-the-loop 与可控执行 | 展示执行计划并允许确认 | `未开始`   | 当前未见正式交互框架                                  | 缺 API、状态机和前端确认 UI                  |
| 检索层        | 二级 Skill 检索引擎                          | 匹配个人空间已有二级 Skill                                     | Hermes 的资产复用                          | 检索个人空间已有二级 Skill、展示命中原因 | `部分完成` | 资产模型和部分 API 已有                               | 缺更强索引、匹配评分和前端闭环               |
| 检索层        | Skill 命中解释器                             | 输出命中原因、未命中原因和替代建议                             | DeerFlow 的可解释规划、决策透明性与候选对比   | 展示命中原因 | `未开始`   | 当前缺显式解释层                                      | 缺评分来源、规则解释和可视化                 |
| 二级 Skill 层 | 二级 Skill 正式对象                          | 把二级 Skill 定义成正式业务对象                                | 项目平台化基础                             | 个人空间管理二级 Skill、保存新建二级 Skill | `部分完成` | 文档和资产模型已有基础，但仍夹杂历史 workflow 语义    | 缺统一 schema、API、存储和实现对象收口       |
| 二级 Skill 层 | 二级 Skill 执行引擎                          | 执行已存在二级 Skill                                           | 基础执行能力                               | 用已有二级 Skill 执行任务 | `部分完成` | chat/task 主链和 workflow runner 已能运行             | 仍非统一 `Run` 内核下的正式二级 Skill 执行   |
| 二级 Skill 层 | 二级 Skill 创建引擎                          | 根据用户需求生成新二级 Skill                                   | DeerFlow 的编排、子任务分解、动态协作与中间态收敛 | 动态创建二级 Skill、创建过程可视化 | `部分完成` | 现有 runner 能动态补 skill 并完成部分链路             | 缺正式创建流程、对象化产物和质量校验         |
| 一级 Skill 层 | Skill Registry                               | 注册、扫描、发现一级 Skill                                     | Hermes 的能力池基础                        | 个人空间管理一级 Skill | `已完成`   | 已有 registry / manifest 体系                         | 仍可补元数据和治理                           |
| 一级 Skill 层 | Skill 执行引擎                               | 执行本地/远程一级 Skill                                        | 基础能力                                   | 远程补齐缺失一级 Skill、本地创建一级 Skill | `已完成`   | 已有 skill engine 相关能力                            | 需更好接入二级 Skill 和 run 主线             |
| 一级 Skill 层 | 一级 Skill 依赖解析                          | 分析二级 Skill 创建所需一级 Skill                              | DeerFlow 的依赖分析、任务拆分与执行前补齐策略 | 创建过程可视化 | `部分完成` | traces 和 workflow 已体现部分依赖推导                 | 缺正式 dependency 对象和统一入口             |
| 一级 Skill 层 | 远程检索与安装                               | 从远程源搜索并安装缺失一级 Skill                               | Hermes 的 skill acquisition                | 远程补齐缺失一级 Skill | `部分完成` | remote source / install 基础已存在                    | 稳定性、重试、失败回退、策略层不足           |
| 一级 Skill 层 | 本地创建一级 Skill                           | 无远程结果时本地创建新一级 Skill                               | Hermes 的 automated skill creation         | 本地创建一级 Skill | `部分完成` | 测试已覆盖 create local skill 轨迹                    | 缺正式 creator 流程、产物验证和治理          |
| 一级 Skill 层 | 注册与入库                                   | 新装/新建 Skill 自动写入个人空间并可检索                       | 平台基础设施                               | 个人空间管理一级 Skill、个人空间管理二级 Skill | `部分完成` | user skill assets 和 registry 已有基础                | 缺统一生命周期和版本治理                     |
| 一级 Skill 层 | Skill 质量校验                               | 对 Skill 做结构、依赖、描述、测试校验                          | Harness 的工程门禁                         | 保存前预览与编辑、发布前自动检查 | `未开始`   | 当前缺统一 skill validator                            | 缺发布前和保存前的正式校验器                 |
| 一级 Skill 层 | Skill 生命周期管理                           | 版本、启停、更新、废弃、依赖变更治理                           | Hermes 的长期能力管理                      | 个人空间管理一级 Skill、市场可信信息 | `部分完成` | 已有资产和来源字段基础                                | 缺版本策略、状态机和治理规则                 |
| 运行内核      | 统一 `Run` 对象                              | 把聊天执行、市场复用、定时任务执行统一成标准运行单位           | DeerFlow 的统一 harness 工程底座与唯一执行抽象 | 用已有二级 Skill 执行任务、创建定时任务 | `部分完成` | `shared.schemas.run`、`RunStore`、`RunEngine` 已存在  | 主线仍未完全统一，旧 task/workflow 语义仍在  |
| 运行内核      | Run 入口统一收口                             | 所有 chat / skill / market / scheduler / create 入口统一进入 Run | DeerFlow 的单一运行主线与系统级编排入口        | 用已有二级 Skill 执行任务、创建定时任务 | `部分完成` | 当前入口仍分散在 chat、workflow、market、scheduler | 缺统一入口收口、主线路由与一致状态转换       |
| 运行内核      | `RunState` / `RunStage` 状态机               | 显式表达执行阶段和生命周期                                     | DeerFlow 的阶段化流程与显式阶段控制面        | 展示执行计划并允许确认、定时任务管理 | `部分完成` | run schema 已有状态与阶段定义                         | 前后端和所有入口尚未完全统一消费             |
| 运行内核      | `RunCheckpoint` 恢复点                       | 支持暂停/恢复/长任务接续                                       | DeerFlow 的可恢复执行与中断续跑能力           | 定时任务失败可恢复、运行恢复 | `部分完成` | schema 与 store 已存在基础对象                        | 真正恢复逻辑、策略和前端联动未完整打通       |
| 运行内核      | 定时任务运行历史与恢复                       | 将 scheduler 的执行记录、失败原因和恢复结果统一到 run 轨迹     | Hermes 的常驻任务可观测性                  | 查看定时任务运行历史 | `未开始`   | 当前缺定时任务的统一历史视图                          | 缺 scheduler event、恢复记录和可视化入口     |
| 运行内核      | `RunEvent` 事件流                            | 统一运行事件、前端反馈和审计事件                               | DeerFlow 的可观测 harness 事件流与时间线可见性 | 创建过程可视化、查看运行历史 | `未开始`   | 设计文档有，正式对象未完整落地                        | 缺事件模型、存储、查询、前端消费             |
| 运行内核      | 阶段级可观测时间线                           | 按 plan / execute / recover / complete 展示 run 过程时间线     | DeerFlow 的过程可见性与中间态透明             | 创建过程可视化、查看运行历史 | `未开始`   | 当前缺前端时间线和统一事件映射                        | 缺阶段级事件聚合、可读表达和前端展示         |
| 运行内核      | Run Summary / Post-run Reflection            | 将一次 run 的结果、失败原因、复用机会沉淀为结构化总结          | DeerFlow 的经验提炼、结果回看与复用导向总结   | 运行总结、复用建议 | `未开始`   | 当前缺 run 结束后的自动总结层                         | 缺总结 schema、生成链路和复用入口            |
| 运行内核      | 经验驱动的自我学习闭环                       | 让 run 总结、反馈、推荐和 skill 更新形成持续改进回路           | DeerFlow 的持续改进、记忆驱动与闭环优化        | 用户反馈与学习、运行总结、自动推荐 Skill | `未开始`   | 当前缺经验沉淀后的自动改进链路                     | 缺总结回写、推荐更新和自动优化闭环           |
| 运行内核      | 运行总结驱动的记忆回写                       | 将 run 总结自动写入记忆层并触发后续召回与推荐                   | DeerFlow 的经验沉淀到记忆再利用与持续个性化    | 运行总结、复用建议、自动召回相关历史与偏好 | `未开始`   | 当前缺总结到记忆层的自动流转                          | 缺回写触发、索引更新和召回联动               |
| 运行内核      | 运行总结闭环到推荐                           | 将 run summary 反馈给推荐与排序模块更新后续能力权重           | DeerFlow 的经验驱动持续优化                    | 运行总结、复用建议、自动召回相关历史与偏好 | `未开始`   | 当前总结与推荐尚未形成闭环                          | 缺推荐权重更新、策略回流和闭环验证           |
| 运行内核      | `RunEnvironment` 执行环境绑定                | 将沙箱、MCP、workspace 绑定到 run                              | DeerFlow 的可复现执行环境与任务隔离、环境绑定 | 定时任务执行、创建过程可视化 | `需重构`   | 现有沙箱仍偏 agent 工具副作用                         | 缺 run 级 environment 对象和生命周期         |
| 运行内核      | Run 级环境复现与隔离                         | 每次 run 绑定独立 workspace / sandbox / 权限 / 工具集         | DeerFlow 的可重放执行环境与任务隔离            | 定时任务执行、创建过程可视化 | `需重构`   | 现有沙箱仍偏 agent 工具副作用                         | 缺环境快照、回放和边界校验                   |
| 多角色协作    | planner / resolver / creator / executor 分层 | 避免一个大 agent 包办所有决策                                  | DeerFlow 的角色分层、协作式任务编排与责任隔离   | 展示执行计划并允许确认、动态创建二级 Skill | `部分完成` | 目录层已出现 planning/runtime/workflow 分层           | 缺正式角色协议和责任边界收口                 |
| 多角色协作    | Coordinator / SubAgentTask                   | 管理子代理任务分发、依赖和结果归并                             | DeerFlow 的 coordinator / sub-agent 协同与归并机制 | 创建过程可视化、动态创建二级 Skill | `未开始`   | 现有正式对象仍不足                                    | 缺任务协议、调度器和摘要归并                 |
| 多角色协作    | 角色协议与任务边界                           | 为 planner / resolver / creator / executor 定义标准输入输出   | DeerFlow 的角色隔离与责任边界                  | 展示执行计划并允许确认、动态创建二级 Skill | `未开始`   | 目录层已有分层，但协议仍隐式存在                    | 缺正式协议、边界约束和独立测试               |
| 审计层        | Task/Chat 持久化                             | 保存任务、trace、chat 消息                                     | DeerFlow 的运行留痕、任务回放与审计基础        | 会话恢复、查看运行历史 | `已完成`   | SQLite store 已实现                                   | 后续要继续让旧语义向 run 审计收口            |
| 审计层        | Run 级审计                                   | 记录 runs、agent runs、events、checkpoints                     | DeerFlow 的运行审计与回放能力                | 查看运行历史、创建过程可视化 | `部分完成` | run store 已实现 runs / agent runs / checkpoints 基础 | 缺 run event 和更完整查询层                  |
| 审计层        | 能力关系追踪                                 | 追踪一次运行使用了哪些 skill / tool / agent / mcp              | DeerFlow 的依赖透明性与过程可解释性          | 创建过程可视化、查看运行历史 | `部分完成` | trace 已覆盖部分 skill 调用                           | 缺统一表达和前端视图                         |
| 审计层        | 轨迹查询 API                                 | 面向前端提供任务/运行详情查询                                  | DeerFlow 的调试闭环与任务回放入口            | 查看运行历史、创建过程可视化 | `部分完成` | 已有部分 task / run 查询基础                          | 缺统一 run-centric 详情接口                  |
| 产物层        | Artifact 产物系统                            | 保存生成的 Skill、计划、结果、日志、依赖快照                   | DeerFlow 的工程产物化与运行结果固化          | 返回结构化结果、保存前预览与编辑 | `部分完成` | 资产表、market item、trace 已保存部分产物             | 缺统一 artifact 模型和查询入口               |
| 资产层        | 保存为个人二级 Skill 资产                    | 将一次执行沉淀为个人可复用资产                                 | DeerFlow 的结果资产化与能力复用              | 提示保存新建二级 Skill、保存前预览与编辑 | `部分完成` | 已有从结果保存资产的后端基础                          | 仍未完全 run-centric，前端闭环不足           |
| 资产层        | 个人空间一级/二级 Skill 管理                 | 提供统一资产视图、搜索、状态和来源                             | DeerFlow 的能力资产中心与长期可复用资产管理   | 个人空间管理一级 Skill、个人空间管理二级 Skill | `部分完成` | 已有 user skill asset / workflow asset 基础           | 缺完整前端和统一治理                         |
| 市场层        | 市场发布                                     | 将个人资产发布到市场                                           | 平台共享闭环                               | 从个人空间发布到市场 | `部分完成` | publish API 和 market item 已存在                     | 发布策略、审核状态、质量门禁不足             |
| 市场层        | 市场浏览与安装                               | 浏览、搜索、筛选、安装市场 Skill                               | 平台分发能力                               | 浏览市场中的 Skill、安装市场 Skill 到个人空间 | `部分完成` | list / install 基础存在                               | 搜索排序、去重和前端联调不足                 |
| 市场层        | 市场治理                                     | 审核、可信标记、来源追踪、重复检测                             | DeerFlow 的工程治理与可信能力市场            | 查看市场可信信息、发布前自动检查 | `未开始`   | 当前缺正式治理层                                      | 缺审核状态机、可信度表达、去重策略           |
| 调度层        | 定时任务定义与存储                           | 基于 Skill 定义周期任务                                        | DeerFlow 的长期运行与常驻任务编排            | 创建定时任务 | `部分完成` | background job 表和 API 已有                          | 仍偏骨架，语义与 run 统一性不够              |
| 调度层        | Scheduler 触发执行                           | 按计划创建并推进真实 run                                       | DeerFlow 的自动化闭环与持续推进能力          | 创建定时任务、管理定时任务 | `部分完成` | `RunScheduler` 已有基础实现和测试                     | 失败重试、可恢复性、生产稳定性仍不足         |
| 调度层        | 任务控制                                     | 暂停、恢复、终止、手动触发任务                                 | DeerFlow 的任务控制与长任务治理              | 管理定时任务 | `部分完成` | 已有状态切换和部分测试                                | 对真实执行过程的控制还不完整                 |
| 调度层        | 失败恢复机制                                 | 异常后重试、续跑、回滚、人工接管                               | DeerFlow 的 checkpoint / recovery 闭环       | 定时任务失败可恢复、查看定时任务运行历史 | `未开始`   | 当前无正式恢复策略闭环                                | 依赖 checkpoint、run event、调度策略完善     |
| 反馈闭环      | 结果反馈采集                                 | 采集用户对结果和 Skill 的反馈                                  | DeerFlow 的评估驱动优化与持续演化            | 用户反馈与学习 | `未开始`   | 当前无正式反馈对象                                    | 缺存储、指标和优化入口                       |
| 反馈闭环      | 推荐与排序                                   | 基于使用历史、反馈和可信度推荐 Skill                           | DeerFlow 的经验驱动推荐与复用优先级            | 自动推荐 Skill、展示推荐理由 | `未开始`   | 当前未见正式推荐系统                                  | 缺数据基础和排序策略                         |
| 反馈闭环      | Skill 自我改进                               | 根据反馈、复用率和失败模式更新 Skill 内容与推荐权重            | DeerFlow 的持续改进与能力迭代                  | 用户反馈与学习、运行总结后优化 Skill | `未开始`   | 当前缺 skill 反馈回写与优化机制                       | 缺技能内容更新、版本迭代和自动重排           |
| 反馈闭环      | 经验记忆回写                                 | 将 run 总结、用户反馈和资产效果回写到用户记忆与资产记忆       | DeerFlow 的经验沉淀到长期记忆与复用            | 自动召回相关历史与偏好、查看 Skill 运行历史 | `未开始`   | 当前缺统一记忆回写链路                               | 缺回写策略、索引更新和跨会话注入              |
| 治理层        | 第三方依赖治理                               | 控制 Skill、vendor、外部能力的准入和回滚                       | DeerFlow 的工程治理与外部依赖风险控制         | 查看市场可信信息、发布前自动检查 | `部分完成` | 已有文档明确第三方治理方向                            | 缺规则落地、自动检查和清理机制               |
| 验证层        | 单元/服务测试                                | 验证主线和增强能力                                             | DeerFlow 的工程质量基线与稳定性保障          | 无直接用户体验，但支撑所有体验 | `部分完成` | tests 已覆盖部分 run、market、scheduler               | 仍缺更系统的全链路验证                       |
| 验证层        | 端到端闭环验证                               | 覆盖“输入目标 -> 保存资产 -> 发布 -> 安装 -> 定时运行 -> 审计” | DeerFlow 的端到端运行闭环验证与回放保障       | 无直接用户体验，但支撑所有体验 | `部分完成` | 已有 `tests/test_phase_6_e2e.py` 基础样例             | 覆盖范围和前端真实交互仍不足                 |

## 当前最关键的框架缺口

从底层实现框架看，当前最需要继续补强的是：

1. 让 chat、market、scheduler 真正统一到 `Run` 主线
2. 为 `Run` 补齐正式 `RunEvent` 事件流
3. 把二级 Skill 从历史 workflow 语义中彻底收口成正式对象
4. 完成一级 Skill 补齐链路的策略层、质量校验和生命周期治理
5. 把定时任务从“有表和 API”补到“可恢复、可追踪、可运营”
6. 建立 user memory、asset memory 和反馈驱动的推荐/演化能力

## 相关参考

- [run_kernel_design.md](../local/architecture/run_kernel_design.md)
- [project_completion_status_matrix.md](../local/architecture/project_completion_status_matrix.md)
- [phase_1_run_kernel_minimum_guide.md](../local/architecture/phase_1_run_kernel_minimum_guide.md)
- [phase_3_second_level_skill_assets_guide.md](../local/architecture/phase_3_second_level_skill_assets_guide.md)
- [phase_4_market_and_data_integration_guide.md](../local/architecture/phase_4_market_and_data_integration_guide.md)
- [phase_5_background_and_recovery_guide.md](../local/architecture/phase_5_background_and_recovery_guide.md)
- [phase_6_frontend_e2e_and_governance_guide.md](../local/architecture/phase_6_frontend_e2e_and_governance_guide.md)
