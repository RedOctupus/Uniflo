# Implementation Framework Core Function Requirements

> 本文现在是跨模块核心功能需求索引，用于连接能力目标、代码落点和验收标准；它不再是唯一开发入口。实际开发应分别从 [backend](../backend/README.md)、[frontend](../frontend/README.md)、[shared_contracts](../shared_contracts/README.md) 和 [testing](../testing/README.md) 进入。

## 说明

本文档基于 [实现框架核心功能矩阵](./capability_matrices/implementation_framework_core_function_matrix.md)，将每个能力细化到**开发者能直接定位代码修改点**的颗粒度。

## 融合原则

为与最新的功能矩阵保持一致，并避免 DeerFlow / Hermes-agent 的概念边界混乱，本文档统一遵循以下原则：

1. `Run` 是系统唯一的执行主线，所有 chat / skill / market / scheduler / create 入口都必须收口到 `Run`
2. `Memory` 是 `Run` 的前置输入与后置输出，负责跨会话记忆、偏好、经验和写回
3. `Skill` 是可复用的资产化产物，不承担运行时调度主责
4. `Role / Coordinator / SubAgent` 负责一次 `Run` 内的协作与分工，不与 `Skill` 混用
5. `RunEnvironment` 绑定到 `Run` 生命周期，保证可复现、可隔离、可恢复
6. `Plan` 先于执行生成，并可被确认、编辑、重规划
7. `RunEvent`、`Checkpoint`、`Summary`、`Reflection` 共同构成可观测与可恢复闭环

每一项都明确说明：

- **输入**：系统从哪里接收什么数据
- **实现位置**：应该优先改哪些模块、API、schema、store、前端页面
- **处理动作**：开发者要在这些地方做什么
- **输出/交付物**：最终要产出什么接口、对象、页面、事件或文件
- **验收标准**：做完后应该看到什么效果

> 说明：下面的“实现位置”是当前仓库结构下的推荐落点，主要用于让开发者知道“去哪里改”。如果后续重构目录，位置可随模块边界同步调整，但职责不变。

---

## 统一开发写法

每个功能的实现都建议按下面顺序落地：

1. **共享契约**：先定义或补齐 `shared/schemas/*`
2. **后端核心**：再改 `modules/<module>/...`
3. **API 暴露**：再挂到 `modules/<module>/api/*` 或 `apps/api/main.py`
4. **前端展示**：最后接入 `modules/frontend_client/web/src/*`
5. **测试补齐**：同步补 `tests/*`

---

## 1. 对话入口

### 1.1 Run 入口统一收口

**输入**
- 来自 `ChatPage`、市场安装、市场发布、定时任务、二级 Skill 创建等入口的请求。

**实现位置**
- 统一运行入口：`modules/orchestration/run/engine.py`
- 各入口适配层：`modules/orchestration/api/chat_service.py`、`modules/orchestration/api/run_service.py`、`modules/orchestration/run/scheduler.py`、`modules/orchestration/api/store.py`
- 共享契约：`shared/schemas/run.py`

**处理动作**
- 将所有业务入口统一转换为 `Run` 创建请求。
- 为不同入口设置统一的 `run_type`、`source`、`target`、`owner`、`stage`。
- 禁止入口直接绕过 `Run` 进入后续执行逻辑。

**输出/交付物**
- 统一 `Run` 创建接口
- 各入口到 `Run` 的映射记录

**验收标准**
- chat / skill / market / scheduler / create 五类入口都能在 `Run` 层查询到
- 所有入口共享同一状态机和审计链路

### 1.2 Run 级环境复现与隔离

**输入**
- `run_id`、workspace、sandbox、MCP 配置、权限范围

**实现位置**
- 环境绑定：`modules/orchestration/run/engine.py`
- 沙箱与 workspace：`modules/orchestration/runtime/sandbox/*`、`modules/orchestration/runtime/daytona/*`
- 共享契约：`shared/schemas/run.py`

**处理动作**
- 每次 `Run` 创建时绑定独立执行环境。
- 记录环境快照、权限边界和工具集配置。
- 恢复时基于 `Run` 恢复相同环境上下文。

**输出/交付物**
- `run_environment` 绑定记录
- 环境快照与回放能力

**验收标准**
- 同一 `Run` 可在恢复时重建一致环境
- 不同 `Run` 之间环境边界互不污染

### 1.1 会话创建

**输入**
- 前端 `ChatPage` / `ChatInput` 发起的新对话请求。
- 请求参数：`user_id`、可选 `title`、可选 `source`、可选 `initial_message`。

**实现位置**
- 后端会话入口：`modules/orchestration/api/chat_service.py`
- API 路由：`apps/api/main.py` 或 `modules/orchestration/api/api.py`
- 前端入口：`modules/frontend_client/web/src/components/MyComponent/ChatPage.tsx`
- 前端请求封装：`modules/frontend_client/web/src/services/api.ts`
- 测试：`tests/service/test_chat_service.py`

**处理动作**
- 新增 `create_session` 类接口或补强已有接口。
- 生成唯一 `session_id`。
- 初始化会话状态、标题、来源、所属用户。
- 写入会话表或现有 chat 持久化存储。
- 若有 `initial_message`，同步创建首条消息记录。

**输出/交付物**
- 后端返回：`session_id`、`session_status`、`created_at`、`title`
- 数据库落库：一条 session 记录
- 前端：点击“新建会话”后自动进入对应对话页

**验收标准**
- 新建请求后能拿到可复用的 `session_id`
- 刷新页面后仍能恢复这个会话
- 数据库中可以查询到 session 记录

### 1.2 消息流转

**输入**
- 用户输入文本、附件、指令。
- 系统消息、工具结果、错误消息。

**实现位置**
- 消息写入：`modules/orchestration/api/chat_service.py`
- 流式输出封装：`modules/orchestration/api/websocket.py` 或相关 SSE/WebSocket 路由
- 前端消息组件：`modules/frontend_client/web/src/components/MyComponent/ChatBubble.tsx`
- 前端输入组件：`modules/frontend_client/web/src/components/MyComponent/ChatInput.tsx`
- 消息类型定义：`modules/frontend_client/web/src/types/chat.ts`
- 测试：`tests/service/test_chat_service.py`

