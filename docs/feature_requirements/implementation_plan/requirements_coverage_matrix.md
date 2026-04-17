# 需求覆盖矩阵

## 目的

本文确保 [实现框架核心功能需求](../implementation_framework_core_function_requirements.md) 中每个 `###` 功能点都能映射到一个或多个实施阶段，并能反向进入对应阶段规划。

## 覆盖表

| 需求功能点 | 实施阶段 | 阶段规划 |
| --- | --- | --- |
| [1.1 Run 入口统一收口](../implementation_framework_core_function_requirements.md#11-run-入口统一收口) | 阶段 1 | [Run 主线与 Plan 可控闭环](./phase_1_run_and_plan_control.md) |
| [1.2 Run 级环境复现与隔离](../implementation_framework_core_function_requirements.md#12-run-级环境复现与隔离) | 阶段 1 | [Run 主线与 Plan 可控闭环](./phase_1_run_and_plan_control.md) |
| [1.1 会话创建](../implementation_framework_core_function_requirements.md#11-会话创建) | 阶段 1 | [Run 主线与 Plan 可控闭环](./phase_1_run_and_plan_control.md) |
| [1.2 消息流转](../implementation_framework_core_function_requirements.md#12-消息流转) | 阶段 1 | [Run 主线与 Plan 可控闭环](./phase_1_run_and_plan_control.md) |
| [1.3 流式返回](../implementation_framework_core_function_requirements.md#13-流式返回) | 阶段 1 | [Run 主线与 Plan 可控闭环](./phase_1_run_and_plan_control.md) |
| [1.4 会话恢复](../implementation_framework_core_function_requirements.md#14-会话恢复) | 阶段 1 | [Run 主线与 Plan 可控闭环](./phase_1_run_and_plan_control.md) |
| [2.1 Session Memory](../implementation_framework_core_function_requirements.md#21-session-memory) | 阶段 1、阶段 6 | [阶段 1](./phase_1_run_and_plan_control.md)、[阶段 6](./phase_6_memory_feedback_learning.md) |
| [2.2 User Memory](../implementation_framework_core_function_requirements.md#22-user-memory) | 阶段 6 | [反馈、记忆、推荐与自学习闭环](./phase_6_memory_feedback_learning.md) |
| [2.3 Asset Memory](../implementation_framework_core_function_requirements.md#23-asset-memory) | 阶段 3、阶段 6 | [阶段 3](./phase_3_asset_persistence_personal_space.md)、[阶段 6](./phase_6_memory_feedback_learning.md) |
| [2.4 主动记忆召回](../implementation_framework_core_function_requirements.md#24-主动记忆召回) | 阶段 6 | [反馈、记忆、推荐与自学习闭环](./phase_6_memory_feedback_learning.md) |
| [2.5 用户画像与人格连续性](../implementation_framework_core_function_requirements.md#25-用户画像与人格连续性) | 阶段 6 | [反馈、记忆、推荐与自学习闭环](./phase_6_memory_feedback_learning.md) |
| [2.6 记忆检索与注入](../implementation_framework_core_function_requirements.md#26-记忆检索与注入) | 阶段 6 | [反馈、记忆、推荐与自学习闭环](./phase_6_memory_feedback_learning.md) |
| [2.7 记忆默认参与决策](../implementation_framework_core_function_requirements.md#27-记忆默认参与决策) | 阶段 6 | [反馈、记忆、推荐与自学习闭环](./phase_6_memory_feedback_learning.md) |
| [3.1 需求解析与参数抽取](../implementation_framework_core_function_requirements.md#31-需求解析与参数抽取) | 阶段 1 | [Run 主线与 Plan 可控闭环](./phase_1_run_and_plan_control.md) |
| [4.1 执行计划生成](../implementation_framework_core_function_requirements.md#41-执行计划生成) | 阶段 1 | [Run 主线与 Plan 可控闭环](./phase_1_run_and_plan_control.md) |
| [4.2 运行总结与复用建议生成](../implementation_framework_core_function_requirements.md#42-运行总结与复用建议生成) | 阶段 3 | [结果沉淀、资产保存与个人空间](./phase_3_asset_persistence_personal_space.md) |
| [5.1 计划确认与打回机制](../implementation_framework_core_function_requirements.md#51-计划确认与打回机制) | 阶段 1 | [Run 主线与 Plan 可控闭环](./phase_1_run_and_plan_control.md) |
| [5.2 计划编辑与重规划](../implementation_framework_core_function_requirements.md#52-计划编辑与重规划) | 阶段 1 | [Run 主线与 Plan 可控闭环](./phase_1_run_and_plan_control.md) |
| [6.1 二级 Skill 检索引擎](../implementation_framework_core_function_requirements.md#61-二级-skill-检索引擎) | 阶段 2 | [Skill 复用、动态创建与多智能体协作](./phase_2_skill_reuse_creation_multi_agent.md) |
| [6.2 Skill 命中解释器](../implementation_framework_core_function_requirements.md#62-skill-命中解释器) | 阶段 2 | [Skill 复用、动态创建与多智能体协作](./phase_2_skill_reuse_creation_multi_agent.md) |
| [6.3 关系图谱与依赖可视化](../implementation_framework_core_function_requirements.md#63-关系图谱与依赖可视化) | 阶段 2、阶段 3 | [阶段 2](./phase_2_skill_reuse_creation_multi_agent.md)、[阶段 3](./phase_3_asset_persistence_personal_space.md) |
| [7.1 二级 Skill 正式对象](../implementation_framework_core_function_requirements.md#71-二级-skill-正式对象) | 阶段 2 | [Skill 复用、动态创建与多智能体协作](./phase_2_skill_reuse_creation_multi_agent.md) |
| [7.2 二级 Skill 执行引擎](../implementation_framework_core_function_requirements.md#72-二级-skill-执行引擎) | 阶段 2 | [Skill 复用、动态创建与多智能体协作](./phase_2_skill_reuse_creation_multi_agent.md) |
| [7.3 二级 Skill 创建引擎](../implementation_framework_core_function_requirements.md#73-二级-skill-创建引擎) | 阶段 2 | [Skill 复用、动态创建与多智能体协作](./phase_2_skill_reuse_creation_multi_agent.md) |
| [8.1 Skill Registry](../implementation_framework_core_function_requirements.md#81-skill-registry) | 阶段 2 | [Skill 复用、动态创建与多智能体协作](./phase_2_skill_reuse_creation_multi_agent.md) |
| [8.2 Skill 执行引擎](../implementation_framework_core_function_requirements.md#82-skill-执行引擎) | 阶段 2 | [Skill 复用、动态创建与多智能体协作](./phase_2_skill_reuse_creation_multi_agent.md) |
| [8.3 一级 Skill 依赖解析](../implementation_framework_core_function_requirements.md#83-一级-skill-依赖解析) | 阶段 2 | [Skill 复用、动态创建与多智能体协作](./phase_2_skill_reuse_creation_multi_agent.md) |
| [8.4 远程检索与安装](../implementation_framework_core_function_requirements.md#84-远程检索与安装) | 阶段 2 | [Skill 复用、动态创建与多智能体协作](./phase_2_skill_reuse_creation_multi_agent.md) |
| [8.5 本地创建一级 Skill](../implementation_framework_core_function_requirements.md#85-本地创建一级-skill) | 阶段 2 | [Skill 复用、动态创建与多智能体协作](./phase_2_skill_reuse_creation_multi_agent.md) |
| [8.6 注册与入库](../implementation_framework_core_function_requirements.md#86-注册与入库) | 阶段 2、阶段 3 | [阶段 2](./phase_2_skill_reuse_creation_multi_agent.md)、[阶段 3](./phase_3_asset_persistence_personal_space.md) |
| [8.7 Skill 质量校验](../implementation_framework_core_function_requirements.md#87-skill-质量校验) | 阶段 2、阶段 4 | [阶段 2](./phase_2_skill_reuse_creation_multi_agent.md)、[阶段 4](./phase_4_market_governance_distribution.md) |
| [8.8 Skill 自我改进](../implementation_framework_core_function_requirements.md#88-skill-自我改进) | 阶段 6 | [反馈、记忆、推荐与自学习闭环](./phase_6_memory_feedback_learning.md) |
| [8.9 Skill 生命周期管理](../implementation_framework_core_function_requirements.md#89-skill-生命周期管理) | 阶段 3、阶段 4 | [阶段 3](./phase_3_asset_persistence_personal_space.md)、[阶段 4](./phase_4_market_governance_distribution.md) |
| [9.1 统一 Run 对象](../implementation_framework_core_function_requirements.md#91-统一-run-对象) | 阶段 1 | [Run 主线与 Plan 可控闭环](./phase_1_run_and_plan_control.md) |
| [9.2 RunState / RunStage 状态机](../implementation_framework_core_function_requirements.md#92-runstate--runstage-状态机) | 阶段 1 | [Run 主线与 Plan 可控闭环](./phase_1_run_and_plan_control.md) |
| [9.3 RunCheckpoint 恢复点](../implementation_framework_core_function_requirements.md#93-runcheckpoint-恢复点) | 阶段 1、阶段 5 | [阶段 1](./phase_1_run_and_plan_control.md)、[阶段 5](./phase_5_scheduler_recovery_observability.md) |
| [9.4 RunEvent 事件流](../implementation_framework_core_function_requirements.md#94-runevent-事件流) | 阶段 1 | [Run 主线与 Plan 可控闭环](./phase_1_run_and_plan_control.md) |
| [9.5 Run Summary / Post-run Reflection](../implementation_framework_core_function_requirements.md#95-run-summary--post-run-reflection) | 阶段 3 | [结果沉淀、资产保存与个人空间](./phase_3_asset_persistence_personal_space.md) |
| [9.6 经验驱动的自我学习闭环](../implementation_framework_core_function_requirements.md#96-经验驱动的自我学习闭环) | 阶段 6 | [反馈、记忆、推荐与自学习闭环](./phase_6_memory_feedback_learning.md) |
| [9.7 运行总结驱动的记忆回写](../implementation_framework_core_function_requirements.md#97-运行总结驱动的记忆回写) | 阶段 6 | [反馈、记忆、推荐与自学习闭环](./phase_6_memory_feedback_learning.md) |
| [9.8 RunEnvironment 执行环境绑定](../implementation_framework_core_function_requirements.md#98-runenvironment-执行环境绑定) | 阶段 1 | [Run 主线与 Plan 可控闭环](./phase_1_run_and_plan_control.md) |
| [9.9 Run 级环境复现与隔离](../implementation_framework_core_function_requirements.md#99-run-级环境复现与隔离) | 阶段 1 | [Run 主线与 Plan 可控闭环](./phase_1_run_and_plan_control.md) |
| [10.1 planner / resolver / creator / executor 分层](../implementation_framework_core_function_requirements.md#101-planner--resolver--creator--executor-分层) | 阶段 2 | [Skill 复用、动态创建与多智能体协作](./phase_2_skill_reuse_creation_multi_agent.md) |
| [10.2 Coordinator / SubAgentTask](../implementation_framework_core_function_requirements.md#102-coordinator--subagenttask) | 阶段 2 | [Skill 复用、动态创建与多智能体协作](./phase_2_skill_reuse_creation_multi_agent.md) |
| [10.3 角色协议与阶段可视化](../implementation_framework_core_function_requirements.md#103-角色协议与阶段可视化) | 阶段 2 | [Skill 复用、动态创建与多智能体协作](./phase_2_skill_reuse_creation_multi_agent.md) |
| [11.1 Task/Chat 持久化](../implementation_framework_core_function_requirements.md#111-taskchat-持久化) | 阶段 1 | [Run 主线与 Plan 可控闭环](./phase_1_run_and_plan_control.md) |
| [11.2 Run 级审计](../implementation_framework_core_function_requirements.md#112-run-级审计) | 阶段 1 | [Run 主线与 Plan 可控闭环](./phase_1_run_and_plan_control.md) |
| [11.3 能力关系追踪](../implementation_framework_core_function_requirements.md#113-能力关系追踪) | 阶段 2、阶段 3 | [阶段 2](./phase_2_skill_reuse_creation_multi_agent.md)、[阶段 3](./phase_3_asset_persistence_personal_space.md) |
| [11.4 轨迹查询 API](../implementation_framework_core_function_requirements.md#114-轨迹查询-api) | 阶段 1 | [Run 主线与 Plan 可控闭环](./phase_1_run_and_plan_control.md) |
| [11.4 轨迹查询 API（重复定义）](../implementation_framework_core_function_requirements.md#114-轨迹查询-api-1) | 阶段 1 | [Run 主线与 Plan 可控闭环](./phase_1_run_and_plan_control.md) |
| [12.1 Artifact 产物系统](../implementation_framework_core_function_requirements.md#121-artifact-产物系统) | 阶段 3 | [结果沉淀、资产保存与个人空间](./phase_3_asset_persistence_personal_space.md) |
| [12.2 关系图谱与依赖可视化](../implementation_framework_core_function_requirements.md#122-关系图谱与依赖可视化) | 阶段 3 | [结果沉淀、资产保存与个人空间](./phase_3_asset_persistence_personal_space.md) |
| [13.1 保存为个人二级 Skill 资产](../implementation_framework_core_function_requirements.md#131-保存为个人二级-skill-资产) | 阶段 3 | [结果沉淀、资产保存与个人空间](./phase_3_asset_persistence_personal_space.md) |
| [13.2 个人空间一级/二级 Skill 管理](../implementation_framework_core_function_requirements.md#132-个人空间一级二级-skill-管理) | 阶段 3 | [结果沉淀、资产保存与个人空间](./phase_3_asset_persistence_personal_space.md) |
| [14.1 市场发布](../implementation_framework_core_function_requirements.md#141-市场发布) | 阶段 4 | [市场流通、发布治理与可信信息](./phase_4_market_governance_distribution.md) |
| [14.2 市场浏览与安装](../implementation_framework_core_function_requirements.md#142-市场浏览与安装) | 阶段 4 | [市场流通、发布治理与可信信息](./phase_4_market_governance_distribution.md) |
| [14.3 市场治理](../implementation_framework_core_function_requirements.md#143-市场治理) | 阶段 4 | [市场流通、发布治理与可信信息](./phase_4_market_governance_distribution.md) |
| [14.4 市场可信信息展示](../implementation_framework_core_function_requirements.md#144-市场可信信息展示) | 阶段 4 | [市场流通、发布治理与可信信息](./phase_4_market_governance_distribution.md) |
| [15.1 定时任务定义与存储](../implementation_framework_core_function_requirements.md#151-定时任务定义与存储) | 阶段 5 | [定时任务、运行历史与失败恢复](./phase_5_scheduler_recovery_observability.md) |
| [15.2 Scheduler 触发执行](../implementation_framework_core_function_requirements.md#152-scheduler-触发执行) | 阶段 5 | [定时任务、运行历史与失败恢复](./phase_5_scheduler_recovery_observability.md) |
| [15.3 任务控制](../implementation_framework_core_function_requirements.md#153-任务控制) | 阶段 5 | [定时任务、运行历史与失败恢复](./phase_5_scheduler_recovery_observability.md) |
| [15.4 失败恢复机制](../implementation_framework_core_function_requirements.md#154-失败恢复机制) | 阶段 5 | [定时任务、运行历史与失败恢复](./phase_5_scheduler_recovery_observability.md) |
| [16.1 结果反馈采集](../implementation_framework_core_function_requirements.md#161-结果反馈采集) | 阶段 6 | [反馈、记忆、推荐与自学习闭环](./phase_6_memory_feedback_learning.md) |
| [16.2 推荐与排序](../implementation_framework_core_function_requirements.md#162-推荐与排序) | 阶段 6 | [反馈、记忆、推荐与自学习闭环](./phase_6_memory_feedback_learning.md) |
| [16.3 主动召回与推荐解释](../implementation_framework_core_function_requirements.md#163-主动召回与推荐解释) | 阶段 6 | [反馈、记忆、推荐与自学习闭环](./phase_6_memory_feedback_learning.md) |
| [17.1 第三方依赖治理](../implementation_framework_core_function_requirements.md#171-第三方依赖治理) | 阶段 4 | [市场流通、发布治理与可信信息](./phase_4_market_governance_distribution.md) |
| [18.1 单元/服务测试](../implementation_framework_core_function_requirements.md#181-单元服务测试) | 全阶段 | [整体实施规划](./overall_implementation_plan.md) |
| [18.2 端到端闭环验证](../implementation_framework_core_function_requirements.md#182-端到端闭环验证) | 阶段 3、阶段 5、阶段 6 | [阶段 3](./phase_3_asset_persistence_personal_space.md)、[阶段 5](./phase_5_scheduler_recovery_observability.md)、[阶段 6](./phase_6_memory_feedback_learning.md) |

