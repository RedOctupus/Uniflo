# 阶段 6：反馈、记忆、推荐与自学习闭环

## 阶段目标

在前五个阶段形成稳定的 run、skill、asset、market 和 scheduler 数据后，建立反馈采集、用户记忆、资产记忆、推荐排序和自学习闭环。阶段 6 的重点是让系统根据历史经验持续变好。

## 阶段交付给用户的结果

- 用户可以对 run 结果、Skill 和市场项提供反馈
- Skill 详情会展示历史效果、成功率、失败原因和反馈评分
- 系统会优先推荐历史效果更好的 Skill
- 系统在执行前会主动召回相关历史、偏好和推荐理由
- run 总结和反馈可以回写到用户记忆和资产记忆

## 任务 1 建立 run / skill / market 三类反馈采集与聚合

[对应需求：16.1 结果反馈采集](../implementation_framework_core_function_requirements.md#161-结果反馈采集)

### 这个任务要做什么

统一采集 run、skill 和 market 三类反馈，并把它们存储和聚合起来。阶段 6 的学习和推荐都要依赖这些反馈数据。

### 涉及模块与代码位置

- `shared/schemas/*`
- `modules/frontend_client/web/src/components/MyComponent/FeedbackContext.tsx`
- `modules/orchestration/api/run_service.py`
- `modules/orchestration/api/asset_models.py`
- `modules/orchestration/api/market_models.py`
- `modules/audit_trace/store/*`

### 各模块具体要做什么

#### 共享契约

- 定义对象类型、对象 ID、评分、评论、问题类型和场景
- 输入：反馈对象、评分、文本评论
- 输出：统一 feedback schema
- 交付：反馈契约

#### 前端

- 在结果页、资产页和市场页挂载统一反馈入口
- 输入：对象类型、对象 ID、用户评分、评论
- 输出：反馈提交请求
- 交付：统一反馈 UI

#### API 与存储

- 校验对象存在
- 写入反馈记录
- 按对象聚合评分和问题类型
- 输入：反馈请求、对象标识
- 输出：反馈记录、聚合数据
- 交付：反馈存储与聚合

### 如何整合这些模块的结果

1. 前端通过统一反馈入口提交反馈
2. `run_service`、`asset_models`、`market_models` 接收并校验对象存在性
3. `store` 保存原始反馈并计算聚合结果
4. 聚合结果再供推荐和记忆模块使用

### 整合后的验收方式

- 用户能给 run、skill 和 market 提交反馈
- 反馈数据可按对象聚合查询
- 同一对象的反馈可以稳定汇总

## 任务 2 建立 User Memory、用户画像和长期偏好存储

[对应需求：2.2 User Memory](../implementation_framework_core_function_requirements.md#22-user-memory)、[2.5 用户画像与人格连续性](../implementation_framework_core_function_requirements.md#25-用户画像与人格连续性)

### 这个任务要做什么

建立用户长期记忆，保存偏好、风格标签、来源和置信度，并让这些信息跨会话持续存在。阶段 6 里用户画像要成为默认输入，而不是临时补充。

### 涉及模块与代码位置

- `shared/schemas/*`
- `modules/audit_trace/store/*`
- `modules/orchestration/api/chat_service.py`
- `modules/business_logic/services/planner.py`
- `modules/frontend_client/web/src/components/MyComponent/SettingsPage.tsx`

### 各模块具体要做什么

#### 共享契约

- 定义偏好、来源、置信度、更新时间等字段
- 输入：长期偏好、画像标签、来源证据
- 输出：user memory schema
- 交付：用户记忆契约

#### memory store

- 提供 CRUD 和查询
- 保存用户画像和长期偏好
- 输入：画像更新、偏好调整、来源信息
- 输出：memory 记录和检索结果
- 交付：用户记忆持久化

#### `chat_service.py` / `planner.py`

- 在会话和计划阶段读取用户画像
- 根据偏好调整输出风格和澄清策略
- 输入：用户画像、memory pack、当前需求
- 输出：个性化会话和规划结果
- 交付：画像参与决策

#### 前端

- 在设置页展示和编辑用户偏好相关配置
- 输入：记忆对象、偏好表单
- 输出：偏好更新请求
- 交付：画像管理入口

### 如何整合这些模块的结果

1. `memory store` 保存并更新用户画像
2. `chat_service` 在创建 session 时读取画像
3. `planner` 使用画像调整策略
4. `SettingsPage` 让用户查看和修改偏好

### 整合后的验收方式

- 用户偏好跨会话保留
- 画像可以影响后续协作和推荐
- 画像信息可以被前端管理

## 任务 3 完善 Session Memory 摘要和跨会话恢复

[对应需求：2.1 Session Memory](../implementation_framework_core_function_requirements.md#21-session-memory)

### 这个任务要做什么

把会话里的最近消息、摘要和关键实体沉淀成 Session Memory，并支持跨会话恢复。阶段 6 里长对话和历史上下文都要能稳定继续使用。

### 涉及模块与代码位置

- `modules/orchestration/api/chat_service.py`
- `modules/business_logic/services/synthesizer.py`
- `modules/audit_trace/store/*`
- `modules/frontend_client/web/src/components/MyComponent/ChatPage.tsx`

### 各模块具体要做什么

#### `chat_service.py`

- 维护最近消息和摘要引用
- 恢复会话时加载历史消息
- 输入：会话 ID、历史消息、摘要版本
- 输出：恢复后的会话上下文
- 交付：会话上下文管理

#### `synthesizer.py`

- 为长会话生成摘要
- 输入：长消息流、关键实体、历史上下文
- 输出：摘要文本、摘要结构、引用信息
- 交付：会话压缩能力

#### 存储层

- 保存摘要版本和引用关系
- 输入：摘要内容、版本号、关联会话
- 输出：可恢复的 session memory
- 交付：摘要存储

#### 前端

- 展示恢复后的消息列表
- 输入：session memory、历史消息
- 输出：会话恢复 UI
- 交付：恢复视图

### 如何整合这些模块的结果

1. `synthesizer` 生成摘要并写入存储
2. `chat_service` 在恢复时读取摘要与历史消息
3. 前端通过 `ChatPage` 展示恢复结果
4. 同一会话的历史上下文可持续接续

### 整合后的验收方式

- 长会话仍可继续使用
- 历史会话可稳定恢复
- 摘要和原始消息的关系可追踪

## 任务 4 建立 Asset Memory 聚合与历史效果指标

[对应需求：2.3 Asset Memory](../implementation_framework_core_function_requirements.md#23-asset-memory)

### 这个任务要做什么

为资产建立历史效果聚合，记录成功率、失败原因、反馈评分和使用场景。阶段 6 中这些数据会直接影响推荐和排序。

### 涉及模块与代码位置

- `modules/audit_trace/store/run_store.py`
- `modules/audit_trace/store/*`
- `modules/orchestration/api/asset_models.py`
- `modules/frontend_client/web/src/components/MyComponent/LibraryPage.tsx`

### 各模块具体要做什么

#### `run_store.py` / feedback store

- 按资产聚合历史 run 和反馈
- 统计成功率、失败原因和评分
- 输入：run 结果、反馈记录、资产关联
- 输出：历史效果指标、聚合视图
- 交付：资产效果计算

#### `asset_models.py`

- 输出资产效果指标和使用场景标签
- 输入：聚合数据、历史运行记录
- 输出：asset memory 视图
- 交付：资产效果 API

#### 前端

- 在资产列表和详情中展示历史效果
- 输入：效果指标、反馈分数、使用频率
- 输出：资产历史展示
- 交付：效果可见性

### 如何整合这些模块的结果

1. `run_store` 汇总 run 和反馈到资产级别
2. `asset_models` 读取聚合结果并输出视图
3. `LibraryPage` 展示历史效果
4. 推荐模块后续直接消费这些指标

### 整合后的验收方式

- 能查询某个资产的历史效果
- 历史效果能参与推荐排序
- 前端展示与后端聚合一致

## 任务 5 主动召回相似会话、偏好、资产和反馈并解释原因

[对应需求：2.4 主动记忆召回](../implementation_framework_core_function_requirements.md#24-主动记忆召回)、[16.3 主动召回与推荐解释](../implementation_framework_core_function_requirements.md#163-主动召回与推荐解释)

### 这个任务要做什么

让系统在执行前主动召回相关历史、偏好、资产和反馈，并告诉用户为什么召回这些内容。阶段 6 里解释能力是推荐可信度的一部分。

### 涉及模块与代码位置

- `modules/business_logic/services/skill_router.py`
- `modules/business_logic/services/planner.py`
- `modules/business_logic/services/synthesizer.py`
- `modules/frontend_client/web/src/components/MyComponent/CapabilityInfo.tsx`

### 各模块具体要做什么

#### `skill_router.py`

- 根据当前需求召回相似历史和相关资产
- 输入：需求对象、memory pack、资产历史
- 输出：召回候选和匹配原因
- 交付：主动召回能力

#### `planner.py`

- 使用召回结果决定复用或创建
- 输入：召回结果、当前目标、约束
- 输出：计划决策、使用说明
- 交付：召回参与规划

#### `synthesizer.py`

- 生成可读解释
- 输入：召回候选、匹配原因、历史效果
- 输出：解释文本和结构化说明
- 交付：召回解释能力

#### 前端

- 展示相关历史、推荐理由和替代候选
- 输入：召回结果、解释对象
- 输出：解释卡片和推荐面板
- 交付：召回可视化

### 如何整合这些模块的结果

1. `skill_router` 找到候选历史和资产
2. `planner` 决定是否使用这些候选
3. `synthesizer` 生成用户可读解释
4. `CapabilityInfo` 展示召回内容和原因

### 整合后的验收方式

- 用户能看懂为什么召回这些内容
- 召回结果不会污染当前任务语义
- 展示解释和决策保持一致

## 任务 6 组装 memory pack 并注入 planner / executor

[对应需求：2.6 记忆检索与注入](../implementation_framework_core_function_requirements.md#26-记忆检索与注入)、[2.7 记忆默认参与决策](../implementation_framework_core_function_requirements.md#27-记忆默认参与决策)

### 这个任务要做什么

把用户画像、会话摘要、资产记忆和运行总结拼装成 memory pack，并在规划和执行时默认注入。阶段 6 里记忆不再是“可选项”，而是默认输入。

### 涉及模块与代码位置

- `shared/schemas/*`
- `modules/orchestration/api/chat_service.py`
- `modules/business_logic/services/planner.py`
- `modules/orchestration/run/engine.py`

### 各模块具体要做什么

#### 共享契约

- 定义 memory pack 的来源、内容、置信度和使用位置
- 输入：user memory、session memory、asset memory、summary
- 输出：memory pack schema
- 交付：统一记忆容器

#### `chat_service.py`

- 在 run 创建前组装 memory pack
- 输入：会话信息、用户画像、历史摘要
- 输出：注入到 planner 的记忆包
- 交付：会话侧注入

#### `planner.py` / `run/engine.py`

- 使用 memory pack 生成计划和执行约束
- 避免把无关记忆全部塞进执行上下文
- 输入：memory pack、目标、约束
- 输出：更个性化但仍受控的计划与执行上下文
- 交付：默认记忆参与决策

### 如何整合这些模块的结果

1. `chat_service` 收集多个记忆源并组装 `memory pack`
2. `planner` 消费该包生成计划
3. `run_engine` 在执行时继承必要记忆
4. 结果回写审计，保证记忆使用透明

### 整合后的验收方式

- 计划不显式传入记忆时也会自动读取历史
- 记忆注入后不会破坏任务语义
- 记忆使用可在审计中追踪

## 任务 7 基于记忆和反馈做推荐排序并输出解释

[对应需求：16.2 推荐与排序](../implementation_framework_core_function_requirements.md#162-推荐与排序)

### 这个任务要做什么

用用户记忆、资产历史、反馈和场景标签计算推荐排序，并给出推荐解释。阶段 6 里推荐必须是可解释的，而不是黑盒排序。

### 涉及模块与代码位置

- `modules/business_logic/services/skill_router.py`
- `modules/business_logic/services/synthesizer.py`
- `modules/orchestration/api/asset_models.py`
- `modules/orchestration/api/market_models.py`
- `modules/frontend_client/web/src/components/MyComponent/LibraryPage.tsx`

### 各模块具体要做什么

#### `skill_router.py` / `synthesizer.py`

- 计算推荐分
- 保存评分来源和解释
- 输入：记忆数据、反馈、资产历史、场景标签
- 输出：推荐列表、评分解释、权重调整结果
- 交付：推荐引擎与解释器

#### `asset_models.py` / `market_models.py`

- 返回排序解释
- 提供推荐结果所需数据
- 输入：推荐分、候选资产、市场项
- 输出：前端可消费的推荐视图
- 交付：推荐数据接口

#### 前端

- 在个人空间和市场列表展示推荐理由
- 输入：推荐对象、解释、评分来源
- 输出：推荐卡片和说明
- 交付：推荐展示 UI

### 如何整合这些模块的结果

1. `skill_router` 计算候选推荐分
2. `synthesizer` 生成解释和权重来源
3. `asset_models` 与 `market_models` 输出统一推荐视图
4. `LibraryPage` 显示推荐结果和解释

### 整合后的验收方式

- 推荐会随数据变化而调整
- 用户能看懂推荐来源
- 推荐排序和解释保持一致

## 任务 8 将 run summary、高价值反馈和高频模式写回记忆

[对应需求：9.7 运行总结驱动的记忆回写](../implementation_framework_core_function_requirements.md#97-运行总结驱动的记忆回写)

### 这个任务要做什么

把高价值 run summary、反馈和高频模式写回 user memory 或 asset memory，形成可持续积累的经验库。阶段 6 里学习必须能回写，而不是只停留在展示。

### 涉及模块与代码位置

- `modules/business_logic/services/synthesizer.py`
- `modules/audit_trace/store/*`
- `modules/orchestration/api/chat_service.py`

### 各模块具体要做什么

#### `synthesizer.py`

- 判断哪些 summary 和反馈值得写回
- 提取高价值经验
- 输入：run summary、反馈、成功模式、失败模式
- 输出：可写回的记忆条目
- 交付：记忆回写决策

#### 存储与 API

- 写入 user memory 或 asset memory
- 记录来源和置信度
- 输入：记忆条目、写回目标
- 输出：更新后的 memory 记录
- 交付：记忆更新

#### `chat_service.py`

- 在合适时机触发写回
- 输入：完成的 run、summary、反馈
- 输出：写回任务和结果
- 交付：回写触发点

### 如何整合这些模块的结果

1. `synthesizer` 挑选高价值经验
2. `chat_service` 在 run 完成后触发写回
3. 存储层更新 user memory / asset memory
4. 后续召回和推荐直接消费这些更新

### 整合后的验收方式

- 历史经验可以在后续任务中被召回
- 回写过程可追踪
- 记忆更新不会覆盖低置信度信息

## 任务 9 串联总结、反馈、推荐、Skill 更新和记忆写回的学习闭环

[对应需求：9.6 经验驱动的自我学习闭环](../implementation_framework_core_function_requirements.md#96-经验驱动的自我学习闭环)

### 这个任务要做什么

把总结、反馈、推荐、Skill 更新和记忆写回串成完整学习闭环。阶段 6 的最终目标是让系统可以基于历史运行持续优化。

### 涉及模块与代码位置

- `modules/business_logic/services/synthesizer.py`
- `modules/business_logic/services/skill_router.py`
- `modules/audit_trace/store/*`
- `modules/orchestration/api/run_service.py`

### 各模块具体要做什么

#### 学习闭环服务

- 在 run 完成或收到反馈后触发闭环
- 生成经验摘要
- 更新推荐权重
- 写回记忆
- 输入：run 结果、反馈、历史效果、记忆状态
- 输出：闭环执行结果、更新记录
- 交付：学习闭环编排

#### 审计

- 记录闭环执行结果
- 避免静默修改
- 输入：闭环事件、更新详情
- 输出：审计事件
- 交付：学习过程可追踪

### 如何整合这些模块的结果

1. `run_service` 或反馈事件触发闭环
2. `synthesizer` 产出经验摘要和更新建议
3. `skill_router` 调整推荐策略
4. `store` 与审计层写回记忆并记录全过程

### 整合后的验收方式

- 系统可以持续利用历史经验优化后续行为
- 闭环过程可追踪
- 更新后的行为可以在后续推荐中体现

## 任务 10 根据运行历史和反馈生成 Skill 优化建议

[对应需求：8.8 Skill 自我改进](../implementation_framework_core_function_requirements.md#88-skill-自我改进)

### 这个任务要做什么

分析运行历史、反馈评分、复用率和失败模式，生成 Skill 优化建议。阶段 6 里这一步让 Skill 具备演化能力。

### 涉及模块与代码位置

- `modules/business_logic/services/synthesizer.py`
- `modules/orchestration/api/asset_models.py`
- `modules/data_ingest/skill_registry/validator.py`
- `modules/frontend_client/web/src/components/MyComponent/LibraryPage.tsx`

### 各模块具体要做什么

#### `synthesizer.py`

- 识别低评分原因和失败模式
- 生成优化建议
- 输入：run 历史、反馈分、失败原因、复用频次
- 输出：优化建议、风险提示、版本参考
- 交付：Skill 自我改进分析

#### `asset_models.py` / `validator.py`

- 将建议挂到 Skill 详情
- 对草案做后续检查
- 输入：优化建议、资产状态、校验需求
- 输出：带建议的 skill detail
- 交付：建议展示与校验联动

#### 前端

- 在资产详情中展示建议
- 输入：优化建议、失败统计、历史效果
- 输出：建议区域和提示
- 交付：优化建议 UI

### 如何整合这些模块的结果

1. `synthesizer` 汇总失败与反馈模式
2. `validator` 辅助判断建议是否会影响结构或权限
3. `asset_models` 把建议写入详情视图
4. `LibraryPage` 展示优化建议给用户

### 整合后的验收方式

- Skill 可以根据历史使用情况持续优化
- 优化建议可被查看和追踪
- 建议与反馈数据来源一致

## 任务 11 覆盖反馈提交、记忆写回、主动召回、推荐排序和自学习测试

[对应需求：18.1 单元/服务测试](../implementation_framework_core_function_requirements.md#181-单元服务测试)、[18.2 端到端闭环验证](../implementation_framework_core_function_requirements.md#182-端到端闭环验证)

### 这个任务要做什么

为反馈、记忆、推荐和自学习补测试，验证阶段 6 的闭环不会因回归而失效。阶段 6 的测试重点是“数据变化后行为真的会变”。

### 涉及模块与代码位置

- `tests/service/*`
- `tests/business_logic/*`
- `tests/audit_trace/*`
- `tests/test_phase_6_e2e.py`

### 各模块具体要做什么

#### 测试覆盖

- 反馈提交和聚合
- memory pack 注入和召回解释
- 推荐排序随反馈变化
- run summary 写回 memory
- 端到端学习闭环

#### 测试输入输出

- 输入：反馈样例、历史数据、记忆状态、推荐场景
- 输出：断言结果、排序变化、写回记录
- 交付：闭环测试集

### 如何整合这些模块的结果

1. 单元测试覆盖各服务的核心逻辑
2. 服务测试覆盖反馈、召回和推荐整合
3. E2E 测试验证闭环从输入到写回是否真正生效
4. 失败场景确保回归能被及时发现

### 整合后的验收方式

- 反馈、记忆和推荐能力有稳定测试覆盖
- 闭环行为变化能被验证
- 回写、召回、排序三个环节一致

## 本阶段不做但要预留的内容

- 新的市场治理机制
- 更复杂的调度编排

这些能力会在后续演进中继续复用本阶段建立的反馈、记忆和推荐基础。
