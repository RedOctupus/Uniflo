# 阶段 5：定时任务、运行历史与失败恢复

## 阶段目标

在 [阶段 1](./phase_1_run_and_plan_control.md) 的 `Run` 基础和 [阶段 3](./phase_3_asset_persistence_personal_space.md) 的个人资产基础上，让用户可以基于 Skill 创建定时任务，并查看每次运行历史、失败原因和恢复结果。阶段 5 的重点是把资产变成可长期运行、可恢复的任务。

## 阶段交付给用户的结果

- 用户可以基于 Skill 创建周期任务
- 用户可以查看定时任务列表、状态、下次运行时间和最近结果
- 用户可以暂停、恢复、删除、手动触发任务
- 每次触发都会产生标准 `Run`
- 失败时可以看到原因，并支持重试或恢复

## 任务 1 定义并存储周期规则、时区和目标任务

[对应需求：15.1 定时任务定义与存储](../implementation_framework_core_function_requirements.md#151-定时任务定义与存储)

### 这个任务要做什么

建立定时任务的基础数据结构，保存周期规则、时区、目标 Skill 或 Run、状态和下次触发时间。阶段 5 的所有调度能力都建立在这个任务定义之上。

### 涉及模块与代码位置

- `shared/schemas/background_jobs.py`
- `modules/orchestration/run/scheduler.py`
- `modules/orchestration/api/store.py`
- `modules/orchestration/api/job_models.py`
- `modules/orchestration/api/api.py`
- `modules/frontend_client/web/src/components/MyComponent/SettingsPage.tsx`
- `modules/frontend_client/web/src/components/MyComponent/ActionToolbar.tsx`

### 各模块具体要做什么

#### `shared/schemas/background_jobs.py`

- 定义 `schedule`、`timezone`、`target`、`status`、`retry policy`
- 输入：周期表达式、目标对象、重试配置
- 输出：统一任务 schema
- 交付：定时任务契约

#### `scheduler.py`

- 计算 `next_run_at`
- 维护任务启停状态
- 输入：调度规则、当前时间、任务状态
- 输出：下一次触发时间、是否可执行
- 交付：调度规则引擎

#### `store.py`

- 保存配置和状态
- 记录历史运行入口
- 输入：调度对象、状态迁移、触发记录
- 输出：可查询的任务配置和历史
- 交付：任务持久化

#### `job_models.py`

- 提供任务表单、列表和详情的数据模型
- 输入：调度配置、任务状态
- 输出：前端可消费的 job 视图
- 交付：API 数据结构

#### 前端

- `SettingsPage.tsx` 提供创建表单和参数编辑
- `ActionToolbar.tsx` 提供启停、触发和删除入口
- 输入：任务列表、表单数据、状态信息
- 输出：调度管理 UI
- 交付：任务管理交互界面

### 如何整合这些模块的结果

1. `SettingsPage` 录入调度配置并提交给 API
2. `background_jobs` 和 `job_models` 统一表示任务结构
3. `scheduler` 计算下一次触发时间并更新状态
4. `store` 持久化配置，前端再从 API 拉取显示

### 整合后的验收方式

- 重启后任务配置不丢失
- 可以看到下次运行时间
- 任务列表和详情使用同一份数据结构

## 任务 2 到点后创建标准 Run 并推进执行

[对应需求：15.2 Scheduler 触发执行](../implementation_framework_core_function_requirements.md#152-scheduler-触发执行)、[9.1 统一 Run 对象](../implementation_framework_core_function_requirements.md#91-统一-run-对象)

### 这个任务要做什么

让 Scheduler 到点后自动创建标准 `Run`，并把调度触发纳入统一执行链路。阶段 5 里调度只是触发方式之一，真正执行仍然要回到 `Run`。

### 涉及模块与代码位置

- `modules/orchestration/run/scheduler.py`
- `modules/orchestration/run/engine.py`
- `modules/orchestration/api/run_service.py`
- `modules/orchestration/skill_runtime/engine.py`
- `modules/orchestration/api/job_models.py`

### 各模块具体要做什么

#### `scheduler.py`

- 扫描到期任务
- 创建 `Run`
- 记录触发信息
- 输入：当前时间、调度配置、任务状态
- 输出：待执行 run、触发事件、下次运行时间
- 交付：调度触发器

#### `run/engine.py`

- 设置 `source` 为 scheduler
- 推进对应目标执行
- 输入：调度触发信息、目标任务、执行上下文
- 输出：标准 `Run`、状态、事件
- 交付：统一执行链路

#### `skill_runtime/engine.py`

- 执行目标 Skill
- 返回结果和错误
- 输入：run 下发的 skill 请求
- 输出：执行结果、步骤日志、异常
- 交付：执行落地

#### `run_service.py` / `job_models.py`

- 让用户可以查询某次调度触发对应的 run
- 输入：`job_id`、`run_id`
- 输出：运行详情和触发状态
- 交付：查询与展示

### 如何整合这些模块的结果

1. `scheduler` 找到到期任务并创建触发事件
2. `run_engine` 将调度触发转成标准 `Run`
3. `skill_runtime` 执行目标能力并返回结果
4. `run_service` 把调度任务和 run 结果连接起来

### 整合后的验收方式

- 定时任务可以自动执行
- 每次触发都能查到对应 `Run`
- 调度触发和执行结果一一对应

## 任务 3 支持暂停、恢复、终止、删除和手动触发

[对应需求：15.3 任务控制](../implementation_framework_core_function_requirements.md#153-任务控制)

### 这个任务要做什么

让用户可以控制定时任务的生命周期，包括暂停、恢复、终止、删除和手动触发。阶段 5 里任务控制必须同步影响 schedule 和 run 两层状态。

### 涉及模块与代码位置

- `modules/orchestration/run/scheduler.py`
- `modules/orchestration/api/run_service.py`
- `modules/orchestration/run/engine.py`
- `modules/orchestration/api/job_models.py`
- `modules/frontend_client/web/src/components/MyComponent/ActionToolbar.tsx`

### 各模块具体要做什么

#### `scheduler.py`

- 接收控制请求
- 更新 schedule 状态
- 输入：暂停、恢复、删除、手动触发命令
- 输出：任务状态变更、控制事件
- 交付：调度控制能力

#### `run_service.py`

- 暴露控制接口
- 输入：任务控制命令、任务 ID、run ID
- 输出：控制结果和状态变化
- 交付：外部控制 API

#### `run/engine.py`

- 对正在执行的 run 发出 pause、cancel、resume
- 输入：控制命令、当前 run 状态
- 输出：run 状态更新、恢复点
- 交付：执行层控制能力

#### `job_models.py`

- 提供任务状态、可执行操作和错误信息模型
- 输入：调度状态、控制结果
- 输出：前端可展示对象
- 交付：控制状态数据

#### 前端

- 根据状态展示可用操作
- 显示操作结果和失败反馈
- 输入：job 状态、run 状态
- 输出：控制按钮和反馈
- 交付：任务控制 UI

### 如何整合这些模块的结果

1. 前端发起控制命令
2. `run_service` 和 `scheduler` 更新调度状态
3. `run_engine` 处理正在运行中的暂停/恢复/终止
4. 结果通过 job / run 详情返回前端

### 整合后的验收方式

- 控制操作后状态与执行一致
- 用户能明确看到任务是否被暂停或恢复
- 删除和手动触发行为可追踪

## 任务 4 根据 checkpoint 和失败类型恢复或人工接管

[对应需求：15.4 失败恢复机制](../implementation_framework_core_function_requirements.md#154-失败恢复机制)、[9.3 RunCheckpoint 恢复点](../implementation_framework_core_function_requirements.md#93-runcheckpoint-恢复点)

### 这个任务要做什么

让失败任务可以根据 checkpoint、失败类型和重试策略恢复，或者在无法自动恢复时交给人工接管。阶段 5 的恢复能力要尽量减少整条任务重跑。

### 涉及模块与代码位置

- `shared/schemas/run.py`
- `modules/orchestration/run/scheduler.py`
- `modules/orchestration/run/engine.py`
- `modules/orchestration/run/coordinator.py`
- `modules/audit_trace/store/run_store.py`

### 各模块具体要做什么

#### `shared/schemas/run.py`

- 定义 checkpoint、恢复原因和恢复结果字段
- 输入：执行上下文、恢复策略
- 输出：恢复 schema
- 交付：恢复契约

#### `scheduler.py` / `run/engine.py`

- 判断自动重试、从 checkpoint 续跑或人工接管
- 管理重试次数和恢复策略
- 输入：失败类型、checkpoint、重试策略
- 输出：恢复动作、续跑结果、人工接管标记
- 交付：恢复调度逻辑

#### `coordinator.py`

- 支持局部子任务重试
- 输入：子任务失败信息、依赖关系、恢复点
- 输出：局部重试结果和归并结果
- 交付：多智能体恢复能力

#### `run_store.py`

- 记录恢复策略、尝试次数和结果
- 输入：恢复事件、失败分类、恢复结果
- 输出：审计记录
- 交付：恢复审计

### 如何整合这些模块的结果

1. `run_store` 记录失败和 checkpoint
2. `scheduler` / `run_engine` 根据策略决定恢复方式
3. `coordinator` 处理子任务级别的局部重试
4. 恢复结果写回 `run_store` 并展示给前端

### 整合后的验收方式

- 失败后可以恢复
- 恢复动作可追踪、可审计
- 自动恢复和人工接管的边界清晰

## 任务 5 将触发、失败原因和恢复动作写入 RunEvent 与审计

[对应需求：9.4 RunEvent 事件流](../implementation_framework_core_function_requirements.md#94-runevent-事件流)、[11.2 Run 级审计](../implementation_framework_core_function_requirements.md#112-run-级审计)

### 这个任务要做什么

让每次定时触发、失败原因和恢复动作都写入 `RunEvent` 和审计存储，保证调度过程可回放、可解释。阶段 5 里这是观察和恢复的核心依据。

### 涉及模块与代码位置

- `modules/orchestration/run/scheduler.py`
- `shared/schemas/run.py`
- `modules/audit_trace/store/run_store.py`
- `modules/frontend_client/web/src/components/MyComponent/TrackingAuditPage.tsx`

### 各模块具体要做什么

#### `scheduler.py`

- 记录 trigger event、error event、recovery event
- 输入：调度触发、执行失败、恢复动作
- 输出：标准事件对象
- 交付：调度事件上报

#### `shared/schemas/run.py`

- 统一事件类型和载荷结构
- 输入：调度事件、失败信息、恢复信息
- 输出：事件 schema
- 交付：事件契约

#### `run_store.py`

- 关联 scheduled job、job run 和 run
- 保存完整事件流
- 输入：事件、状态变化、恢复信息
- 输出：可回放审计记录
- 交付：事件存储与查询

#### 前端

- 展示时间线和恢复过程
- 输入：run event、恢复状态
- 输出：审计时间线 UI
- 交付：过程可视化

### 如何整合这些模块的结果

1. `scheduler` 生成触发和恢复事件
2. `run_store` 将事件与 job/run 关联保存
3. `TrackingAuditPage` 按事件顺序展示调度过程
4. `run_service` 统一返回可回放数据

### 整合后的验收方式

- 每次触发都能被回放
- 失败与恢复路径可见
- 事件顺序与执行状态一致

## 任务 6 建立定时任务历史、Run 详情跳转和阶段时间线

[对应需求：11.4 轨迹查询 API](../implementation_framework_core_function_requirements.md#114-轨迹查询-api)

### 这个任务要做什么

把定时任务历史、单次运行详情和阶段时间线串起来，让用户可以从任务列表跳到 run 详情并理解执行过程。阶段 5 里“历史”和“详情”要能互相跳转。

### 涉及模块与代码位置

- `modules/orchestration/run/scheduler.py`
- `modules/audit_trace/public_api.py`
- `modules/orchestration/api/api.py`
- `modules/orchestration/api/job_models.py`
- `modules/frontend_client/web/src/components/MyComponent/TrackingAuditPage.tsx`
- `modules/frontend_client/web/src/components/MyComponent/BackendRunPage.tsx`

### 各模块具体要做什么

#### `scheduler.py` / `public_api.py`

- 返回任务列表和历史 run
- 返回单次运行详情
- 输入：job 查询条件、run 查询条件
- 输出：历史列表、详情对象、跳转 ID
- 交付：历史查询能力

#### `api.py` / `job_models.py`

- 对外暴露任务历史和详情接口
- 输入：job_id、run_id
- 输出：统一响应模型
- 交付：API 聚合层

#### 前端

- 支持从任务历史跳转到 run 详情
- 在详情里展示阶段时间线和失败原因
- 输入：历史列表、run 详情、事件数据
- 输出：任务历史页和详情页联动
- 交付：历史跳转 UI

### 如何整合这些模块的结果

1. `scheduler` 提供任务历史数据
2. `public_api` 提供 run 详情和跳转索引
3. 前端从历史页跳到 run 页并共享同一套事件数据
4. `BackendRunPage` 展示更细的 run 执行过程

### 整合后的验收方式

- 用户可以从任务列表查看历史 run
- run 详情能完整展示执行过程
- 历史页与详情页可双向追踪

## 任务 7 覆盖定时触发、任务控制、失败恢复和历史回放测试

[对应需求：18.1 单元/服务测试](../implementation_framework_core_function_requirements.md#181-单元服务测试)、[18.2 端到端闭环验证](../implementation_framework_core_function_requirements.md#182-端到端闭环验证)

### 这个任务要做什么

为调度、控制、恢复和历史回放补测试，验证定时任务链路可以长期稳定运行。阶段 5 要同时覆盖正常触发和失败恢复。

### 涉及模块与代码位置

- `tests/service/*`
- `tests/test_run_kernel_phase_*.py`
- `tests/test_phase_6_e2e.py`
- `tests/audit_trace/*`

### 各模块具体要做什么

#### 测试覆盖

- 定时任务创建和触发
- 暂停、恢复、删除和手动触发
- 失败恢复与 checkpoint 续跑
- 历史详情和 run 详情跳转

#### 测试输入输出

- 输入：调度配置、失败场景、恢复策略、历史查询条件
- 输出：断言结果、事件序列、状态变化
- 交付：调度和恢复测试集

### 如何整合这些模块的结果

1. 单元测试覆盖调度和状态迁移
2. 服务测试覆盖 API 与存储整合
3. E2E 测试覆盖触发、控制、恢复和历史回放
4. 审计测试确保事件顺序和状态一致

### 整合后的验收方式

- 调度链路有稳定测试覆盖
- 恢复链路也能被验证
- 历史与详情跳转没有断链

## 本阶段不做但要预留的内容

- 反馈、记忆、推荐和自学习闭环

这些能力会在后续阶段基于本阶段的历史、事件和恢复数据继续扩展。