**处理动作**
- 统一定义消息对象字段：`message_id`、`session_id`、`role`、`content`、`status`、`created_at`、`seq`。
- 用户消息先落库，再触发后续处理。
- 系统消息和工具消息进入统一消息通道，保证顺序。
- 前端消息列表按 `seq` 或时间排序渲染。

**输出/交付物**
- 后端消息写入接口
- 前端消息流展示
- 消息持久化记录

**验收标准**
- 一次会话内的消息可以完整回放
- 任意消息都能按 `session_id` 和 `message_id` 找到
- 消息顺序不乱

### 1.3 流式返回

**输入**
- LLM token 流、工具执行进度、阶段性事件。

**实现位置**
- 流式控制：`modules/orchestration/api/chat_service.py`
- 事件转发：`modules/orchestration/runtime/*` 或 `modules/orchestration/workflow/*`
- 前端流式消费：`modules/frontend_client/web/src/components/MyComponent/ChatBubble.tsx`
- 前端 API 封装：`modules/frontend_client/web/src/services/api.ts`

**处理动作**
- 建立统一事件格式，至少包含 `event_type`、`session_id`、`run_id`、`delta`、`timestamp`。
- 将增量内容持续推送给前端。
- 发生中断时保存最后一次成功输出位置。

**输出/交付物**
- 实时流式响应通道
- 前端逐字/逐段显示效果
- 中断可恢复的输出状态记录

**验收标准**
- 用户能实时看到输出
- 断流后不会丢失已输出内容

### 1.4 会话恢复

**输入**
- 历史 `session_id`
- 前端进入历史会话页面

**实现位置**
- 会话查询：`modules/orchestration/api/chat_service.py`
- 前端会话详情：`modules/frontend_client/web/src/components/MyComponent/ChatPage.tsx`
- 会话状态类型：`modules/frontend_client/web/src/types/chat.ts`

**处理动作**
- 查询该会话的消息、最后 run 状态、最近事件。
- 恢复前端消息列表和会话元数据。
- 若会话仍在执行，自动重新订阅对应事件流。

**输出/交付物**
- 历史会话详情接口
- 前端恢复后的消息列表
- 持续订阅的 run/event 关联

**验收标准**
- 历史对话可完整重新打开
- 续聊时上下文不丢

---

## 2. 记忆层

### 2.1 Session Memory

**输入**
- 当前 session 全量消息
- 最近几轮对话摘要

**实现位置**
- 会话摘要生成：`modules/orchestration/runtime/*` 或 `modules/orchestration/planning/*`
- 会话持久化：`modules/audit_trace/store/*`
- 共享结构：`shared/schemas/*`（若要新增 memory schema）

**处理动作**
- 为每个 session 建立记忆对象。
- 长对话时做摘要压缩。
- 保留最近消息 + 历史摘要 + 关键实体。

**输出/交付物**
- session memory 数据结构
- 可供 planner/resolve 使用的上下文片段

**验收标准**
- 长会话仍可稳定推理
- 摘要可恢复核心信息

### 2.2 User Memory

**输入**
- 用户显式偏好
- 用户历史行为统计

**实现位置**
- 用户偏好存储：建议放 `modules/audit_trace/store/*` 或新增专门 memory store
- 偏好读取注入：`modules/orchestration/api/chat_service.py`、`modules/orchestration/planning/*`
- 若新增 schema：`shared/schemas/*`

**处理动作**
- 设计 `user_memory` 表或等价存储。
- 保存偏好来源、置信度、更新时间。
- 读取时注入到计划、推荐、提示链路。

**输出/交付物**
- 用户记忆 CRUD 接口
- 可被调用方消费的用户偏好对象

**验收标准**
- 用户偏好跨会话保留
- 推荐/提示能使用偏好

### 2.3 Asset Memory

**输入**
- 资产执行记录
- 反馈结果
- 使用场景标签

**实现位置**
- 资产记录来源：`modules/orchestration/api/run_service.py`
- 审计/trace 存储：`modules/audit_trace/store/run_store.py`
- 资产模型：`modules/orchestration/api/asset_models.py`
- 共享 schema：`shared/schemas/assets.py`

**处理动作**
- 为 asset 建立使用历史表或聚合视图。
- 保存每次运行结果、成功率、失败原因、反馈评分。
- 为检索和排序提供统计值。

**输出/交付物**
- 资产历史聚合数据
- 资产效果指标

**验收标准**
- 能查询某个资产的历史效果
- 历史效果能影响推荐排序

### 2.4 主动记忆召回

**输入**
- 当前需求文本
- 当前会话上下文
- 用户画像
- 历史会话/资产/反馈索引

**实现位置**
- 召回逻辑：`modules/business_logic/services/skill_router.py`
- 规划注入：`modules/business_logic/services/planner.py`
- 上下文整合：`modules/business_logic/services/synthesizer.py`
- 记忆存储：`modules/audit_trace/store/*`

**处理动作**
- 根据当前任务召回相似会话、偏好和资产。
- 对召回结果进行排序、去噪和解释。
- 将召回结果注入 planner / executor 上下文。

**输出/交付物**
- 召回候选列表
- 注入后的上下文片段

**验收标准**
- 相似历史能在执行前自动出现
- 召回内容可解释且不污染上下文

### 2.5 用户画像与人格连续性

**输入**
- 用户显式偏好
- 历史任务行为
- 反馈记录
- 个人空间资产使用习惯

**实现位置**
- 画像存储：`modules/audit_trace/store/*` 或新增 memory store
- 画像读取：`modules/orchestration/api/chat_service.py`
- 推荐与规划注入：`modules/business_logic/services/planner.py`、`modules/business_logic/services/synthesizer.py`

**处理动作**
- 建立用户画像 schema。
- 维护风格标签、目标偏好、协作节奏。
- 在计划和输出阶段注入风格信息。

**输出/交付物**
- 用户画像对象
- 风格标签
- 个性化协作策略

**验收标准**
- 系统能跨会话保持稳定协作风格
- 输出风格能随用户偏好变化

### 2.6 记忆检索与注入

**输入**
- 用户画像
- 会话摘要
- 资产记忆
- 运行总结

**实现位置**
- `modules/business_logic/services/synthesizer.py`
- `modules/business_logic/services/planner.py`
- `modules/orchestration/api/chat_service.py`

