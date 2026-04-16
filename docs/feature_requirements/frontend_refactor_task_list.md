# 前端改造清单

> 所有任务均通过相对路径链接回需求文档：[`implementation_framework_core_function_requirements.md`](./implementation_framework_core_function_requirements.md)

## 1. 会话与聊天页

- [ ] 改造 `ChatPage.tsx`，支持会话创建、历史会话恢复、run 状态展示；参考 [`会话创建`](./implementation_framework_core_function_requirements.md#11-会话创建)、[`会话恢复`](./implementation_framework_core_function_requirements.md#14-会话恢复)、[`统一 Run 对象`](./implementation_framework_core_function_requirements.md#91-统一-run-对象)
- [ ] 改造 `ChatInput.tsx`，支持初始消息、附件、缺参补问和发送前态校验；参考 [`需求解析与参数抽取`](./implementation_framework_core_function_requirements.md#31-需求解析与参数抽取)
- [ ] 改造 `ChatBubble.tsx`，支持流式返回、系统消息、工具消息、错误消息和顺序回放；参考 [`消息流转`](./implementation_framework_core_function_requirements.md#12-消息流转)、[`流式返回`](./implementation_framework_core_function_requirements.md#13-流式返回)

## 2. 计划展示与协同

- [ ] 改造 `PlanCard.tsx`，展示结构化计划、步骤依赖、确认点和重规划状态；参考 [`执行计划生成`](./implementation_framework_core_function_requirements.md#41-执行计划生成)、[`计划确认与打回机制`](./implementation_framework_core_function_requirements.md#51-计划确认与打回机制)、[`计划编辑与重规划`](./implementation_framework_core_function_requirements.md#52-计划编辑与重规划)
- [ ] 改造 `ActionToolbar.tsx`，支持确认、打回、暂停、恢复、终止、手动触发等控制；参考 [`计划确认与打回机制`](./implementation_framework_core_function_requirements.md#51-计划确认与打回机制)、[`任务控制`](./implementation_framework_core_function_requirements.md#153-任务控制)
- [ ] 改造 `BackendRunPage.tsx`，展示 coordinator / subtask 拆分、阶段进度和汇总结果；参考 [`Coordinator / SubAgentTask`](./implementation_framework_core_function_requirements.md#102-coordinator--subagenttask)、[`角色协议与阶段可视化`](./implementation_framework_core_function_requirements.md#103-角色协议与阶段可视化)

## 3. 运行历史与审计

- [ ] 改造 `TrackingAuditPage.tsx`，展示 run 详情、事件流、checkpoint、artifact 和能力关系；参考 [`RunEvent 事件流`](./implementation_framework_core_function_requirements.md#94-runevent-事件流)、[`Run 级审计`](./implementation_framework_core_function_requirements.md#112-run-级审计)、[`轨迹查询 API`](./implementation_framework_core_function_requirements.md#114-轨迹查询-api)
- [ ] 增加阶段级时间线组件或在现有详情页中补足阶段进度视图；参考 [`阶段级可观测时间线`](./implementation_framework_core_function_requirements.md#95-阶段级可观测时间线)
- [ ] 在审计页补充 run / session / artifact 的跳转与回放入口；参考 [`Task/Chat 持久化`](./implementation_framework_core_function_requirements.md#111-taskchat-持久化)、[`Artifact 产物系统`](./implementation_framework_core_function_requirements.md#121-artifact-产物系统)

## 4. 资产与技能管理

- [ ] 改造 `LibraryPage.tsx`，统一管理一级 Skill / 二级 Skill / 资产状态、来源、版本和生命周期；参考 [`个人空间一级/二级 Skill 管理`](./implementation_framework_core_function_requirements.md#132-个人空间一级二级-skill-管理)、[`Skill 生命周期管理`](./implementation_framework_core_function_requirements.md#89-skill-生命周期管理)
- [ ] 增加或改造资产详情区域，支持查看 run 源、总结、历史效果和可再次执行入口；参考 [`保存为个人二级 Skill 资产`](./implementation_framework_core_function_requirements.md#131-保存为个人二级-skill-资产)、[`Asset Memory`](./implementation_framework_core_function_requirements.md#23-asset-memory)
- [ ] 改造 `CapabilityInfo.tsx`，展示 skill 命中原因、未命中原因、替代建议和推荐解释；参考 [`Skill 命中解释器`](./implementation_framework_core_function_requirements.md#62-skill-命中解释器)、[`主动召回与推荐解释`](./implementation_framework_core_function_requirements.md#163-主动召回与推荐解释)

## 5. 市场与治理

- [ ] 改造 `MarketPage.tsx`，支持市场浏览、搜索、筛选、详情、安装和可信信息展示；参考 [`市场浏览与安装`](./implementation_framework_core_function_requirements.md#142-市场浏览与安装)、[`市场可信信息展示`](./implementation_framework_core_function_requirements.md#144-市场可信信息展示)
- [ ] 增加市场治理提示区，展示审核状态、风险提示、重复检测和来源追踪；参考 [`市场治理`](./implementation_framework_core_function_requirements.md#143-市场治理)
- [ ] 在市场页和资产页补充“发布到市场”入口及发布结果反馈；参考 [`市场发布`](./implementation_framework_core_function_requirements.md#141-市场发布)

## 6. 结果与反馈

- [ ] 改造 `ResultTemplateRenderer.tsx`，支持结构化结果、保存资产、反馈采集和总结展示；参考 [`运行总结 / Post-run Reflection`](./implementation_framework_core_function_requirements.md#95-run-summary--post-run-reflection)、[`保存为个人二级 Skill 资产`](./implementation_framework_core_function_requirements.md#131-保存为个人二级-skill-资产)、[`结果反馈采集`](./implementation_framework_core_function_requirements.md#161-结果反馈采集)
- [ ] 改造 `FeedbackContext.tsx`，支持 run / skill / market 三类反馈挂载与提交；参考 [`结果反馈采集`](./implementation_framework_core_function_requirements.md#161-结果反馈采集)
- [ ] 在结果页补充复用建议、推荐结果和后续动作入口；参考 [`运行总结与复用建议生成`](./implementation_framework_core_function_requirements.md#42-运行总结与复用建议生成)、[`推荐与排序`](./implementation_framework_core_function_requirements.md#162-推荐与排序)
