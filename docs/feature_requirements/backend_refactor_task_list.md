# 后端改造清单

> 所有任务均通过相对路径链接回需求文档：[`implementation_framework_core_function_requirements.md`](./implementation_framework_core_function_requirements.md)

## 1. orchestration / run

- [ ] 统一所有入口收口到 `Run` 主线，整理 chat / skill / market / scheduler / create 的适配层；参考 [`Run 入口统一收口`](./implementation_framework_core_function_requirements.md#11-run-入口统一收口)
- [ ] 为 `Run` 绑定独立执行环境，补齐环境快照、权限边界和恢复上下文；参考 [`Run 级环境复现与隔离`](./implementation_framework_core_function_requirements.md#12-run-级环境复现与隔离)
- [ ] 补齐 `RunState` / `RunStage` 状态机与状态流转记录；参考 [`RunState / RunStage 状态机`](./implementation_framework_core_function_requirements.md#92-runstate--runstage-状态机)
- [ ] 增加 `RunCheckpoint` 保存与恢复逻辑；参考 [`RunCheckpoint 恢复点`](./implementation_framework_core_function_requirements.md#93-runcheckpoint-恢复点)
- [ ] 落地 `RunEvent` 事件流存储与查询；参考 [`RunEvent 事件流`](./implementation_framework_core_function_requirements.md#94-runevent-事件流)
- [ ] 把 run summary / reflection 生成接入 run 结束链路；参考 [`Run Summary / Post-run Reflection`](./implementation_framework_core_function_requirements.md#95-run-summary--post-run-reflection)
- [ ] 建立经验驱动的学习闭环调度与记忆回写入口；参考 [`经验驱动的自我学习闭环`](./implementation_framework_core_function_requirements.md#96-经验驱动的自我学习闭环)、[`运行总结驱动的记忆回写`](./implementation_framework_core_function_requirements.md#97-运行总结驱动的记忆回写)

## 2. orchestration / api

- [ ] 强化 `chat_service.py` 的会话创建、消息流转、流式返回、会话恢复接口；参考 [`会话创建`](./implementation_framework_core_function_requirements.md#11-会话创建)、[`消息流转`](./implementation_framework_core_function_requirements.md#12-消息流转)、[`流式返回`](./implementation_framework_core_function_requirements.md#13-流式返回)、[`会话恢复`](./implementation_framework_core_function_requirements.md#14-会话恢复)
- [ ] 将用户记忆、资产记忆、画像读取与写回统一纳入 `chat_service.py` / `run_service.py`；参考 [`User Memory`](./implementation_framework_core_function_requirements.md#22-user-memory)、[`Asset Memory`](./implementation_framework_core_function_requirements.md#23-asset-memory)、[`用户画像与人格连续性`](./implementation_framework_core_function_requirements.md#25-用户画像与人格连续性)
- [ ] 在 `run_service.py` 中补齐 run 创建、结果聚合、保存资产、总结写回等能力；参考 [`统一 Run 对象`](./implementation_framework_core_function_requirements.md#91-统一-run-对象)、[`保存为个人二级 Skill 资产`](./implementation_framework_core_function_requirements.md#131-保存为个人二级-skill-资产)
- [ ] 完善 `asset_models.py`、`market_models.py` 的资产 / 市场对象管理；参考 [`二级 Skill 正式对象`](./implementation_framework_core_function_requirements.md#71-二级-skill-正式对象)、[`市场发布`](./implementation_framework_core_function_requirements.md#141-市场发布)
- [ ] 补全 `store.py` 的资产、市场、生命周期和发布治理写入；参考 [`注册与入库`](./implementation_framework_core_function_requirements.md#86-注册与入库)、[`Skill 生命周期管理`](./implementation_framework_core_function_requirements.md#89-skill-生命周期管理)、[`市场治理`](./implementation_framework_core_function_requirements.md#143-市场治理)

## 3. orchestration / runtime

- [ ] 为 `sandbox/*` 与 `daytona/*` 增加 run 级环境创建、恢复和隔离接口；参考 [`RunEnvironment 执行环境绑定`](./implementation_framework_core_function_requirements.md#98-runenvironment-执行环境绑定)、[`Run 级环境复现与隔离`](./implementation_framework_core_function_requirements.md#99-run-级环境复现与隔离)
- [ ] 让 `runtime/tools/skill_engine_tool.py` 统一对接一级 / 二级 Skill 执行；参考 [`一级 Skill 执行引擎`](./implementation_framework_core_function_requirements.md#82-skill-执行引擎)、[`二级 Skill 执行引擎`](./implementation_framework_core_function_requirements.md#72-二级-skill-执行引擎)
- [ ] 在 `workflow/skill_resolution.py` 中补齐依赖树展开、冲突检测和缺失补齐；参考 [`一级 Skill 依赖解析`](./implementation_framework_core_function_requirements.md#83-一级-skill-依赖解析)
- [ ] 在 `scheduler.py` 中补齐 schedule 存储、触发、控制与恢复策略；参考 [`定时任务定义与存储`](./implementation_framework_core_function_requirements.md#151-定时任务定义与存储)、[`Scheduler 触发执行`](./implementation_framework_core_function_requirements.md#152-scheduler-触发执行)、[`任务控制`](./implementation_framework_core_function_requirements.md#153-任务控制)、[`失败恢复机制`](./implementation_framework_core_function_requirements.md#154-失败恢复机制)
- [ ] 在 `run/coordinator.py`、`run/subtasks.py` 中补齐 coordinator / subtask 任务分发与汇总；参考 [`Coordinator / SubAgentTask`](./implementation_framework_core_function_requirements.md#102-coordinator--subagenttask)

## 4. business_logic

- [ ] 完善 `planner.py` 的需求解析、计划生成、确认点与重规划输入；参考 [`需求解析与参数抽取`](./implementation_framework_core_function_requirements.md#31-需求解析与参数抽取)、[`执行计划生成`](./implementation_framework_core_function_requirements.md#41-执行计划生成)、[`计划确认与打回机制`](./implementation_framework_core_function_requirements.md#51-计划确认与打回机制)、[`计划编辑与重规划`](./implementation_framework_core_function_requirements.md#52-计划编辑与重规划)
- [ ] 在 `normalize.py` / `synthesizer.py` 中补齐结构化需求、总结、记忆 pack、反馈闭环能力；参考 [`需求解析与参数抽取`](./implementation_framework_core_function_requirements.md#31-需求解析与参数抽取)、[`运行总结与复用建议生成`](./implementation_framework_core_function_requirements.md#42-运行总结与复用建议生成)、[`记忆检索与注入`](./implementation_framework_core_function_requirements.md#26-记忆检索与注入)
- [ ] 强化 `skill_router.py` 的检索、解释、推荐与主动召回；参考 [`二级 Skill 检索引擎`](./implementation_framework_core_function_requirements.md#61-二级-skill-检索引擎)、[`Skill 命中解释器`](./implementation_framework_core_function_requirements.md#62-skill-命中解释器)、[`主动记忆召回`](./implementation_framework_core_function_requirements.md#24-主动记忆召回)、[`推荐与排序`](./implementation_framework_core_function_requirements.md#162-推荐与排序)

## 5. data_ingest / skill_registry

- [ ] 为 `registry.py` / `parser.py` / `factory.py` 补齐一级 Skill 注册、扫描、解析和工厂链路；参考 [`Skill Registry`](./implementation_framework_core_function_requirements.md#81-skill-registry)
- [ ] 扩展 `sources/*`、`sources/manager.py` 的远程检索、安装、重试与回退；参考 [`远程检索与安装`](./implementation_framework_core_function_requirements.md#84-远程检索与安装)
- [ ] 新增 `validator.py` 做 Skill 质量校验门禁；参考 [`Skill 质量校验`](./implementation_framework_core_function_requirements.md#87-skill-质量校验)

## 6. audit_trace

- [ ] 统一 `run_store.py` 的 run / event / checkpoint / artifact / relation 查询与回放；参考 [`Run 级审计`](./implementation_framework_core_function_requirements.md#112-run-级审计)、[`能力关系追踪`](./implementation_framework_core_function_requirements.md#113-能力关系追踪)、[`Artifact 产物系统`](./implementation_framework_core_function_requirements.md#121-artifact-产物系统)
- [ ] 扩展 `public_api.py` 提供轨迹详情聚合接口；参考 [`轨迹查询 API`](./implementation_framework_core_function_requirements.md#114-轨迹查询-api)
- [ ] 为 `store/*` 增加 session / task / feedback / memory 回写存储；参考 [`Task/Chat 持久化`](./implementation_framework_core_function_requirements.md#111-taskchat-持久化)、[`结果反馈采集`](./implementation_framework_core_function_requirements.md#161-结果反馈采集)、[`经验记忆回写`](./implementation_framework_core_function_requirements.md#164-经验记忆回写)