**处理动作**
- 把检索到的记忆拼装成结构化上下文。
- 控制注入位置和长度，避免上下文污染。
- 为 planner / executor 提供可消费的 memory pack。

**输出/交付物**
- memory pack
- 上下文注入结果

**验收标准**
- 记忆内容能被下游稳定消费
- 注入后不会破坏当前任务语义

### 2.7 记忆默认参与决策

**输入**
- 当前需求文本
- 用户画像
- 历史 run / asset 经验
- 当前会话摘要

**实现位置**
- `modules/business_logic/services/planner.py`
- `modules/business_logic/services/synthesizer.py`
- `modules/orchestration/api/chat_service.py`

**处理动作**
- 在计划、执行、推荐阶段默认读取用户画像和历史 run/asset 经验。
- 将记忆从“显式查询”升级为“默认输入”。
- 记录记忆对计划选择、工具选择和输出风格的影响。

**输出/交付物**
- 默认记忆注入链路
- 记忆影响决策的解释记录

**验收标准**
- 计划不显式传入记忆时也会自动读取相关历史
- 用户能够感知历史经验影响本次执行

---

## 3. 需求理解

### 3.1 需求解析与参数抽取

**输入**
- 用户自然语言
- 当前会话上下文
- 用户偏好

**实现位置**
- 解析服务：`modules/business_logic/services/planner.py`
- 标准化服务：`modules/business_logic/services/normalize.py`
- 结果整合：`modules/business_logic/services/synthesizer.py`
- 请求模型：`modules/business_logic/models/data_request.py`
- 测试：`tests/business_logic/test_normalize_service.py`

**处理动作**
- 将原始文本转换成结构化需求对象。
- 抽取意图、槽位、缺失字段、冲突项。
- 给 planner 提供明确的结构化输入，不直接消费原文。

**输出/交付物**
- 标准需求对象
- 缺失参数列表
- 澄清问题列表

**验收标准**
- 每条需求都能落到结构化对象
- 缺参时明确追问

---

## 4. 计划层

### 4.1 执行计划生成

**输入**
- 结构化需求对象
- 可用 skill 列表
- 约束条件
- 召回的记忆片段

**实现位置**
- 计划生成核心：`modules/business_logic/services/planner.py`
- 规划模型：`modules/business_logic/models/planner.py`
- workflow 规划：`modules/orchestration/planning/planning.py`
- 测试：`tests/business_logic/test_normalize_or_planner.py`

**处理动作**
- 根据输入需求生成步骤化计划。
- 每个步骤写明输入、输出、依赖、风险、是否需确认。
- 将计划对象落为可序列化结构。
- 记录记忆如何影响计划路径。

**输出/交付物**
- `plan_id`
- 计划步骤数组
- 计划详情接口返回值

**验收标准**
- 计划可被前端展示
- 每一步可以直接映射到执行动作
- 计划可追踪“为什么这样规划”

### 4.2 运行总结与复用建议生成

**输入**
- run 结果
- run event
- 失败原因
- 产物与反馈

**实现位置**
- 总结生成：`modules/business_logic/services/synthesizer.py`
- run 结果聚合：`modules/orchestration/api/run_service.py`
- run 审计：`modules/audit_trace/store/run_store.py`

**处理动作**
- 自动生成结构化总结。
- 提炼失败原因和可复用经验。
- 形成后续规划可直接消费的建议。

**输出/交付物**
- run summary 对象
- 复用建议列表

**验收标准**
- 任务结束后有可读总结
- 总结能影响下一轮规划

---

## 5. 人机协同

### 5.1 计划确认与打回机制

**输入**
- 计划对象
- 用户审批结果：通过/拒绝/修改

**实现位置**
- 计划/任务状态流：`modules/orchestration/workflow/models.py`
- coordinator 或 run 控制：`modules/orchestration/run/coordinator.py`
- 前端计划展示：`modules/frontend_client/web/src/components/MyComponent/PlanCard.tsx`
- 前端交互：`modules/frontend_client/web/src/components/MyComponent/ActionToolbar.tsx`

**处理动作**
- 在高风险步骤前挂确认点。
- 用户确认后继续执行，打回则回到重新规划。
- 记录审批人、审批时间、修改内容。

**输出/交付物**
- 审批状态接口
- 前端确认/修改 UI
- 审批审计记录

**验收标准**
- 计划能暂停等待人工确认
- 打回后不会继续执行

### 5.2 计划编辑与重规划

**输入**
- 计划对象
- 用户编辑后的步骤 / 依赖 / 风险 / 确认点

**实现位置**
- 计划模型：`modules/business_logic/models/planner.py`
- 计划流转：`modules/orchestration/workflow/models.py`
- 前端计划编辑：`modules/frontend_client/web/src/components/MyComponent/PlanCard.tsx`

**处理动作**
- 支持用户对计划步骤进行局部修改。
- 在修改后触发重新校验与重规划。
- 保留原计划与新计划的版本差异。

**输出/交付物**
- plan 版本差异记录
- 重规划结果
- 编辑后的新 plan

**验收标准**
- 用户编辑计划后可重新生成可执行版本
- 可追溯修改前后的差异

---

## 6. 检索层

### 6.1 二级 Skill 检索引擎

**输入**
- 用户需求文本
- skill 元数据
- 历史成功率、反馈
- 用户画像与记忆片段

**实现位置**
- skill 资产模型：`modules/orchestration/api/asset_models.py`
- skill 检索/路由：`modules/business_logic/services/skill_router.py`
- registry：`modules/data_ingest/skill_registry/registry.py`
- registry sources：`modules/data_ingest/skill_registry/sources/*`
- 测试：`tests/skill_library/test_skillhub_integration.py`

**处理动作**
- 建立候选召回。
- 计算匹配分数并排序。
- 过滤不可用或不符合约束的项。
- 将记忆与画像作为排序特征之一。

**输出/交付物**
- 候选 skill 列表
- 每项的 score、match_reason、source

**验收标准**
- 输入需求后能返回候选
- 结果可排序且可解释

### 6.2 Skill 命中解释器

**输入**
- 检索候选结果
- 评分来源
- 过滤原因

**实现位置**
- 建议新增在 `modules/business_logic/services/skill_router.py`
- 前端展示可放 `modules/frontend_client/web/src/components/MyComponent/CapabilityInfo.tsx`

