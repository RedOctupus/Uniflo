# 阶段 1：Run 主线与 Plan 可控闭环

## 阶段目标

把所有用户入口统一收口到 `Run`，并在任何执行开始前生成结构化 `Plan`，支持用户确认、打回、编辑和重规划。阶段 1 的核心不是把所有功能做完，而是把“入口统一、计划可控、状态可追踪、过程可回放”四件事打通。

## 阶段交付给用户的结果

- 用户从聊天入口发起任务后，系统先返回结构化计划而不是直接执行
- 用户可以确认、拒绝或要求重规划
- 执行过程会显示当前 `Run` 状态、关键事件和 checkpoint
- 历史会话可以恢复，并重新看到对应 `Run` 的内容

## 本阶段的实施原则

1. 所有执行都必须先创建 `Run`
2. 所有计划都必须是结构化对象，不再只用自然语言描述
3. 所有状态变化都必须写入 `RunEvent`
4. 所有会话消息都必须能映射回 `session_id` 和 `run_id`
5. 所有用户确认、打回、编辑、重规划动作都必须可审计

## 任务 1 统一所有入口到 `Run`

[对应需求：1.1 Run 入口统一收口](../implementation_framework_core_function_requirements.md#11-run-入口统一收口)、[9.1 统一 Run 对象](../implementation_framework_core_function_requirements.md#91-统一-run-对象)

### 这个任务要做什么

把 chat、skill、market、scheduler、create 等入口统一变成 `Run` 创建请求，禁止业务逻辑绕过 `Run` 直接进入执行。阶段 1 先优先收口 chat 入口，同时为其他入口预留适配层和统一字段。

### 涉及模块与代码位置

- `shared/schemas/run.py`
- `modules/orchestration/run/engine.py`
- `modules/orchestration/api/chat_service.py`
- `modules/orchestration/api/run_service.py`
- `modules/orchestration/api/api.py`
- `modules/audit_trace/store/run_store.py`

### 各模块具体要做什么

#### `shared/schemas/run.py`

- 定义 `Run` 主对象、入口来源、任务类型、目标对象、所有者、阶段和状态字段
- 定义 `RunSource`、`RunType`、`RunState`、`RunStage` 枚举
- 定义 `RunRequest`、`RunContext`、`RunReference` 等输入对象
- 输入：入口请求、业务对象信息、用户标识、会话标识、上下文
- 输出：标准化 `Run` schema、创建请求 schema、引用信息
- 交付：可序列化、可校验的统一运行对象定义

#### `modules/orchestration/run/engine.py`

- 提供 `create_run`、`bind_source`、`advance_stage`、`set_state` 等核心方法
- 将不同入口请求转换为统一 `Run` 生命周期
- 输入：标准化入口参数、业务目标、上下文信息、父 run 信息
- 输出：`run_id`、初始状态、入口映射记录、首个 `RunEvent`
- 交付：统一运行主线实现

#### `modules/orchestration/api/chat_service.py`

- 接收聊天请求后先创建 `Run`
- 不允许直接执行业务逻辑，必须先挂到 `Run`
- 输入：用户消息、session、上下文、历史消息、用户身份
- 输出：`run_id`、初始 `Plan` 或澄清结果、会话状态
- 交付：chat 入口收口到 `Run`

#### `modules/orchestration/api/run_service.py`

- 暴露 `Run` 查询、创建、状态读取接口
- 提供 run 详情、事件流、状态查询、执行上下文读取
- 输入：`run_id`、过滤条件、查询参数、分页参数
- 输出：运行详情、状态、事件摘要、环境信息
- 交付：统一运行服务 API

#### `modules/orchestration/api/api.py`

- 将入口 API 汇总到统一路由层
- 保证外部调用都经由 `Run` 服务
- 输入：HTTP 请求、路径参数、body、query 参数
- 输出：标准 API 响应
- 交付：外部接入统一入口

#### `modules/audit_trace/store/run_store.py`

- 记录入口来源与 `Run` 的绑定关系
- 写入 run 基础信息、来源映射、状态快照
- 输入：`Run` 创建事件、来源类型、业务对象 ID、时间戳
- 输出：可查询的审计记录
- 交付：运行来源可追踪

### 关键字段定义

- `run_id`：全局唯一运行标识
- `session_id`：聊天会话标识
- `source`：入口来源，如 chat / skill / market / scheduler / create
- `target_type`：目标对象类型，如 prompt / skill / asset / job
- `target_id`：目标对象 ID
- `owner_id`：任务所有者
- `parent_run_id`：父 run 引用，保留多智能体扩展能力
- `state`：当前状态
- `stage`：当前阶段
- `created_at` / `updated_at`：时间戳

### 如何整合这些模块的结果

1. `chat_service` 收到用户消息后先调用 `run_engine.create_run`
2. `run_engine` 生成统一 `Run` 对象并写入 `run_store`
3. `run_service` 读取 `run_store` 中的 `Run` 和入口映射，返回给前端
4. `api.py` 保证所有入口最终都进入同一套 `Run` 主线

### 整合后的验收方式

- 任意入口都能查到 `run_id`
- 不存在绕过 `Run` 的直接执行路径
- `Run` 详情里能看见入口来源和业务对象
- 审计里能回溯一次执行来自哪个入口
- `Run` 创建事件在审计中可查询、可回放

## 任务 2 建立 Run 环境绑定、快照和恢复基础

[对应需求：1.2 Run 级环境复现与隔离](../implementation_framework_core_function_requirements.md#12-run-级环境复现与隔离)、[9.8 RunEnvironment 执行环境绑定](../implementation_framework_core_function_requirements.md#98-runenvironment-执行环境绑定)、[9.9 Run 级环境复现与隔离](../implementation_framework_core_function_requirements.md#99-run-级环境复现与隔离)

### 这个任务要做什么

为每个 `Run` 绑定独立执行环境，记录 workspace、sandbox、MCP、权限范围和工具集配置，并为后续恢复打基础。阶段 1 先完成“绑定与记录”，不追求完整自动恢复。

### 涉及模块与代码位置

- `shared/schemas/run.py`
- `modules/orchestration/run/engine.py`
- `modules/orchestration/runtime/sandbox/core/sandbox.py`
- `modules/orchestration/runtime/sandbox/core/manager.py`
- `modules/orchestration/runtime/sandbox/client.py`
- `modules/orchestration/runtime/daytona/sandbox.py`
- `modules/audit_trace/store/run_store.py`

### 各模块具体要做什么

#### `shared/schemas/run.py`

- 增加 `RunEnvironment`、环境快照、权限和工具集字段
- 定义 `WorkspaceRef`、`SandboxRef`、`MCPRef`、`PermissionScope`、`ToolsetRef`
- 输入：workspace、sandbox、MCP、权限配置、工具列表
- 输出：标准化环境绑定结构
- 交付：环境 schema

#### `modules/orchestration/run/engine.py`

- 在创建 `Run` 时绑定环境信息
- 记录环境快照引用和恢复上下文
- 输入：`Run` 目标、环境配置、工作区信息、工具集信息
- 输出：带环境信息的 `Run`
- 交付：环境绑定逻辑

#### `modules/orchestration/runtime/sandbox/*`

- 提供 sandbox 创建、管理和客户端访问能力
- 规范环境描述、工具接入和权限边界
- 输入：运行环境配置、工具请求、工作区路径
- 输出：可执行的环境描述和访问句柄
- 交付：环境层的统一实现

#### `modules/audit_trace/store/run_store.py`

- 保存环境绑定信息、快照引用和恢复上下文
- 输入：环境结构、快照 ID、绑定时间、权限范围
- 输出：可查询审计记录
- 交付：环境可审计

### 关键字段定义

- `environment_id`：环境绑定 ID
- `workspace_path`：工作区路径
- `sandbox_type`：sandbox 类型
- `mcp_servers`：MCP 服务列表
- `toolset`：当前可用工具集
- `permission_scope`：权限范围
- `snapshot_ref`：环境快照引用
- `restore_hint`：恢复提示信息

### 如何整合这些模块的结果

1. `run_engine` 创建 `Run` 时同时生成 `RunEnvironment`
2. `sandbox` 层负责把真实运行环境参数整理成标准输入
3. `run_store` 保存环境快照和绑定结果
4. `run_service` 返回 `Run` 详情时连同环境信息一起返回

### 整合后的验收方式

- 同一 `Run` 可查到一致的环境描述
- 不同 `Run` 的环境记录彼此独立
- 恢复所需信息在审计中完整可见
- 环境字段可以被前端和审计页展示

## 任务 3 补齐会话创建、消息流转与历史恢复

[对应需求：1.1 会话创建](../implementation_framework_core_function_requirements.md#11-会话创建)、[1.2 消息流转](../implementation_framework_core_function_requirements.md#12-消息流转)、[1.3 流式返回](../implementation_framework_core_function_requirements.md#13-流式返回)、[1.4 会话恢复](../implementation_framework_core_function_requirements.md#14-会话恢复)、[11.1 Task/Chat 持久化](../implementation_framework_core_function_requirements.md#111-taskchat-持久化)

### 这个任务要做什么

让聊天入口具备完整会话生命周期：创建 session、写入首条消息、持续流式输出、历史会话恢复和正在执行时的重新订阅。阶段 1 重点是把消息、会话和 `Run` 的关联关系稳定下来。

### 涉及模块与代码位置

- `modules/orchestration/api/chat_service.py`
- `modules/orchestration/api/store.py`
- `modules/orchestration/api/websocket.py`
- `modules/orchestration/api/models.py`
- `modules/frontend_client/web/src/components/MyComponent/ChatPage.tsx`
- `modules/frontend_client/web/src/components/MyComponent/ChatBubble.tsx`
- `modules/frontend_client/web/src/components/MyComponent/ChatInput.tsx`
- `modules/frontend_client/web/src/services/api.ts`
- `modules/audit_trace/store/run_store.py`

### 各模块具体要做什么

#### `chat_service.py`

- 创建 session、写入初始消息、关联 `Run`
- 管理消息顺序、消息类型和流式状态
- 输入：用户消息、上下文、会话标识、消息序号、追问状态
- 输出：`session_id`、`run_id`、消息列表、流式事件、恢复结果
- 交付：会话生命周期控制

#### `store.py`

- 持久化 session、message 和 `Run` 之间的关系
- 定义消息落库顺序、角色、内容、错误信息、流式增量
- 输入：消息对象、会话元数据、消息序号、消息类型
- 输出：稳定的会话记录
- 交付：会话存储能力

#### `websocket.py`

- 承接流式事件推送
- 输入：run event、增量消息、连接状态
- 输出：前端可消费的流式片段
- 交付：流式传输通道

#### 前端组件

- `ChatPage.tsx`：展示会话、恢复后的消息、运行状态
- `ChatBubble.tsx`：渲染系统、工具、错误消息
- `ChatInput.tsx`：在缺参或打回时继续提交输入
- `api.ts`：统一请求和订阅封装

### 关键字段定义

- `message_id`：消息 ID
- `session_id`：会话 ID
- `run_id`：关联 run ID
- `role`：user / system / tool / assistant / error
- `content`：消息内容
- `seq`：消息顺序号
- `delta`：流式增量
- `status`：streaming / final / error
- `timestamp`：时间戳

### 如何整合这些模块的结果

1. `chat_service` 创建 session 和消息记录
2. `websocket` 把运行中的增量事件推送给前端
3. `run_store` 保存最终消息和事件顺序
4. `ChatPage` 拉取 session、`Run` 和消息列表后恢复展示

### 整合后的验收方式

- 新建会话后能拿到 `session_id` 和 `run_id`
- 刷新后仍能恢复会话内容
- 消息顺序稳定且可回放
- 断线后可继续订阅当前 `Run`
- 系统消息、工具消息、错误消息都能正确渲染

## 任务 4 建立结构化需求解析与参数抽取

[对应需求：3.1 需求解析与参数抽取](../implementation_framework_core_function_requirements.md#31-需求解析与参数抽取)

### 这个任务要做什么

把用户自然语言转成标准化需求对象，抽取意图、参数、缺失项和冲突项，并为 planner 提供结构化输入。阶段 1 不追求复杂行业语义，但必须让需求从“文本”变成“可执行对象”。

### 涉及模块与代码位置

- `modules/business_logic/services/normalize.py`
- `modules/business_logic/tools/normalize.py`
- `modules/business_logic/models/data_request.py`
- `modules/business_logic/models/data_route.py`
- `modules/business_logic/models/skill_route.py`
- `modules/business_logic/services/planner.py`
- `modules/orchestration/api/chat_service.py`

### 各模块具体要做什么

#### `normalize.py` / `tools/normalize.py`

- 将用户原文归一化为标准请求对象
- 抽取主题、目标、时间范围、输入参数、约束条件、缺失项
- 输入：自然语言、上下文、历史消息、用户画像（若有）
- 输出：结构化需求、抽取参数、缺失项、冲突项
- 交付：需求归一化能力

#### `data_request.py` / `data_route.py` / `skill_route.py`

- 定义统一的数据请求、路由和技能路由对象
- 输入：归一化后的需求
- 输出：可被 planner / resolver 消费的标准模型
- 交付：业务模型统一

#### `planner.py`

- 检查缺失参数和冲突项
- 生成澄清问题或者继续生成计划
- 输入：标准化需求对象
- 输出：补参问题、计划输入、路由信息
- 交付：planner 入口结构化

#### `chat_service.py`

- 在缺参时返回追问而不是直接执行
- 维持会话上下文

### 关键字段定义

- `intent`：用户意图
- `objective`：任务目标
- `parameters`：已抽取参数
- `constraints`：约束条件
- `missing_fields`：缺失字段列表
- `conflicts`：冲突项列表
- `confidence`：抽取置信度

### 如何整合这些模块的结果

1. `chat_service` 接收用户输入并调用 `normalize`
2. `normalize` 输出标准需求对象并传给 `planner`
3. `planner` 决定是追问还是进入计划生成
4. `chat_service` 把结果写回会话和 `Run`

### 整合后的验收方式

- 每条需求都可以转成结构化对象
- 缺参时系统会明确追问
- planner 不直接消费原始自然语言
- 同一输入在相同上下文下可稳定复现解析结果

## 任务 5 生成结构化 Plan 并支持确认、编辑和重规划

[对应需求：4.1 执行计划生成](../implementation_framework_core_function_requirements.md#41-执行计划生成)、[5.1 计划确认与打回机制](../implementation_framework_core_function_requirements.md#51-计划确认与打回机制)、[5.2 计划编辑与重规划](../implementation_framework_core_function_requirements.md#52-计划编辑与重规划)

### 这个任务要做什么

把 planner 的输出从自然语言升级成可序列化、可展示、可确认的结构化计划，并支持用户打回、编辑和重规划。阶段 1 里计划是用户和系统之间最重要的可控边界。

### 涉及模块与代码位置

- `shared/schemas/run.py`
- `modules/business_logic/models/planner.py`
- `modules/business_logic/services/planner.py`
- `modules/orchestration/api/run_service.py`
- `modules/frontend_client/web/src/components/MyComponent/PlanCard.tsx`
- `modules/frontend_client/web/src/components/MyComponent/ActionToolbar.tsx`

### 各模块具体要做什么

#### 共享契约

- 定义 `Plan`、`PlanStep`、`dependency`、`risk`、`confirmation point` 结构
- 定义 `plan_id`、`version`、`status`、`review_state`、`edited_by` 字段
- 输入：需求对象、步骤信息、依赖关系、确认结果
- 输出：可序列化 plan
- 交付：计划 schema

#### `planner.py`

- 把需求拆成步骤化计划
- 明确每一步的输入、输出、依赖、风险和确认点
- 输入：结构化需求、约束、上下文、历史摘要、用户反馈（如有）
- 输出：`Plan`、版本、重规划输入、解释信息
- 交付：计划生成与重规划逻辑

#### `run_service.py`

- 暴露计划查询、确认、打回、编辑和重规划接口
- 输入：`plan_id`、确认结果、编辑内容、打回原因
- 输出：新的计划状态和版本
- 交付：计划状态 API

#### 前端组件

- `PlanCard.tsx` 展示步骤、依赖、风险和确认状态
- `ActionToolbar.tsx` 提供确认、打回、编辑、暂停和恢复入口

### 关键字段定义

- `plan_id`：计划 ID
- `version`：计划版本号
- `steps[]`：步骤数组
- `step_id`：步骤 ID
- `step_type`：步骤类型
- `depends_on[]`：依赖步骤 ID 列表
- `expected_output`：预期产出
- `risk_level`：风险级别
- `confirmation_required`：是否需要确认
- `status`：draft / waiting_confirmation / approved / rejected / revised

### 如何整合这些模块的结果

1. `planner` 生成 `Plan` 并写入 `Run`
2. `run_service` 暴露计划详情和动作接口
3. 前端通过 `PlanCard` 展示计划，通过 `ActionToolbar` 发起用户动作
4. 用户确认或打回后，`run_service` 更新 `Run` 状态并触发重规划

### 整合后的验收方式

- 计划可以被前端完整展示
- 用户能打回并触发重规划
- 每次修改都有版本差异可追踪
- 确认前必须明确看到依赖和风险
- 同一份需求可以生成版本连续的计划历史

## 任务 6 补齐 Run 状态机、事件流和基础 checkpoint

[对应需求：9.2 RunState / RunStage 状态机](../implementation_framework_core_function_requirements.md#92-runstate--runstage-状态机)、[9.3 RunCheckpoint 恢复点](../implementation_framework_core_function_requirements.md#93-runcheckpoint-恢复点)、[9.4 RunEvent 事件流](../implementation_framework_core_function_requirements.md#94-runevent-事件流)

### 这个任务要做什么

让 `Run` 的状态迁移统一由状态机控制，并建立事件流和 checkpoint 的最小闭环。阶段 1 先保证过程可见、可追踪、可回放，为后续恢复和调度打基础。

### 涉及模块与代码位置

- `shared/schemas/run.py`
- `modules/orchestration/run/engine.py`
- `modules/orchestration/run/subtasks.py`
- `modules/audit_trace/store/run_store.py`
- `modules/orchestration/api/run_service.py`
- `modules/frontend_client/web/src/components/MyComponent/TrackingAuditPage.tsx`

### 各模块具体要做什么

#### 共享契约

- 定义允许的状态、阶段和事件类型
- 定义 `RunEvent`、`RunCheckpoint` 的字段
- 输入：状态流转规则、事件定义、恢复要求
- 输出：标准状态机 schema
- 交付：状态和事件契约

#### `run/engine.py`

- 集中处理状态迁移
- 记录状态变化原因和触发来源
- 输入：当前状态、动作、业务结果
- 输出：新状态、事件、checkpoint
- 交付：状态机实现

#### `run_store.py`

- 保存状态历史、事件流和 checkpoint
- 输入：事件、状态变更、恢复点、关联对象
- 输出：按 `run_id` 可回放的数据
- 交付：状态和事件持久化

#### `TrackingAuditPage.tsx`

- 按时间线展示事件和状态变化
- 展示 checkpoint、步骤和异常

### 关键字段定义

- `event_id`：事件 ID
- `event_type`：事件类型
- `payload`：事件数据
- `delta`：增量数据
- `seq`：事件顺序号
- `checkpoint_id`：恢复点 ID
- `checkpoint_state`：恢复时状态快照
- `checkpoint_context`：恢复上下文

### 如何整合这些模块的结果

1. `run_engine` 每次状态变化都写 `RunEvent`
2. `run_store` 持久化状态历史和 checkpoint
3. `run_service` 读取事件流并返回给前端
4. `TrackingAuditPage` 用同一事件序列还原过程

### 整合后的验收方式

- 所有状态变化都经过同一状态机
- 事件可以按顺序查询和回放
- checkpoint 可用于后续恢复
- 前端时间线和后端状态一致
- 任一事件都能定位到触发它的状态变化原因

## 任务 7 建立 Run 详情聚合与测试覆盖

[对应需求：11.2 Run 级审计](../implementation_framework_core_function_requirements.md#112-run-级审计)、[11.4 轨迹查询 API](../implementation_framework_core_function_requirements.md#114-轨迹查询-api)、[18.1 单元/服务测试](../implementation_framework_core_function_requirements.md#181-单元服务测试)

### 这个任务要做什么

把 run 的基本信息、状态、计划、事件、checkpoint、消息和审计信息聚合成一个详情对象，同时为阶段 1 的核心链路补上单测、服务测和回归测试。

### 涉及模块与代码位置

- `modules/audit_trace/public_api.py`
- `modules/orchestration/api/api.py`
- `modules/orchestration/api/run_service.py`
- `tests/service/*`
- `tests/business_logic/*`
- `tests/audit_trace/*`
- `tests/test_run_kernel_phase_*.py`

### 各模块具体要做什么

#### 查询 API

- 聚合返回 run 基本信息、当前状态、计划、事件和 checkpoint
- 输入：`run_id`、分页和过滤参数
- 输出：完整详情对象
- 交付：单次查询即可拿到前端展示数据

#### 测试

- 覆盖 run 创建、状态迁移、plan 生成、确认、打回、回放和会话恢复
- 输入：模拟请求、假数据和失败场景
- 输出：通过 / 失败断言
- 交付：阶段 1 核心测试集

### 如何整合这些模块的结果

1. `run_service` 聚合 `run_store`、`chat_service` 和 planner 结果
2. `public_api` 对外输出统一详情对象
3. 测试从 API、业务逻辑和存储三个层面验证整合结果

### 整合后的验收方式

- 前端能直接拿到展示所需全部数据
- 核心主路径和失败路径都有测试覆盖
- 聚合接口不需要前端再拼多个请求
- 详情对象可支撑后续阶段的复用和回放

## 本阶段的最低交付边界

阶段 1 的最低交付不是“全部能力完成”，而是以下闭环必须成立：

1. chat 入口能创建 `Run`
2. `Run` 能绑定环境
3. 用户输入能被解析成结构化需求
4. 需求能生成结构化 `Plan`
5. 用户能确认、打回或重规划
6. 状态变化能写入事件流和 checkpoint
7. 历史会话和 run 详情能恢复
8. 核心链路有可执行测试

## 本阶段不做但要预留的内容

- 完整多智能体协作
- 二级 Skill 动态创建
- 资产沉淀和市场发布
- 定时恢复和反馈学习闭环

这些能力会在后续阶段基于本阶段的 `Run`、`Plan`、`Event`、`Checkpoint` 继续扩展。
