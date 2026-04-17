# 阶段 3：结果沉淀、资产保存与个人空间

## 阶段目标

在 [阶段 2](./phase_2_skill_reuse_creation_multi_agent.md) 能复用和创建二级 Skill 的基础上，把一次成功执行沉淀成可预览、可编辑、可管理、可再次运行的个人资产。阶段 3 的重点是把“跑完一次”变成“可以长期复用”。

## 阶段交付给用户的结果

- run 完成后能看到结构化总结、运行结果和复用建议
- 如果本次执行形成新二级 Skill，可以保存到个人空间
- 保存前可以预览并编辑名称、描述、依赖和适用场景
- 个人空间可以统一管理一级 Skill、二级 Skill 和资产状态
- 用户可以查看资产历史效果并再次执行

## 任务 1 生成结构化总结、失败原因和复用建议

[对应需求：4.2 运行总结与复用建议生成](../implementation_framework_core_function_requirements.md#42-运行总结与复用建议生成)、[9.5 Run Summary / Post-run Reflection](../implementation_framework_core_function_requirements.md#95-run-summary--post-run-reflection)

### 这个任务要做什么

把一次 `Run` 的结果、事件、错误和产物汇总成结构化总结，并提炼失败原因、复用建议和后续可优化点。阶段 3 的后续资产保存和推荐，都要依赖这份总结。

### 涉及模块与代码位置

- `modules/business_logic/services/synthesizer.py`
- `modules/business_logic/models/synthesis.py`
- `modules/orchestration/api/run_service.py`
- `modules/audit_trace/store/run_store.py`
- `modules/frontend_client/web/src/components/MyComponent/ResultTemplateRenderer.tsx`

### 各模块具体要做什么

#### `synthesizer.py`

- 从 run result、events、errors、artifacts 中提炼 summary
- 生成失败原因和复用建议
- 输入：run 事件流、产物、错误日志
- 输出：summary、reflection、建议列表
- 交付：结构化总结能力

#### `synthesis.py`

- 定义总结对象、反思对象和建议对象
- 输入：汇总内容
- 输出：标准 summary schema
- 交付：总结数据结构

#### `run_service.py`

- 在 run 完成链路触发 summary 生成
- 输入：`run_id`、执行结果
- 输出：summary 响应
- 交付：run 结束后的总结接口

#### `run_store.py`

- 持久化 summary 和 reflection
- 输入：总结内容、关联 run、时间戳
- 输出：可查询记录
- 交付：总结审计

#### `ResultTemplateRenderer.tsx`

- 在结果页展示总结、失败原因和复用建议
- 输入：summary 数据
- 输出：结果展示 UI
- 交付：总结可视化

### 如何整合这些模块的结果

1. `run_store` 提供完整 run 数据
2. `synthesizer` 生成 summary 和建议
3. `run_service` 对外返回总结结果
4. 前端结果页展示总结并提供保存入口

### 整合后的验收方式

- run 完成后能自动生成总结
- 总结中能看到失败原因和优化方向
- 总结可被后续资产保存流程使用

## 任务 2 将计划、结果、日志、依赖快照和模型输出登记为 Artifact

[对应需求：12.1 Artifact 产物系统](../implementation_framework_core_function_requirements.md#121-artifact-产物系统)

### 这个任务要做什么

把一次执行中的关键输出统一登记成 artifact，包括计划、结果、日志、依赖快照和模型输出。阶段 3 里 artifact 是资产化和审计的中间层。

### 涉及模块与代码位置

- `shared/schemas/assets.py`
- `modules/audit_trace/store/run_store.py`
- `modules/orchestration/api/asset_models.py`
- `modules/orchestration/api/run_service.py`
- `modules/frontend_client/web/src/components/MyComponent/ResultTemplateRenderer.tsx`

### 各模块具体要做什么

#### `shared/schemas/assets.py`

- 定义 artifact 类型、引用和关联字段
- 输入：产物内容、来源 run、类型标签
- 输出：标准 artifact schema
- 交付：产物契约

#### `run_store.py`

- 提供 artifact 写入和查询
- 输入：计划、结果、日志、依赖快照、模型输出
- 输出：artifact 记录、引用关系
- 交付：产物沉淀

#### `asset_models.py`

- 建立 artifact 与 skill / asset 的关系
- 输入：artifact、skill、run
- 输出：关联视图
- 交付：产物关系层

#### `run_service.py`

- 返回 artifact 列表和关键产物入口
- 输入：`run_id`
- 输出：产物视图
- 交付：产物查询接口

### 如何整合这些模块的结果

1. `run_store` 把关键输出标准化为 artifact
2. `asset_models` 让 artifact 能和 skill / asset 关联
3. `run_service` 对前端输出 artifact 列表
4. 前端根据 artifact 类型展示不同内容

### 整合后的验收方式

- 能查到某次 run 的产物列表
- 能从 artifact 回溯到对应 run 和 skill
- 产物类型和来源一致

## 任务 3 将成功 Run 保存为个人二级 Skill 资产

[对应需求：13.1 保存为个人二级 Skill 资产](../implementation_framework_core_function_requirements.md#131-保存为个人二级-skill-资产)、[8.6 注册与入库](../implementation_framework_core_function_requirements.md#86-注册与入库)

### 这个任务要做什么

把一次成功的 run 转成个人二级 Skill 资产，关联源 run、summary、版本、依赖和适用场景。阶段 3 里这一步是“把结果变成资产”的核心。

### 涉及模块与代码位置

- `modules/orchestration/api/run_service.py`
- `modules/orchestration/api/asset_models.py`
- `modules/orchestration/api/store.py`
- `modules/frontend_client/web/src/components/MyComponent/ResultTemplateRenderer.tsx`
- `modules/business_logic/services/synthesizer.py`

### 各模块具体要做什么

#### `run_service.py`

- 生成保存预览
- 把 run 结果转成可保存的资产信息
- 输入：`run_id`、summary、artifact 引用
- 输出：保存草案、预览数据
- 交付：保存前准备

#### `asset_models.py` / `store.py`

- 校验命名、描述、依赖和适用场景
- 创建资产记录并关联 run_id、summary_id、artifact_id
- 输入：保存请求、资产元数据
- 输出：新资产记录、版本号
- 交付：资产保存能力

#### `synthesizer.py`

- 为保存过程提供总结和复用建议
- 输入：run 总结和结果
- 输出：资产化建议和摘要
- 交付：保存依据

#### 前端

- 在结果页提供编辑和保存入口
- 支持用户在保存前调整资产信息

### 如何整合这些模块的结果

1. `synthesizer` 提供可保存摘要
2. `run_service` 组合 run、summary、artifact 形成保存预览
3. `asset_models` / `store` 落库新资产
4. 前端确认后触发保存动作并展示结果

### 整合后的验收方式

- 保存后的资产能再次执行
- 资产可以追溯到原 run 和总结
- 保存前信息可以编辑

## 任务 4 建立个人空间一级/二级 Skill 统一列表与管理操作

[对应需求：13.2 个人空间一级/二级 Skill 管理](../implementation_framework_core_function_requirements.md#132-个人空间一级二级-skill-管理)

### 这个任务要做什么

让个人空间能够统一展示一级 Skill、二级 Skill 和资产记录，并支持搜索、筛选、详情和管理操作。阶段 3 里个人空间是所有资产的主要入口。

### 涉及模块与代码位置

- `modules/frontend_client/web/src/components/MyComponent/LibraryPage.tsx`
- `modules/orchestration/api/asset_models.py`
- `modules/orchestration/api/store.py`
- `modules/data_ingest/skill_registry/registry.py`

### 各模块具体要做什么

#### `LibraryPage.tsx`

- 展示统一资产列表
- 支持查看详情、搜索、筛选和再次执行入口
- 输入：资产列表、筛选条件、分页
- 输出：统一资产视图
- 交付：个人空间主页面

#### `asset_models.py` / `store.py`

- 返回一级/二级统一资产视图
- 提供按类型、状态、来源、版本、标签检索
- 输入：查询条件、资产类型
- 输出：统一列表和详情
- 交付：个人空间数据层

#### `registry.py`

- 补充一级 Skill 元数据
- 让本地/远程一级 Skill 也能被统一展示
- 输入：registry 记录、安装状态
- 输出：可展示的一级 Skill 视图
- 交付：一级 Skill 接入统一列表

### 如何整合这些模块的结果

1. `store` 汇总一级和二级资产
2. `registry` 补齐一级 Skill 元数据
3. `asset_models` 输出统一查询视图
4. `LibraryPage` 用同一数据源展示所有资产

### 整合后的验收方式

- 个人空间可以统一管理一级/二级 Skill
- 用户可以方便查找和再次使用资产
- 列表与详情的信息一致

## 任务 5 支持 Skill 生命周期状态、版本和变更历史

[对应需求：8.9 Skill 生命周期管理](../implementation_framework_core_function_requirements.md#89-skill-生命周期管理)

### 这个任务要做什么

把 Skill 的启用、禁用、升级、废弃、删除等状态和版本历史管理起来，保证资产的变化可追踪、危险操作可确认。阶段 3 中资产不只是“存在”，还要“可治理”。

### 涉及模块与代码位置

- `shared/schemas/assets.py`
- `modules/orchestration/api/store.py`
- `modules/orchestration/api/asset_models.py`
- `modules/frontend_client/web/src/components/MyComponent/LibraryPage.tsx`

### 各模块具体要做什么

#### 共享契约

- 定义生命周期状态和版本字段
- 输入：状态、版本、迁移理由
- 输出：生命周期 schema
- 交付：治理基础字段

#### 存储与 API

- 记录状态迁移和版本变更历史
- 对危险操作要求确认参数
- 输入：状态变更请求、版本更新
- 输出：更新后的资产状态和历史
- 交付：生命周期管理

#### 前端

- 对禁用、废弃、删除等操作提供确认和反馈
- 输入：用户操作、状态变化提示
- 输出：确认后的操作结果
- 交付：安全管理 UI

### 如何整合这些模块的结果

1. `assets.py` 定义状态模型
2. `store` 记录状态历史
3. `asset_models` 对外输出版本与状态
4. `LibraryPage` 提供用户操作入口并展示历史

### 整合后的验收方式

- 状态切换受控且可追踪
- 危险操作不会无提示发生
- 历史变更可查询

## 任务 6 建立资产历史效果与最近运行时间

[对应需求：2.3 Asset Memory](../implementation_framework_core_function_requirements.md#23-asset-memory)

### 这个任务要做什么

为每个资产建立历史效果视图，包括成功率、失败原因、反馈评分和最近运行时间。阶段 3 里这些信息会成为后续推荐和学习的基础。

### 涉及模块与代码位置

- `modules/audit_trace/store/run_store.py`
- `modules/orchestration/api/run_service.py`
- `modules/orchestration/api/asset_models.py`
- `modules/frontend_client/web/src/components/MyComponent/LibraryPage.tsx`

### 各模块具体要做什么

#### `run_store.py`

- 按 asset 聚合历史 run
- 统计成功率和失败原因
- 输入：run 记录、asset 关联、反馈信息
- 输出：效果聚合结果
- 交付：资产历史聚合

#### `run_service.py` / `asset_models.py`

- 输出资产效果指标
- 提供最近运行时间等元数据
- 输入：asset_id、时间窗口
- 输出：指标视图
- 交付：效果查询接口

#### `LibraryPage.tsx`

- 在列表和详情中展示历史效果
- 输入：效果指标、最近运行时间
- 输出：可视化卡片
- 交付：历史效果 UI

### 如何整合这些模块的结果

1. `run_store` 先聚合历史运行数据
2. `asset_models` 把聚合结果包装成资产指标
3. `LibraryPage` 使用统一指标展示效果
4. 用户在个人空间就能理解资产价值

### 整合后的验收方式

- 能查询某个资产的历史效果
- 历史效果可用于后续推荐
- 最近运行时间准确

## 任务 7 生成 skill / asset / run 关系图谱与依赖可视化数据

[对应需求：12.2 关系图谱与依赖可视化](../implementation_framework_core_function_requirements.md#122-关系图谱与依赖可视化)、[6.3 关系图谱与依赖可视化](../implementation_framework_core_function_requirements.md#63-关系图谱与依赖可视化)

### 这个任务要做什么

把 skill、asset 和 run 的关系整理成可视化图谱数据，便于用户理解资产之间的依赖、引用和运行关系。阶段 3 先准备数据和基础展示能力。

### 涉及模块与代码位置

- `modules/audit_trace/store/run_store.py`
- `modules/audit_trace/public_api.py`
- `modules/frontend_client/web/src/components/MyComponent/SkillGraphPage.tsx`
- `modules/frontend_client/web/src/components/MyComponent/LibraryPage.tsx`

### 各模块具体要做什么

#### `run_store.py`

- 生成节点和边：skill、asset、run、artifact、dependency
- 输入：追踪关系、运行结果、资产关联
- 输出：图谱数据源
- 交付：图谱基础数据

#### `public_api.py`

- 返回图谱数据
- 支持依赖树和引用路径查询
- 输入：查询对象、过滤条件
- 输出：节点边数据
- 交付：图谱查询接口

#### 前端

- 在资产详情中展示依赖树
- 后续可扩展为独立图谱页

### 如何整合这些模块的结果

1. `run_store` 生成关系数据
2. `public_api` 输出图谱接口
3. `LibraryPage` 或 `SkillGraphPage` 消费同一套图数据
4. 资产依赖和运行关系在前端统一可见

### 整合后的验收方式

- 用户能看懂资产与 run、依赖、历史之间的关系
- 图谱数据能从后端一致输出
- 前端展示与后端关系索引一致

## 任务 8 记录资产、run、summary、artifact、skill 的双向关系

[对应需求：11.3 能力关系追踪](../implementation_framework_core_function_requirements.md#113-能力关系追踪)

### 这个任务要做什么

把资产、run、summary、artifact 和 skill 之间的双向关系记录下来，保证后续可以从任意一个对象回溯到来源和派生对象。阶段 3 的所有资产治理都需要这层关系索引。

### 涉及模块与代码位置

- `shared/schemas/trace_record.py`
- `modules/audit_trace/store/run_store.py`
- `modules/orchestration/api/store.py`
- `modules/orchestration/api/run_service.py`

### 各模块具体要做什么

#### `trace_record.py`

- 定义 `created_by`、`uses`、`derived_from`、`summarized_by`、`has_artifact` 等关系类型
- 输入：关系边、主体对象、客体对象
- 输出：标准 trace schema
- 交付：关系契约

#### `run_store.py` / `store.py`

- 写入保存和再次执行链路中的关系边
- 允许从资产查 run、从 run 查资产、从 artifact 回溯来源
- 输入：关系数据、对象 ID
- 输出：可查询关系索引
- 交付：双向追踪能力

#### `run_service.py`

- 对外暴露关系查询结果
- 输入：资产 ID、run ID、summary ID
- 输出：关系链路视图
- 交付：关系查询 API

### 如何整合这些模块的结果

1. `trace_record` 定义关系类型
2. `run_store` 和 `store` 写入双向边
3. `run_service` 暴露关系查询
4. 前端可沿着任意对象回溯到来源

### 整合后的验收方式

- 任意资产都能追溯到来源 run
- 任意 run 都能找到对应资产和 summary
- 关系边方向和查询结果一致

## 任务 9 建立覆盖输入目标、保存资产和再次执行的端到端测试

[对应需求：18.2 端到端闭环验证](../implementation_framework_core_function_requirements.md#182-端到端闭环验证)、[18.1 单元/服务测试](../implementation_framework_core_function_requirements.md#181-单元服务测试)

### 这个任务要做什么

打通从输入目标、生成结果、保存为资产、进入个人空间、再次执行到审计回放的完整测试链路。阶段 3 的目标是验证“资产化闭环”真的跑通。

### 涉及模块与代码位置

- `tests/test_phase_6_e2e.py`
- `tests/service/*`
- `tests/audit_trace/*`
- `tests/skill_library/*`

### 各模块具体要做什么

#### 测试覆盖

- 输入目标并生成结果
- 保存为二级 Skill
- 在个人空间中查看并再次执行
- 查询 summary、artifact、asset 和 relation

#### 测试输入输出

- 输入：模拟用户目标、保存请求、再次执行请求
- 输出：端到端断言、状态、关系查询结果
- 交付：资产化闭环测试

### 如何整合这些模块的结果

1. 单元测试覆盖总结、资产、关系和检索逻辑
2. 服务测试覆盖 API 与存储整合
3. E2E 测试覆盖真实业务闭环
4. 失败时能定位是总结、保存还是再次执行出错

### 整合后的验收方式

- 一条业务链路可以从头跑通到尾
- 资产保存和再次执行都有测试保障
- 审计和关系查询能回放整个闭环

## 本阶段不做但要预留的内容

- 市场发布与治理
- 定时任务恢复与运行历史
- 反馈、记忆、推荐和自学习闭环

这些能力会在后续阶段基于本阶段的资产、summary、artifact 和关系数据继续扩展。