**处理动作**
- 对命中输出命中理由。
- 对未命中输出原因分类。
- 给出下一步建议。

**输出/交付物**
- 解释对象：命中理由、未命中理由、替代建议

**验收标准**
- 开发/用户都能看懂为什么推荐

### 6.3 关系图谱与依赖可视化

**输入**
- skill 依赖
- run 调用链
- 资产引用关系

**实现位置**
- 关系数据：`modules/audit_trace/store/run_store.py`
- 查询 API：`modules/audit_trace/public_api.py`
- 前端图谱页：建议新增 `modules/frontend_client/web/src/components/MyComponent/SkillGraphPage.tsx`

**处理动作**
- 生成 skill / asset / run 的关系图。
- 显示一级依赖、历史运行、引用路径。
- 支持点击查看详情。

**输出/交付物**
- 关系图谱数据
- 前端可视化页面

**验收标准**
- 用户可以看懂 skill 与历史、依赖、资产之间的关系

---

## 7. 二级 Skill 层

### 7.1 二级 Skill 正式对象

**输入**
- skill 名称、描述、步骤、依赖、输入输出、来源、版本

**实现位置**
- 共享契约：`shared/schemas/assets.py`、`shared/schemas/skill_manifest.py`、`shared/schemas/skill_source.py`
- 资产 API：`modules/orchestration/api/asset_models.py`
- 运行侧管理：`modules/orchestration/api/store.py`

**处理动作**
- 统一二级 skill 的 schema。
- 将历史 workflow 语义收口到正式对象。
- 支持 CRUD、版本、状态、来源查询。

**输出/交付物**
- 正式 skill 对象
- 标准 skill manifest / asset record

**验收标准**
- 二级 skill 可独立存储和查询

### 7.2 二级 Skill 执行引擎

**输入**
- `skill_id`
- 执行参数
- 执行环境
- 关联 `run_id`

**实现位置**
- skill runtime：`modules/orchestration/skill_runtime/engine.py`
- skill registry：`modules/orchestration/skill_runtime/registry.py`
- 执行工具：`modules/orchestration/runtime/tools/skill_engine_tool.py`
- run/任务入口：`modules/orchestration/api/run_service.py`

**处理动作**
- 按 skill 定义执行。
- 将执行结果、日志、错误统一映射到 run。
- 失败返回可诊断错误码。
- 记录 skill 对 run 的产出关系，便于后续资产化。

**输出/交付物**
- 执行结果对象
- 运行日志
- 错误详情

**验收标准**
- 指定 skill 可执行
- 失败可定位到步骤
- skill 执行和 run 审计一致

### 7.3 二级 Skill 创建引擎

**输入**
- 用户需求
- 依赖解析结果
- 现有一级 skill 列表
- run 结果与经验总结（若从经验生成）

**实现位置**
- 创建逻辑：`modules/orchestration/agents/skill_factory.py`
- 规划/拆解：`modules/orchestration/planning/*`
- workflow 创建链路：`modules/orchestration/workflow/runner.py`
- 测试：`tests/test_phase_6_e2e.py`

**处理动作**
- 生成 skill 草案、依赖图、产物模板。
- 支持从 run 总结自动生成草案。
- 执行质量校验后入库。
- 返回可执行 skill 入口。

**输出/交付物**
- 新 skill 资产
- 创建报告
- 校验结果
- 经验生成草案

**验收标准**
- 创建结果可再次运行
- 结果可被注册和管理
- 能从经验中生成草案并进入保存流程

## 8. 一级 Skill 层

### 8.1 Skill Registry

**输入**
- 本地 skill 文件
- manifest
- 远程安装结果

**实现位置**
- registry 核心：`modules/data_ingest/skill_registry/registry.py`
- registry 解析：`modules/data_ingest/skill_registry/parser.py`
- registry 工厂：`modules/data_ingest/skill_registry/factory.py`
- registry source：`modules/data_ingest/skill_registry/sources/*`

**处理动作**
- 扫描、解析、注册 skill。
- 输出统一元数据。
- 支持刷新、过滤、查询。
- 作为个人空间和市场分发的基础索引。

**输出/交付物**
- registry 数据
- skill 元数据接口

**验收标准**
- 新 skill 文件可被发现
- metadata 完整

### 8.2 Skill 执行引擎

**输入**
- skill 标识
- 参数

**实现位置**
- skill runtime：`modules/orchestration/skill_runtime/engine.py`
- 统一执行封装：`modules/orchestration/runtime/tools/skill_engine_tool.py`
- 相关测试：`tests/skill_library/*`

**处理动作**
- 统一本地/远程执行接口。
- 标准化超时、失败、重试、返回值。

**输出/交付物**
- 执行结果
- 统一错误结构

**验收标准**
- 同一接口能跑本地和远程 skill

### 8.3 一级 Skill 依赖解析

**输入**
- 二级 skill 定义
- manifest 依赖字段

**实现位置**
- skill resolution：`modules/orchestration/workflow/skill_resolution.py`
- skill manifest 契约：`shared/schemas/skill_manifest.py`

**处理动作**
- 递归展开依赖树。
- 检出缺失、冲突、循环依赖。

**输出/交付物**
- 依赖树
- 缺失列表
- 冲突说明

**验收标准**
- 给定 skill 可输出完整依赖树

### 8.4 远程检索与安装

**输入**
- 缺失 skill 名称
- 版本要求
- 来源约束

**实现位置**
- source 管理：`modules/data_ingest/skill_registry/sources/manager.py`
- 远程 source：`modules/data_ingest/skill_registry/sources/github.py`、`skillhub.py`、`skillsmp.py`
- 相关测试：`tests/skill_library/test_skill_sources.py`

**处理动作**
- 查询远程源。
- 校验版本、来源和可信度。
- 下载并安装。
- 安装失败做回退和重试。

**输出/交付物**
- 安装结果
- 安装日志
- 失败原因

**验收标准**
- 缺失 skill 可自动补齐

### 8.5 本地创建一级 Skill

**输入**
- 无远程结果时的 skill 需求

**实现位置**
- skill 创建工具链：`modules/orchestration/runtime/tools/skill_factory.py`（若已拆分）或对应 skill 创建流程
- skill 相关工具：`modules/orchestration/runtime/tools/skillhub.py`
- 测试：`tests/skill_library/test_factory.py`

