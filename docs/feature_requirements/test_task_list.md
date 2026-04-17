# 测试清单

> 所有任务均通过相对路径链接回需求文档：[`implementation_framework_core_function_requirements.md`](./implementation_framework_core_function_requirements.md)

## 1. Run 主线与状态机

- [ ] 新增测试覆盖所有入口最终收口到 `Run` 的路径；参考 [`Run 入口统一收口`](./implementation_framework_core_function_requirements.md#11-run-入口统一收口)、[`统一 Run 对象`](./implementation_framework_core_function_requirements.md#91-统一-run-对象)
- [ ] 新增测试覆盖 `RunState` / `RunStage` 的状态迁移、暂停、恢复、失败、结束；参考 [`RunState / RunStage 状态机`](./implementation_framework_core_function_requirements.md#92-runstate--runstage-状态机)
- [ ] 新增测试覆盖 `RunCheckpoint` 的保存与恢复；参考 [`RunCheckpoint 恢复点`](./implementation_framework_core_function_requirements.md#93-runcheckpoint-恢复点)
- [ ] 新增测试覆盖 `RunEvent` 事件顺序、增量流和回放；参考 [`RunEvent 事件流`](./implementation_framework_core_function_requirements.md#94-runevent-事件流)
- [ ] 新增测试覆盖 `RunEnvironment` 绑定、快照、恢复和隔离；参考 [`RunEnvironment 执行环境绑定`](./implementation_framework_core_function_requirements.md#98-runenvironment-执行环境绑定)、[`Run 级环境复现与隔离`](./implementation_framework_core_function_requirements.md#99-run-级环境复现与隔离)

## 2. 会话、消息与流式输出

- [ ] 新增测试覆盖会话创建、历史会话恢复、标题与初始消息写入；参考 [`会话创建`](./implementation_framework_core_function_requirements.md#11-会话创建)、[`会话恢复`](./implementation_framework_core_function_requirements.md#14-会话恢复)
- [ ] 新增测试覆盖消息落库、顺序排序、系统 / 工具 / 错误消息混合渲染；参考 [`消息流转`](./implementation_framework_core_function_requirements.md#12-消息流转)
- [ ] 新增测试覆盖 SSE / WebSocket 流式返回、中断续传和断流不丢失已输出内容；参考 [`流式返回`](./implementation_framework_core_function_requirements.md#13-流式返回)

## 3. 需求、计划与协同

- [ ] 新增测试覆盖需求解析、参数抽取、缺参追问；参考 [`需求解析与参数抽取`](./implementation_framework_core_function_requirements.md#31-需求解析与参数抽取)
- [ ] 新增测试覆盖计划生成、计划确认、计划打回、计划编辑和重规划；参考 [`执行计划生成`](./implementation_framework_core_function_requirements.md#41-执行计划生成)、[`计划确认与打回机制`](./implementation_framework_core_function_requirements.md#51-计划确认与打回机制)、[`计划编辑与重规划`](./implementation_framework_core_function_requirements.md#52-计划编辑与重规划)
- [ ] 新增测试覆盖 coordinator / subtask 的拆分、分发、汇总和阶段可视化数据；参考 [`Coordinator / SubAgentTask`](./implementation_framework_core_function_requirements.md#102-coordinator--subagenttask)、[`角色协议与阶段可视化`](./implementation_framework_core_function_requirements.md#103-角色协议与阶段可视化)

## 4. 记忆与推荐

- [ ] 新增测试覆盖 session memory、user memory、asset memory 的读取与写回；参考 [`Session Memory`](./implementation_framework_core_function_requirements.md#21-session-memory)、[`User Memory`](./implementation_framework_core_function_requirements.md#22-user-memory)、[`Asset Memory`](./implementation_framework_core_function_requirements.md#23-asset-memory)
- [ ] 新增测试覆盖主动召回、记忆注入和默认参与决策；参考 [`主动记忆召回`](./implementation_framework_core_function_requirements.md#24-主动记忆召回)、[`记忆检索与注入`](./implementation_framework_core_function_requirements.md#26-记忆检索与注入)、[`记忆默认参与决策`](./implementation_framework_core_function_requirements.md#27-记忆默认参与决策)
- [ ] 新增测试覆盖 skill 检索、命中解释、推荐排序和推荐解释；参考 [`二级 Skill 检索引擎`](./implementation_framework_core_function_requirements.md#61-二级-skill-检索引擎)、[`Skill 命中解释器`](./implementation_framework_core_function_requirements.md#62-skill-命中解释器)、[`推荐与排序`](./implementation_framework_core_function_requirements.md#162-推荐与排序)、[`主动召回与推荐解释`](./implementation_framework_core_function_requirements.md#163-主动召回与推荐解释)

## 5. Skill、资产与市场

- [ ] 新增测试覆盖一级 Skill 注册、依赖解析、远程安装、本地创建和生命周期状态迁移；参考 [`Skill Registry`](./implementation_framework_core_function_requirements.md#81-skill-registry)、[`一级 Skill 依赖解析`](./implementation_framework_core_function_requirements.md#83-一级-skill-依赖解析)、[`远程检索与安装`](./implementation_framework_core_function_requirements.md#84-远程检索与安装)、[`本地创建一级 Skill`](./implementation_framework_core_function_requirements.md#85-本地创建一级-skill)、[`Skill 生命周期管理`](./implementation_framework_core_function_requirements.md#89-skill-生命周期管理)
- [ ] 新增测试覆盖二级 Skill 正式对象创建、执行引擎、创建引擎和质量校验；参考 [`二级 Skill 正式对象`](./implementation_framework_core_function_requirements.md#71-二级-skill-正式对象)、[`二级 Skill 执行引擎`](./implementation_framework_core_function_requirements.md#72-二级-skill-执行引擎)、[`二级 Skill 创建引擎`](./implementation_framework_core_function_requirements.md#73-二级-skill-创建引擎)、[`Skill 质量校验`](./implementation_framework_core_function_requirements.md#87-skill-质量校验)
- [ ] 新增测试覆盖资产保存、资产管理、市场发布、市场安装、市场治理和可信信息展示；参考 [`保存为个人二级 Skill 资产`](./implementation_framework_core_function_requirements.md#131-保存为个人二级-skill-资产)、[`个人空间一级/二级 Skill 管理`](./implementation_framework_core_function_requirements.md#132-个人空间一级二级-skill-管理)、[`市场发布`](./implementation_framework_core_function_requirements.md#141-市场发布)、[`市场浏览与安装`](./implementation_framework_core_function_requirements.md#142-市场浏览与安装)、[`市场治理`](./implementation_framework_core_function_requirements.md#143-市场治理)、[`市场可信信息展示`](./implementation_framework_core_function_requirements.md#144-市场可信信息展示)

## 6. 调度、反馈与审计

- [ ] 新增测试覆盖定时任务定义、触发、控制和失败恢复；参考 [`定时任务定义与存储`](./implementation_framework_core_function_requirements.md#151-定时任务定义与存储)、[`Scheduler 触发执行`](./implementation_framework_core_function_requirements.md#152-scheduler-触发执行)、[`任务控制`](./implementation_framework_core_function_requirements.md#153-任务控制)、[`失败恢复机制`](./implementation_framework_core_function_requirements.md#154-失败恢复机制)
- [ ] 新增测试覆盖结果反馈采集、反馈按对象类型聚合；参考 [`结果反馈采集`](./implementation_framework_core_function_requirements.md#161-结果反馈采集)
- [ ] 新增测试覆盖 Run 级审计、能力关系追踪和轨迹查询 API；参考 [`Run 级审计`](./implementation_framework_core_function_requirements.md#112-run-级审计)、[`能力关系追踪`](./implementation_framework_core_function_requirements.md#113-能力关系追踪)、[`轨迹查询 API`](./implementation_framework_core_function_requirements.md#114-轨迹查询-api)
- [ ] 新增端到端闭环测试，覆盖“输入目标 -> 保存资产 -> 发布 -> 安装 -> 定时运行 -> 审计”；参考 [`端到端闭环验证`](./implementation_framework_core_function_requirements.md#182-端到端闭环验证)