**处理动作**
- 在本地生成目录、manifest、说明和基础测试。
- 标记为草案状态。

**输出/交付物**
- 本地 skill 草案
- 文件结构
- 初始 manifest

**验收标准**
- 草案可继续完善并注册

### 8.6 注册与入库

**输入**
- 新装或新建 skill

**实现位置**
- 资产模型：`modules/orchestration/api/asset_models.py`
- 存储层：`modules/orchestration/api/store.py`
- Shared 资产契约：`shared/schemas/assets.py`

**处理动作**
- 写入个人空间资产库。
- 更新 registry 和查询索引。

**输出/交付物**
- 资产记录
- 入库结果

**验收标准**
- 个人空间可见
- 可查询、可编辑

### 8.7 Skill 质量校验

**输入**
- skill 草案
- manifest
- 依赖
- 测试

**实现位置**
- 建议新增 `modules/data_ingest/skill_registry/validator.py` 或等价模块
- 测试入口：`tests/skill_library/*`

**处理动作**
- 校验结构、依赖、描述、测试、权限。
- 输出 error/warn/info。
- 阻止不合格 skill 发布。

**输出/交付物**
- 校验报告
- 错误列表

**验收标准**
- 质量不合格时不能进入正式状态

### 8.8 Skill 自我改进

**输入**
- 运行历史
- 反馈评分
- 复用率
- 失败模式

**实现位置**
- 建议放在 `modules/business_logic/services/synthesizer.py`
- skill 更新链路：`modules/orchestration/api/asset_models.py`、`modules/orchestration/api/store.py`

**处理动作**
- 根据反馈和运行历史调整 skill 内容。
- 更新说明、步骤、依赖与推荐权重。
- 保留演化历史和版本轨迹。

**输出/交付物**
- skill 更新建议
- 版本变更记录
- 推荐权重调整结果

**验收标准**
- skill 可以随使用持续优化

### 8.9 Skill 生命周期管理

**输入**
- 启用、禁用、升级、废弃、删除请求

**实现位置**
- 资产模型：`modules/orchestration/api/asset_models.py`
- 存储：`modules/orchestration/api/store.py`
- 前端管理页：`modules/frontend_client/web/src/components/MyComponent/LibraryPage.tsx`

**处理动作**
- 定义状态机。
- 记录版本和变更历史。
- 危险操作需要确认。

**输出/交付物**
- 状态变更记录
- 生命周期状态

**验收标准**
- 状态切换受控且可追踪

---

## 9. 运行内核

### 9.1 统一 Run 对象

**输入**
- chat、market、scheduler、skill 执行入口请求

**实现位置**
- Run schema：`shared/schemas/run.py`
- Run store：`modules/audit_trace/store/run_store.py`
- Run engine：`modules/orchestration/run/engine.py`
- Run API：`modules/orchestration/api/run_service.py`
- 测试：`tests/test_run_kernel_phase_1.py`、`tests/test_run_kernel_phase_2.py`

**处理动作**
- 所有入口统一创建 run。
- 统一 run 类型、来源、目标、发起人、阶段。
- 将 run 作为执行、审计、恢复、资产化的唯一主键。

**输出/交付物**
- `run_id`
- 统一 run 记录

**验收标准**
- 不同入口都能在 run 层查询到
- 业务对象可围绕 run 一致关联

### 9.2 RunState / RunStage 状态机

**输入**
- run 启动、推进、暂停、恢复、失败、结束事件

**实现位置**
- 状态契约：`shared/schemas/run.py`
- 状态流转：`modules/orchestration/run/engine.py`
- 测试：`tests/test_run_kernel_phase_3.py`

**处理动作**
- 所有状态变化通过状态机。
- 记录变更原因和触发来源。

**输出/交付物**
- 状态流转历史
- 当前状态

**验收标准**
- 状态变化清晰、不中断

### 9.3 RunCheckpoint 恢复点

**输入**
- 长任务执行到某一步的上下文、结果和环境信息

**实现位置**
- checkpoint 结构：`shared/schemas/run.py`
- 存储：`modules/audit_trace/store/run_store.py`
- 恢复逻辑：`modules/orchestration/run/engine.py`

**处理动作**
- 保存步骤完成情况和上下文摘要。
- 中断后从 checkpoint 恢复。

**输出/交付物**
- checkpoint 记录
- 恢复结果

**验收标准**
- 中断后能续跑

### 9.4 RunEvent 事件流

**输入**
- run 过程中的动作、进度、错误、输出

**实现位置**
- 建议扩展 `shared/schemas/run.py` 或新建事件 schema
- 事件持久化：`modules/audit_trace/store/run_store.py`
- 前端订阅：`modules/frontend_client/web/src/components/MyComponent/TrackingAuditPage.tsx`

**处理动作**
- 统一事件模型。
- 写库 + 可订阅 + 可回放。
- 为阶段级时间线提供基础数据源。

**输出/交付物**
- run event 列表
- 实时事件流

**验收标准**
- 前端可按时间线展示 run
- 关键动作可被完整回放

### 9.5 Run Summary / Post-run Reflection

**输入**
- run 结果
- run event
- 失败原因
- 产物与反馈

**实现位置**
- 总结生成：`modules/business_logic/services/synthesizer.py`
- run 结果聚合：`modules/orchestration/api/run_service.py`
- run 审计：`modules/audit_trace/store/run_store.py`

**处理动作**
- 自动生成结构化总结。
- 提炼失败原因和可复用经验。
- 形成后续规划可直接消费的建议。

**输出/交付物**
- run summary 对象
- 复用建议列表

**验收标准**
- 任务结束后有可读总结
- 总结能影响下一轮规划

### 9.6 经验驱动的自我学习闭环

**输入**
- run summary
- 用户反馈
- 资产效果指标
- 推荐点击与使用结果

**实现位置**
- 学习闭环调度：`modules/business_logic/services/synthesizer.py`
- 推荐/排序：`modules/business_logic/services/skill_router.py`
- 记忆存储：`modules/audit_trace/store/*`

**处理动作**
- 将总结、反馈、推荐和 skill 更新串成闭环。
- 触发记忆回写、资产优化、推荐更新。
- 保留闭环运行日志。

**输出/交付物**
- 学习闭环记录
- 优化结果

**验收标准**
- 系统能持续利用历史经验优化后续行为

### 9.7 运行总结驱动的记忆回写

**输入**
- run summary
- 高价值反馈
- 高频模式

**实现位置**
- `modules/business_logic/services/synthesizer.py`
- `modules/audit_trace/store/*`
- `modules/orchestration/api/chat_service.py`

**处理动作**
- 将高价值经验写回 user memory / asset memory。
- 更新检索索引与召回权重。

**输出/交付物**
- 记忆回写记录
- 更新后的 memory / asset 索引

**验收标准**
- 历史经验可在后续任务中被召回

### 9.8 `RunEnvironment` 执行环境绑定

**输入**
- workspace、沙箱、MCP、权限范围

**实现位置**
- sandbox 相关：`modules/orchestration/runtime/sandbox/*`
- daytona 相关：`modules/orchestration/runtime/daytona/*`
- run 绑定：`modules/orchestration/run/engine.py`

**处理动作**
- 每个 run 绑定独立 environment。
- 记录资源和边界。
- 支持 run 恢复时重建相同环境。

**输出/交付物**
- environment 记录
- run-env 绑定关系

**验收标准**
- 每次运行可复现环境
- 不同 run 环境相互隔离

### 9.9 Run 级环境复现与隔离

**输入**
- 环境快照、权限配置、工具集、workspace

**实现位置**
- `modules/orchestration/run/engine.py`
- `modules/orchestration/runtime/sandbox/*`
- `modules/orchestration/runtime/daytona/*`

**处理动作**
- 对每次 run 保存可回放环境快照。
- 恢复时重建一致的 workspace / sandbox / 权限 / 工具集。
- 校验运行中环境边界不被外部污染。

**输出/交付物**
- 环境快照
- 回放后的 run 环境

**验收标准**
- 同一 run 可恢复出一致的执行环境
- 不同 run 的环境不会互相污染

**输入**
- workspace、沙箱、MCP、权限范围

**实现位置**
- sandbox 相关：`modules/orchestration/runtime/sandbox/*`
- daytona 相关：`modules/orchestration/runtime/daytona/*`
- run 绑定：`modules/orchestration/run/engine.py`

**处理动作**
- 每个 run 绑定独立 environment。
- 记录资源和边界。

**输出/交付物**
- environment 记录
- run-env 绑定关系

**验收标准**
- 每次运行可复现环境

---

## 10. 多角色协作

### 10.1 planner / resolver / creator / executor 分层

**输入**
- 需求解析后的任务

**实现位置**
- planner：`modules/business_logic/services/planner.py`
- resolver：`modules/orchestration/workflow/skill_resolution.py`
- creator：`modules/orchestration/agents/skill_factory.py`
- executor：`modules/orchestration/run/engine.py`

**处理动作**
- 每层只接收自己的标准输入，输出标准对象。
- 禁止互相直接穿透内部状态。
- 将记忆与计划输入下沉到 planner，执行决策交给 executor。

**输出/交付物**
- 各角色协议对象

**验收标准**
- 每个角色可以独立测试
- 角色职责互不抢占

### 10.2 Coordinator / SubAgentTask

**输入**
- 复杂任务及拆分要求

**实现位置**
- coordinator：`modules/orchestration/run/coordinator.py`
- subtask：`modules/orchestration/run/subtasks.py`
- 前端任务视图：`modules/frontend_client/web/src/components/MyComponent/BackendRunPage.tsx`

**处理动作**
- 拆任务、分发、追踪、汇总。

**输出/交付物**
- 子任务列表
- 汇总结果

**验收标准**
- 子任务状态可见
- 主任务能汇总结果

### 10.3 角色协议与阶段可视化

**输入**
- planner / resolver / creator / executor 的阶段输出
- coordinator/subtask 的执行状态

**实现位置**
- 角色协议：`modules/orchestration/workflow/models.py`、`modules/orchestration/run/coordinator.py`
- 前端阶段视图：`modules/frontend_client/web/src/components/MyComponent/BackendRunPage.tsx`

**处理动作**
- 统一每个角色的输入输出契约。
- 对任务拆分、执行、归并阶段做可视化。
- 允许调试各阶段的责任边界。

**输出/交付物**
- 角色协议对象
- 阶段视图

**验收标准**
- 角色边界清晰
- 每阶段可见可追踪

---

## 11. 审计层

### 11.1 Task/Chat 持久化

**输入**
- 消息、任务、trace、会话元数据

**实现位置**
- chat/service：`modules/orchestration/api/chat_service.py`
- trace store：`modules/audit_trace/store/workflow_store.py`
- run store：`modules/audit_trace/store/run_store.py`
- 测试：`tests/audit_trace/test_workflow_store.py`

**处理动作**
- 统一持久化任务、会话和消息。
- 提供查询和删除策略。

**输出/交付物**
- 可查询历史记录

**验收标准**
- 重启后数据仍在

### 11.2 Run 级审计

**输入**
- run、agent run、event、checkpoint、artifact

**实现位置**
- `modules/audit_trace/store/run_store.py`
- `modules/audit_trace/public_api.py`
- `shared/schemas/trace_record.py`

**处理动作**
- 保存 run 全链路审计信息。
- 提供回放和详情查询。
- 与 RunEvent、阶段时间线、环境快照保持一致。

**输出/交付物**
- 审计记录
- 详情接口

**验收标准**
- 一次 run 可完整复盘
- 审计记录能还原过程与决策

### 11.3 能力关系追踪

**输入**
- skill/tool/MCP/agent 调用关系

**实现位置**
- trace schema：`shared/schemas/trace_record.py`
- `modules/audit_trace/store/run_store.py`
- `modules/orchestration/runtime/tools/*`

**处理动作**
- 记录调用链和关系边。
- 关联到具体 run、checkpoint 和 artifact。

**输出/交付物**
- 调用关系图
- 能力关联索引

**验收标准**
- 可以查询“这个 run 用了什么能力”
- 能按能力维度回放过程

### 11.4 轨迹查询 API

**输入**
- `run_id` / `session_id` / 分页 / 过滤条件

**实现位置**
- `modules/audit_trace/public_api.py`
- `modules/orchestration/api/api.py`
- 前端详情页：`modules/frontend_client/web/src/components/MyComponent/TrackingAuditPage.tsx`

**处理动作**
- 聚合返回 run 详情、事件、状态、产物、能力关系。

**输出/交付物**
- 统一详情 API

**验收标准**
- 前端可直接拉取详情页所需全部数据

### 11.4 轨迹查询 API

**输入**
- `run_id` / `session_id` / 分页 / 过滤条件

**实现位置**
- `modules/audit_trace/public_api.py`
- `modules/orchestration/api/api.py`
- 前端详情页：`modules/frontend_client/web/src/components/MyComponent/TrackingAuditPage.tsx`

**处理动作**
- 聚合返回 run 详情、事件、状态、产物、能力关系。

**输出/交付物**
- 统一详情 API

**验收标准**
- 前端可直接拉取详情页所需全部数据

---

## 12. 产物层

### 12.1 Artifact 产物系统

**输入**
- 计划、结果、日志、依赖快照、模型输出

**实现位置**
- 资产与产物模型：`modules/orchestration/api/asset_models.py`
- run store：`modules/audit_trace/store/run_store.py`
- 共享契约：`shared/schemas/assets.py`

**处理动作**
- 定义统一 artifact schema。
- 将每次关键输出登记为 artifact。
- 记录 artifact 与 run / skill / memory / checkpoint 的关联。

**输出/交付物**
- artifact 记录
- artifact 查询入口
- artifact 关联索引

**验收标准**
- 能查到某次 run 的产物列表
- 能从 artifact 回溯到对应 run 和 skill

### 12.2 关系图谱与依赖可视化

**输入**
- skill 依赖
- run 调用链
- 资产引用关系

**实现位置**
- 关系数据：`modules/audit_trace/store/run_store.py`
- 查询 API：`modules/audit_trace/public_api.py`
- 前端图谱页：建议新增 `modules/frontend_client/web/src/components/MyComponent/SkillGraphPage.tsx`

**处理动作**
- 生成 skill / asset / run 的关系图。
- 显示一级依赖、历史运行、引用路径。
- 支持点击查看详情。

**输出/交付物**
- 关系图谱数据
- 前端可视化页面

**验收标准**
- 用户可以看懂 skill 与历史、依赖、资产之间的关系

---

## 13. 资产层

### 13.1 保存为个人二级 Skill 资产

**输入**
- run 结果
- 用户保存动作
- 资产命名/描述

**实现位置**
- `modules/orchestration/api/run_service.py`
- `modules/orchestration/api/asset_models.py`
- `modules/orchestration/api/store.py`
- 前端结果页：`modules/frontend_client/web/src/components/MyComponent/ResultTemplateRenderer.tsx`

**处理动作**
- 把结果转成可复用资产。
- 关联源 run 和版本信息。
- 建立 asset 与 run / summary / memory 的双向引用。

**输出/交付物**
- 新资产 ID
- 保存成功返回值
- 资产版本记录

**验收标准**
- 保存后的资产能再次执行
- 可从资产追溯到原 run 和总结

### 13.2 个人空间一级/二级 Skill 管理

**输入**
- 资产列表
- 搜索、筛选、编辑、发布请求

**实现位置**
- 前端资产页：`modules/frontend_client/web/src/components/MyComponent/LibraryPage.tsx`
- 后端资产接口：`modules/orchestration/api/asset_models.py`
- store：`modules/orchestration/api/store.py`

**处理动作**
- 提供统一资产视图。
- 支持按类型、状态、来源、版本管理。

**输出/交付物**
- 资产列表页
- 资产详情页
- 管理操作接口

**验收标准**
- 个人空间能统一管理一级/二级 skill

---

## 14. 市场层

### 14.1 市场发布

**输入**
- 待发布 asset
- 发布说明、版本、权限信息
- 审核结果与依赖校验结果

**实现位置**
- 市场模型：`modules/orchestration/api/market_models.py`
- 市场发布逻辑：`modules/orchestration/api/store.py`
- 前端市场页：`modules/frontend_client/web/src/components/MyComponent/MarketPage.tsx`

**处理动作**
- 校验资产状态和发布条件。
- 生成 market item。
- 记录发布审核状态、可信标记和重复检测结果。

**输出/交付物**
- 发布后的 market item
- 发布审核记录

**验收标准**
- 市场页可见、可追溯到原资产
- 发布状态与审核结果可查询

### 14.2 市场浏览与安装

**输入**
- 搜索词、筛选条件、market item

**实现位置**
- 前端：`modules/frontend_client/web/src/components/MyComponent/MarketPage.tsx`
- 后端：`modules/orchestration/api/market_models.py`、`modules/orchestration/api/store.py`

**处理动作**
- 列表、搜索、筛选、详情、安装。

**输出/交付物**
- 市场列表页
- 安装结果

**验收标准**
- 能搜索并安装 skill

### 14.3 市场治理

**输入**
- 发布申请、审核状态、重复项、风险项

**实现位置**
- 建议扩展 `modules/orchestration/api/market_models.py`
- store：`modules/orchestration/api/store.py`

**处理动作**
- 审核、可信标记、重复检测、来源追踪。
- 定义发布前检查、准入规则和回滚策略。

**输出/交付物**
- 治理状态
- 审核记录
- 准入/回滚结果

**验收标准**
- 风险项可控
- 审核结果能影响发布状态

### 14.4 市场可信信息展示

**输入**
- market item
- 作者 / 来源 / 版本 / 依赖 / 审核状态 / 重复检测结果 / 风险提示

**实现位置**
- 市场模型：`modules/orchestration/api/market_models.py`
- 市场存储：`modules/orchestration/api/store.py`
- 前端市场页：`modules/frontend_client/web/src/components/MyComponent/MarketPage.tsx`

**处理动作**
- 组装市场项可信信息。
- 展示来源、审核结果、风险提示和可信标记。
- 允许用户在安装/发布前看到关键治理信息。

**输出/交付物**
- 可信信息展示卡片
- 市场项详情中的治理信息区域

**验收标准**
- 用户能清晰看到市场项是否可信以及为什么

---

## 15. 调度层

### 15.1 定时任务定义与存储

**输入**
- 周期规则、时区、目标 skill/run

**实现位置**
- 调度器：`modules/orchestration/run/scheduler.py`
- background job schema：`shared/schemas/background_jobs.py`
- 前端若需配置页可新增在 `modules/frontend_client/web/src/components/MyComponent/*`

**处理动作**
- 建立 schedule 并存储。
- 记录启停状态和下次触发时间。
- 将 schedule 与 run 及其历史事件关联起来。

**输出/交付物**
- schedule 数据
- 调度配置接口

**验收标准**
- 重启不丢任务配置
- 可追踪 schedule 对应的 run 历史

### 15.2 Scheduler 触发执行

**输入**
- 到点的 schedule

**实现位置**
- `modules/orchestration/run/scheduler.py`
- `modules/orchestration/run/engine.py`

**处理动作**
- 创建 run 并推进执行。

**输出/交付物**
- 新 run
- 触发日志

**验收标准**
- 定时任务自动执行

### 15.3 任务控制

**输入**
- 暂停、恢复、终止、手动触发请求

**实现位置**
- `modules/orchestration/run/scheduler.py`
- `modules/orchestration/run/engine.py`
- 前端控制区：`modules/frontend_client/web/src/components/MyComponent/ActionToolbar.tsx`

**处理动作**
- 同步控制 schedule/run 状态。

**输出/交付物**
- 控制结果

**验收标准**
- 控制后状态与执行一致

### 15.4 失败恢复机制

**输入**
- 失败事件、checkpoint、重试策略

**实现位置**
- `modules/orchestration/run/scheduler.py`
- `modules/orchestration/run/engine.py`
- `modules/audit_trace/store/run_store.py`

**处理动作**
- 根据失败类型恢复或人工接管。
- 定义恢复优先级、自动重试与人工接管条件。

**输出/交付物**
- 恢复动作结果
- 恢复策略记录

**验收标准**
- 失败后可恢复
- 恢复动作可追踪可审计

---

## 16. 反馈闭环

### 16.1 结果反馈采集

**输入**
- 评分、评论、问题类型、场景

**实现位置**
- 前端反馈上下文：`modules/frontend_client/web/src/components/MyComponent/FeedbackContext.tsx`
- 结果展示页：`modules/frontend_client/web/src/components/MyComponent/ResultTemplateRenderer.tsx`
- 后端存储建议接入 `modules/audit_trace/store/*`

**处理动作**
- 提交反馈并关联 run/asset/skill。
- 区分 run 反馈、skill 反馈、market 反馈三类对象。

**输出/交付物**
- feedback record

**验收标准**
- 反馈可查可用
- 能按对象类型聚合

### 16.2 推荐与排序

**输入**
- 用户记忆、资产历史、反馈、场景标签

**实现位置**
- `modules/business_logic/services/skill_router.py`
- `modules/business_logic/services/synthesizer.py`
- 前端列表页：`modules/frontend_client/web/src/components/MyComponent/LibraryPage.tsx`、`MarketPage.tsx`

**处理动作**
- 计算推荐分。
- 输出排序理由。
- 支持根据经验自动调整推荐权重。
- 让推荐结果可回溯到反馈、run summary 和记忆来源。

**输出/交付物**
- 推荐列表
- 排序解释
- 推荐权重调整结果

**验收标准**
- 推荐可随数据变化调整
- 推荐可解释其来源

### 16.3 主动召回与推荐解释

**输入**
- 当前任务
- 用户画像
- 历史会话/资产/反馈

**实现位置**
- `modules/business_logic/services/skill_router.py`
- `modules/business_logic/services/planner.py`
- 前端展示：`modules/frontend_client/web/src/components/MyComponent/CapabilityInfo.tsx`

**处理动作**
- 主动召回相关历史并解释原因。
- 将推荐理由与召回来源一并输出。

**输出/交付物**
- 召回解释对象
- 推荐解释对象

**验收标准**
- 用户能看懂系统为什么推荐和召回

---

## 17. 治理层

### 17.1 第三方依赖治理

**输入**
- skill/vendor/外部能力依赖列表

**实现位置**
- 建议集中在 `modules/data_ingest/skill_registry/*`、`modules/orchestration/skill_runtime/*`
- 依赖契约可放 `shared/schemas/skill_manifest.py`

**处理动作**
- 准入检查、风险标记、版本控制、回滚策略。
- 结合市场治理定义风险等级、禁用规则和自动检查触发点。

**输出/交付物**
- 风险报告
- 准入状态
- 回滚/禁用建议

**验收标准**
- 风险依赖可阻断发布
- 风险处理结果可审计

---

## 18. 验证层

### 18.1 单元/服务测试

**输入**
- 核心模块代码

**实现位置**
- `tests/service/*`
- `tests/business_logic/*`
- `tests/test_run_kernel_phase_*.py`
- `tests/skill_library/*`
- `tests/audit_trace/*`

**处理动作**
- 为核心路径补测试。
- 覆盖 run、memory、plan、role、recovery、feedback 的关键逻辑。

**输出/交付物**
- 单测、服务测试、回归测试

**验收标准**
- 改核心逻辑时能快速发现回归
- 核心闭环具备稳定回归保障

### 18.2 端到端闭环验证

**输入**
- 输入目标、保存资产、发布、安装、调度、审计全链路

**实现位置**
- `tests/test_phase_6_e2e.py`
- 相关 frontend + api + run/store 链路

**处理动作**
- 搭建完整 E2E 业务流。

**输出/交付物**
- E2E 测试脚本
- 全链路通过结果

**验收标准**
- 一条业务链路可从头跑通到尾

---

## 19. 交付标准模板

每个功能最终交付时，建议至少包含下面四项：

1. **代码落点**
   - 具体改了哪些模块/文件
2. **接口交付**
   - 新增或修改了哪些 API / schema / store
3. **页面或可见结果**
   - 前端有哪些变化，用户能看到什么
4. **测试交付**
   - 哪些单测、服务测、E2E 测试通过

如果一项功能没有这四项中的至少三项，通常说明还停留在“概念实现”阶段，不算真正交付。

---

## 20. 建议下一步拆分方式

如果你要继续让开发更容易执行，下一步建议把本文件再拆成四类任务单：

- **后端改造清单**：按模块列出具体文件和 API
- **前端改造清单**：按页面和组件列出改动点
- **共享契约清单**：按 `shared/schemas/*` 列出字段变化
- **测试清单**：按场景列出必须新增的测试
