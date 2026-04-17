# 阶段 2：Skill 复用、动态创建与多智能体协作

## 阶段目标

在 [阶段 1](./phase_1_run_and_plan_control.md) 的 `Run` 和 `Plan` 基础上，先优先复用个人空间已有二级 Skill；如果没有合适 Skill，再通过多智能体协作动态创建新的二级 Skill。阶段 2 的重点是让系统“先找现成能力，再创建缺失能力”，并把整个过程解释清楚、可追踪。

## 阶段交付给用户的结果

- 系统优先检索用户个人空间已有二级 Skill
- 前端可以看到命中原因、未命中原因和替代候选
- 命中时通过统一 `Run` 执行已有二级 Skill
- 未命中时进入动态创建流程，并展示阶段进度
- 用户可以看到依赖分析、远程安装、本地创建和校验过程

## 任务 1 建立二级 Skill 正式对象与资产契约

[对应需求：7.1 二级 Skill 正式对象](../implementation_framework_core_function_requirements.md#71-二级-skill-正式对象)、[8.6 注册与入库](../implementation_framework_core_function_requirements.md#86-注册与入库)

### 这个任务要做什么

把二级 Skill 从“流程中的临时语义”变成正式资产对象，统一它的名称、描述、版本、步骤、输入输出、来源、状态和依赖字段。阶段 2 的所有复用、执行和创建，都要围绕这个正式对象进行。

### 涉及模块与代码位置

- `shared/schemas/assets.py`
- `shared/schemas/skill_manifest.py`
- `shared/schemas/skill_source.py`
- `modules/orchestration/api/asset_models.py`
- `modules/orchestration/api/store.py`
- `modules/orchestration/api/run_service.py`
- `modules/orchestration/run/engine.py`

### 各模块具体要做什么

#### `shared/schemas/assets.py`

- 定义二级 Skill 资产字段、状态、版本和 owner 关系
- 输入：资产元数据、来源、版本、状态
- 输出：统一资产 schema
- 交付：二级 Skill 资产基础契约

#### `shared/schemas/skill_manifest.py`

- 定义 manifest 中的步骤、输入输出、依赖和权限字段
- 输入：技能定义、依赖信息、发布参数
- 输出：标准化 manifest
- 交付：可注册、可安装、可执行的 manifest 结构

#### `shared/schemas/skill_source.py`

- 定义来源、来源类型、下载地址、可信度、版本范围
- 输入：本地、远程、市场或个人来源信息
- 输出：统一来源对象
- 交付：来源追踪字段

#### `modules/orchestration/api/asset_models.py`

- 提供二级 Skill 的 CRUD、查询和视图对象
- 输入：资产信息、筛选条件、分页参数
- 输出：资产详情、列表、状态视图
- 交付：资产访问层

#### `modules/orchestration/api/store.py`

- 持久化二级 Skill、manifest、来源和索引
- 输入：资产对象、更新操作、查询条件
- 输出：持久化结果和检索结果
- 交付：资产存储与索引

#### `modules/orchestration/api/run_service.py`

- 在 run 详情里返回关联的二级 Skill 资产
- 输入：`run_id`
- 输出：关联资产、运行状态、执行关系
- 交付：run 与资产的联动查询

#### `modules/orchestration/run/engine.py`

- 在 run 生命周期中接入二级 Skill 资产引用
- 输入：`skill_id`、执行参数、run 上下文
- 输出：执行中的 `Run` 与资产绑定
- 交付：run 与 skill 的统一调度入口

### 如何整合这些模块的结果

1. `assets.py` 和 `skill_manifest.py` 先定义统一数据结构
2. `store.py` 负责真正保存和读取这些结构
3. `asset_models.py` 面向 API 封装资产视图
4. `run_service.py` 和 `run/engine.py` 把资产引用接入执行链路

### 整合后的验收方式

- 二级 Skill 可以独立存储和查询
- 资产字段与 manifest 字段保持一致
- run 中能够准确引用二级 Skill 资产

## 任务 2 实现个人空间二级 Skill 检索与候选排序

[对应需求：6.1 二级 Skill 检索引擎](../implementation_framework_core_function_requirements.md#61-二级-skill-检索引擎)

### 这个任务要做什么

让系统能从用户个人空间里检索候选二级 Skill，并结合需求文本、历史效果、依赖可用性和用户偏好做排序和过滤。阶段 2 里这一步决定“是不是可以直接复用现有能力”。

### 涉及模块与代码位置

- `modules/business_logic/services/skill_router.py`
- `modules/business_logic/models/skill_route.py`
- `modules/orchestration/api/asset_models.py`
- `modules/orchestration/api/store.py`
- `modules/data_ingest/skill_registry/registry.py`
- `modules/business_logic/services/planner.py`

### 各模块具体要做什么

#### `skill_router.py`

- 接收结构化需求、约束、历史偏好和上下文
- 从个人资产中召回候选二级 Skill
- 按匹配度、历史效果、依赖情况排序
- 输入：`skill_route`、需求对象、候选资产列表
- 输出：排序结果、过滤结果、建议执行项
- 交付：候选检索和排序能力

#### `skill_route.py`

- 定义技能路由请求和路由结果模型
- 输入：需求、标签、目标、约束
- 输出：可供 router 使用的结构化输入
- 交付：router 与 planner 的中间契约

#### `asset_models.py` / `store.py`

- 提供按 owner、状态、标签、输入输出过滤的查询能力
- 为排序提供历史运行信息、引用信息和可用性信息
- 输入：检索条件、分页参数
- 输出：候选资产列表、历史效果字段
- 交付：候选召回数据源

#### `registry.py`

- 提供一级依赖可用性信息
- 帮助判断候选是否真正可执行
- 输入：依赖查询、版本要求
- 输出：依赖可用性和缺失情况
- 交付：候选可执行性判断

#### `planner.py`

- 将候选结果纳入计划决策
- 决定复用还是进入创建分支
- 输入：候选列表、解释对象、需求对象
- 输出：计划中的 skill 决策
- 交付：规划与检索联动

### 如何整合这些模块的结果

1. `skill_router` 向 `store` 请求候选资产
2. `registry` 补充候选的依赖可用性
3. `planner` 根据排序和可执行性做最终决策
4. 结果写回 `run_service` 和 `run` 供前端展示

### 整合后的验收方式

- 输入需求后能返回候选 Skill
- 结果有稳定排序
- 不可用的候选会被过滤掉
- 规划层能基于候选做出复用决策

## 任务 3 输出命中解释、未命中原因和替代建议

[对应需求：6.2 Skill 命中解释器](../implementation_framework_core_function_requirements.md#62-skill-命中解释器)

### 这个任务要做什么

把检索结果从“一个最终选择”变成“可解释的选择过程”，让用户看得懂为什么命中、为什么没命中、有哪些替代方案。阶段 2 里解释能力和检索能力同样重要。

### 涉及模块与代码位置

- `modules/business_logic/services/skill_router.py`
- `modules/business_logic/models/skill_route.py`
- `shared/schemas/*`
- `modules/orchestration/api/run_service.py`
- `modules/frontend_client/web/src/components/MyComponent/CapabilityInfo.tsx`

### 各模块具体要做什么

#### `skill_router.py`

- 拆分评分来源并生成解释
- 输出命中原因、未命中原因、候选对比和替代建议
- 输入：候选列表、需求、依赖信息、历史效果
- 输出：解释对象、候选评分、建议列表
- 交付：可解释检索结果

#### `skill_route.py` 与 `shared/schemas/*`

- 定义解释对象结构，包括评分、规则、候选、替代建议
- 输入：router 的评分细节
- 输出：前端和 API 可消费的解释 schema
- 交付：解释数据契约

#### `run_service.py`

- 在 run 详情和 plan 阶段返回解释对象
- 输入：`run_id`、决策结果
- 输出：命中解释、未命中解释、替代项
- 交付：接口级解释输出

#### `CapabilityInfo.tsx`

- 展示命中结果、过滤原因和替代建议
- 输入：解释对象、候选列表
- 输出：用户可读的解释 UI
- 交付：解释可视化

### 如何整合这些模块的结果

1. `skill_router` 产生解释对象
2. `run_service` 将解释对象挂到 run 详情里
3. `CapabilityInfo` 直接消费解释对象进行展示
4. 用户看到的解释与后台决策保持一致

### 整合后的验收方式

- 用户可以看懂系统为什么推荐该 Skill
- 用户可以看懂系统为什么没选某个候选
- 前端展示和后端评分结果一致

## 任务 4 通过统一 Run 执行已有二级 Skill

[对应需求：7.2 二级 Skill 执行引擎](../implementation_framework_core_function_requirements.md#72-二级-skill-执行引擎)、[8.2 Skill 执行引擎](../implementation_framework_core_function_requirements.md#82-skill-执行引擎)

### 这个任务要做什么

把选中的二级 Skill 通过统一 `Run` 运行起来，并把执行日志、错误和产物都映射回 run 审计。阶段 2 的执行不再是“单纯调用一个工具”，而是“作为 Run 的一部分执行”。

### 涉及模块与代码位置

- `modules/orchestration/skill_runtime/engine.py`
- `modules/orchestration/skill_runtime/models.py`
- `modules/orchestration/runtime/tools/skill_engine_tool.py`
- `modules/orchestration/run/engine.py`
- `modules/orchestration/api/run_service.py`
- `modules/audit_trace/store/run_store.py`

### 各模块具体要做什么

#### `skill_runtime/engine.py`

- 接收 `skill_id`、执行参数、上下文
- 按 skill 定义执行步骤
- 输出：执行结果、步骤日志、失败信息
- 交付：二级 Skill 执行引擎

#### `skill_runtime/models.py`

- 定义 skill 执行请求、执行状态和结果模型
- 输入：skill 执行参数
- 输出：统一的执行 schema
- 交付：执行契约

#### `skill_engine_tool.py`

- 作为 run 内部调用 skill 的工具适配器
- 输入：skill 请求、执行上下文
- 输出：工具执行结果、异常、日志
- 交付：run 与 skill runtime 的桥接

#### `run/engine.py`

- 将 skill 执行纳入 `Run` 生命周期
- 记录执行阶段和状态变化
- 输入：执行指令、skill 结果
- 输出：run 状态、run event、checkpoint
- 交付：统一执行主线

#### `run_service.py`

- 暴露 skill 执行相关的 run 详情
- 输入：`run_id`
- 输出：执行状态、日志、产物引用
- 交付：执行结果查询接口

#### `run_store.py`

- 保存执行步骤、日志、错误和产物引用
- 输入：执行事件、失败原因、产物信息
- 输出：可回放审计数据
- 交付：执行审计沉淀

### 如何整合这些模块的结果

1. `run_engine` 决定执行哪个 `skill_id`
2. `skill_engine_tool` 调用 `skill_runtime/engine.py`
3. `skill_runtime` 返回结果后写入 `run_store`
4. `run_service` 向前端输出统一执行视图

### 整合后的验收方式

- 指定 Skill 可被执行
- 失败可以定位到具体步骤
- skill 执行与 run 审计一致
- 前端能看到完整执行状态

## 任务 5 未命中时生成二级 Skill 草案与创建报告

[对应需求：7.3 二级 Skill 创建引擎](../implementation_framework_core_function_requirements.md#73-二级-skill-创建引擎)

### 这个任务要做什么

当没有合适 Skill 可复用时，系统要能把用户目标拆成草案、依赖图和产物模板，并生成创建报告，作为后续动态创建的起点。阶段 2 里这一步承接“复用失败”的场景。

### 涉及模块与代码位置

- `modules/orchestration/agents/skill_factory.py`
- `modules/orchestration/planning/planning.py`
- `modules/orchestration/planning/flow_factory.py`
- `modules/orchestration/workflow/runner.py`
- `modules/orchestration/workflow/models.py`
- `modules/audit_trace/store/run_store.py`

### 各模块具体要做什么

#### `skill_factory.py`

- 把需求转成二级 Skill 草案
- 生成步骤、依赖图、产物模板和说明
- 输入：需求、目标、上下文、约束
- 输出：草案、模板、创建报告
- 交付：创建前的结构化起点

#### `planning.py` / `flow_factory.py`

- 把创建流程拆成可执行阶段
- 组织多阶段流程和分支
- 输入：草案和任务目标
- 输出：阶段流、流程步骤、执行计划
- 交付：创建流程编排

#### `workflow/runner.py` / `workflow/models.py`

- 负责执行创建链路并记录过程状态
- 输入：创建计划、阶段结果
- 输出：流程执行结果和阶段状态
- 交付：创建流程运行器

#### `run_store.py`

- 保存草案、创建报告和阶段结果
- 输入：流程事件、产物、草案版本
- 输出：可追踪记录
- 交付：创建过程审计

### 如何整合这些模块的结果

1. `skill_factory` 先生成草案和依赖图
2. `planning` / `flow_factory` 把草案转成流程步骤
3. `workflow/runner` 执行流程并回写状态
4. `run_store` 保存创建报告和阶段结果

### 整合后的验收方式

- 未命中时可以进入创建流程
- 草案可被继续完善并再次执行
- 创建报告包含足够的信息供后续校验

## 任务 6 完成一级 Skill 注册、依赖解析与远程安装

[对应需求：8.1 Skill Registry](../implementation_framework_core_function_requirements.md#81-skill-registry)、[8.3 一级 Skill 依赖解析](../implementation_framework_core_function_requirements.md#83-一级-skill-依赖解析)、[8.4 远程检索与安装](../implementation_framework_core_function_requirements.md#84-远程检索与安装)

### 这个任务要做什么

让一级 Skill 的注册、解析、安装和失败回退都具备标准流程。阶段 2 里这部分负责把“缺失能力”的外部依赖补齐。

### 涉及模块与代码位置

- `modules/data_ingest/skill_registry/registry.py`
- `modules/data_ingest/skill_registry/parser.py`
- `modules/data_ingest/skill_registry/factory.py`
- `modules/data_ingest/skill_registry/models.py`
- `modules/data_ingest/skill_registry/sources/base.py`
- `modules/data_ingest/skill_registry/sources/manager.py`
- `modules/data_ingest/skill_registry/sources/github.py`
- `modules/data_ingest/skill_registry/sources/skillhub.py`
- `modules/data_ingest/skill_registry/sources/skillsmp.py`
- `modules/orchestration/workflow/skill_resolution.py`
- `shared/schemas/skill_manifest.py`

### 各模块具体要做什么

#### `registry.py`

- 扫描并注册本地 Skill
- 输出统一元数据
- 输入：文件系统目录、manifest、来源数据
- 输出：registry 记录、索引、状态
- 交付：注册表核心能力

#### `parser.py` / `factory.py`

- 解析 manifest、README、入口和测试声明
- 规范化技能元数据
- 输入：Skill 文件、manifest、README
- 输出：标准技能模型
- 交付：技能元数据解析

#### `sources/*`

- 负责远程检索、地址管理和安装候选
- 输入：技能名称、依赖、版本范围
- 输出：远程候选、下载地址、安装结果
- 交付：远程来源访问能力

#### `skill_resolution.py`

- 递归解析依赖树
- 发现缺失项、冲突项和循环依赖
- 输入：manifest、registry、source manager
- 输出：依赖树、缺失列表、冲突说明
- 交付：依赖解析编排

#### `skill_manifest.py`

- 提供依赖、输入输出和权限字段的标准 schema
- 输入：技能定义
- 输出：可解析的 manifest
- 交付：统一依赖描述

### 如何整合这些模块的结果

1. `registry` 先发现本地可用技能
2. `skill_resolution` 根据 `manifest` 递归解析依赖
3. `sources` 提供远程安装候选和安装结果
4. 解析结果回写 `run_store` 和 `run_service`

### 整合后的验收方式

- 新 Skill 可被发现和注册
- 缺失依赖可被解析并尝试安装
- 安装失败时有清晰回退结果
- 依赖解析结果可追踪

## 任务 7 远程无结果时本地创建一级 Skill 草案并完成校验

[对应需求：8.5 本地创建一级 Skill](../implementation_framework_core_function_requirements.md#85-本地创建一级-skill)、[8.7 Skill 质量校验](../implementation_framework_core_function_requirements.md#87-skill-质量校验)

### 这个任务要做什么

当远程源没有合适结果时，系统要在本地生成一级 Skill 草案、注册为草案状态，并对结构、依赖、描述、测试和权限进行基础校验。阶段 2 的目标是让“没有现成能力”时也能得到一个合格起点。

### 涉及模块与代码位置

- `modules/orchestration/runtime/tools/skill_factory.py`
- `modules/orchestration/runtime/tools/skillhub.py`
- `modules/data_ingest/skill_registry/registry.py`
- `modules/data_ingest/skill_registry/validator.py`
- `modules/orchestration/api/store.py`
- `tests/skill_library/*`

### 各模块具体要做什么

#### `skill_factory.py` / `skillhub.py`

- 生成目录、manifest、说明和基础测试入口
- 把草案标记为本地创建来源
- 输入：技能需求、目录目标、模板
- 输出：草案目录、manifest、README、初始测试
- 交付：本地生成能力

#### `registry.py`

- 以草案状态注册新 Skill
- 让草案也能被后续管理和查询
- 输入：草案文件、元数据、来源
- 输出：draft registry 记录
- 交付：草案入库

#### `validator.py`

- 校验结构、依赖、描述、测试和权限
- 输出 error / warn / info
- 输入：草案、依赖树、测试配置
- 输出：校验结果、阻断原因
- 交付：基础质量门禁

#### `store.py`

- 记录草案来源、版本和校验状态
- 输入：草案对象、校验结果
- 输出：可查询的草案记录
- 交付：草案持久化

### 如何整合这些模块的结果

1. `skill_factory` 生成草案
2. `validator` 先做基础检查
3. `registry` 以 draft 状态注册
4. `store` 保存草案和校验记录

### 整合后的验收方式

- 远程无结果时可自动生成草案
- 草案能被注册和继续完善
- 不合格的 Skill 不能进入正式状态

## 任务 8 落地 planner / resolver / creator / executor 分层

[对应需求：10.1 planner / resolver / creator / executor 分层](../implementation_framework_core_function_requirements.md#101-planner--resolver--creator--executor-分层)

### 这个任务要做什么

把一次复杂流程拆成多个职责清晰的角色，让每个角色只做自己该做的事：planner 负责规划，resolver 负责检索，creator 负责创建，executor 负责执行。阶段 2 要先把角色边界理顺。

### 涉及模块与代码位置

- `modules/business_logic/services/planner.py`
- `modules/business_logic/services/skill_router.py`
- `modules/orchestration/workflow/skill_resolution.py`
- `modules/orchestration/run/engine.py`
- `modules/orchestration/agents/skill_factory.py`
- `modules/orchestration/skill_runtime/engine.py`

### 各模块具体要做什么

#### `planner.py`

- 只负责生成计划，不直接安装或执行 Skill
- 输入：需求对象、约束、候选结果
- 输出：计划、决策说明
- 交付：规划职责单一化

#### `skill_router.py`

- 只负责检索已有能力和输出候选解释
- 输入：结构化需求、资产候选
- 输出：候选结果、解释、排序
- 交付：检索职责单一化

#### `skill_resolution.py`

- 只负责分析依赖和定位缺失项
- 输入：manifest、registry、来源信息
- 输出：依赖树、安装建议、缺失报告
- 交付：解析职责单一化

#### `skill_factory.py`

- 只负责创建缺失能力的草案或新资产
- 输入：目标、需求、依赖图
- 输出：草案、创建报告、模板
- 交付：创建职责单一化

#### `skill_runtime/engine.py`

- 只负责执行已确定的 Skill
- 输入：skill_id、执行参数、上下文
- 输出：执行结果、步骤状态
- 交付：执行职责单一化

### 如何整合这些模块的结果

1. `planner` 向 `resolver` 传递计划目标
2. `resolver` 返回候选和依赖结论
3. 若未命中则 `creator` 生成草案
4. 若命中则 `executor` 运行 Skill
5. `run_engine` 统一把各角色结果写回 `Run`

### 整合后的验收方式

- 各角色可以独立测试
- 不存在互相穿透职责的情况
- 同一个任务在不同角色间传递的数据结构一致

## 任务 9 实现 Coordinator / SubAgentTask 拆分、追踪和汇总

[对应需求：10.2 Coordinator / SubAgentTask](../implementation_framework_core_function_requirements.md#102-coordinator--subagenttask)

### 这个任务要做什么

把复杂任务拆成多个子任务，由 Coordinator 统一调度、追踪和汇总结果。阶段 2 的多智能体协作从这里开始正式落地。

### 涉及模块与代码位置

- `modules/orchestration/run/coordinator.py`
- `modules/orchestration/run/subtasks.py`
- `shared/schemas/run.py`
- `modules/orchestration/api/run_service.py`
- `modules/frontend_client/web/src/components/MyComponent/BackendRunPage.tsx`

### 各模块具体要做什么

#### `coordinator.py`

- 接收复杂任务并拆分子任务
- 分发给不同角色执行
- 汇总结果和失败原因
- 输入：主任务、目标、依赖、角色约束
- 输出：子任务集合、调度结果、汇总结果
- 交付：协调器核心能力

#### `subtasks.py`

- 保存角色、输入、依赖、状态和结果摘要
- 支持子任务失败后的局部重试
- 输入：角色定义、子任务参数、执行结果
- 输出：子任务状态、摘要、重试信息
- 交付：子任务模型与状态管理

#### `shared/schemas/run.py`

- 扩展 `SubAgentTask`、依赖和子任务状态字段
- 输入：协调器结果、任务关系
- 输出：统一 schema
- 交付：多智能体数据契约

#### `run_service.py`

- 返回主任务和子任务的聚合视图
- 输入：`run_id`
- 输出：任务分解、执行状态、汇总结果
- 交付：对子任务可查询的 API

#### `BackendRunPage.tsx`

- 展示子任务状态、依赖和汇总结果
- 输入：run 详情、子任务列表
- 输出：可视化面板
- 交付：前端协作展示

### 如何整合这些模块的结果

1. `coordinator` 拆解任务并创建 `subtasks`
2. 各子任务执行结果写回 `run` 和 `run_store`
3. `run_service` 聚合子任务状态和汇总结果
4. `BackendRunPage` 展示拆分、进度和结果

### 整合后的验收方式

- 子任务状态可见
- 主任务能正确汇总子任务结果
- 子任务失败可以局部重试并记录原因

## 任务 10 将角色输出、子任务状态和创建阶段接入前端可视化

[对应需求：10.3 角色协议与阶段可视化](../implementation_framework_core_function_requirements.md#103-角色协议与阶段可视化)

### 这个任务要做什么

把阶段 2 里发生的检索、安装、创建、执行和子任务协作过程展示出来，让用户能看懂系统此刻是在做什么。阶段 2 的可视化重点是“解释过程”。

### 涉及模块与代码位置

- `modules/orchestration/api/run_service.py`
- `modules/frontend_client/web/src/components/MyComponent/BackendRunPage.tsx`
- `modules/frontend_client/web/src/components/MyComponent/CapabilityInfo.tsx`

### 各模块具体要做什么

#### `run_service.py`

- 聚合角色输出、子任务列表和阶段事件
- 输入：`run_id`
- 输出：阶段视图、角色输出、子任务状态
- 交付：统一过程数据

#### `BackendRunPage.tsx`

- 展示角色分工、依赖状态和汇总结果
- 输入：run 详情、流程事件、子任务信息
- 输出：前端可视化界面
- 交付：执行过程可视化

#### `CapabilityInfo.tsx`

- 展示复用或创建的决策依据
- 输入：命中解释、候选结果、未命中原因
- 输出：说明卡片
- 交付：决策说明 UI

### 如何整合这些模块的结果

1. `run_service` 聚合阶段和子任务数据
2. `BackendRunPage` 负责主界面展示
3. `CapabilityInfo` 负责展示复用/创建原因
4. 两个前端组件使用同一套 API 数据，不重复推断

### 整合后的验收方式

- 用户能看懂当前流程进展
- 复用与创建决策对用户透明
- 前后端展示数据一致

## 任务 11 记录能力关系并支持图谱查询

[对应需求：11.3 能力关系追踪](../implementation_framework_core_function_requirements.md#113-能力关系追踪)、[6.3 关系图谱与依赖可视化](../implementation_framework_core_function_requirements.md#63-关系图谱与依赖可视化)

### 这个任务要做什么

记录 skill、tool、MCP、agent 之间的调用关系，并让后续可以查询成图。阶段 2 里先把关系数据沉淀好，为后续图谱页和治理能力打基础。

### 涉及模块与代码位置

- `shared/schemas/trace_record.py`
- `modules/audit_trace/store/run_store.py`
- `modules/orchestration/runtime/tools/*`
- `modules/audit_trace/public_api.py`

### 各模块具体要做什么

#### `trace_record.py`

- 定义调用边、主体、客体、时间和权重字段
- 输入：调用关系
- 输出：标准追踪记录 schema
- 交付：能力关系契约

#### `run_store.py`

- 保存 run、skill、tool、MCP、agent 和 artifact 的关联
- 输入：追踪边、调用结果、来源信息
- 输出：关系索引和查询结果
- 交付：关系沉淀

#### `runtime/tools/*`

- 在调用时上报能力关系边
- 输入：工具执行、适配器调用、agent 触发
- 输出：trace record
- 交付：自动上报能力关系

#### `public_api.py`

- 提供图谱数据接口
- 输入：run_id、asset_id、skill_id
- 输出：节点和边的数据
- 交付：图谱查询 API

### 如何整合这些模块的结果

1. 运行时工具上报 trace edge
2. `run_store` 汇总和存储关系
3. `public_api` 输出节点边数据
4. 前端未来可以直接消费这些图谱数据

### 整合后的验收方式

- 可以查询一次 run 使用了哪些能力
- 调用关系可被复盘
- 节点和边可以构成完整图谱

## 任务 12 为 Skill 复用、动态创建和多智能体子任务补测试

[对应需求：18.1 单元/服务测试](../implementation_framework_core_function_requirements.md#181-单元服务测试)

### 这个任务要做什么

为阶段 2 的关键主路径和失败路径补齐测试，保证 Skill 复用、创建、安装、校验和多智能体子任务协作都不会轻易回归。

### 涉及模块与代码位置

- `tests/skill_library/*`
- `tests/service/*`
- `tests/test_run_kernel_phase_*.py`
- `tests/test_phase_6_e2e.py`

### 各模块具体要做什么

#### 测试覆盖

- 已有 Skill 命中并执行
- 无命中时动态创建二级 Skill
- 远程安装成功
- 远程失败后本地创建
- 子任务状态流转和结果归并

#### 测试输入输出

- 输入：模拟需求、候选技能、依赖缺失场景、子任务失败场景
- 输出：通过/失败断言、事件序列、状态结果
- 交付：阶段 2 回归测试集

### 如何整合这些模块的结果

1. 单元测试验证各模块内部逻辑
2. 服务测试验证 API 与存储整合
3. 回归测试验证端到端流程
4. 失败场景确保能正确暴露解释和状态

### 整合后的验收方式

- 关键路径有稳定测试覆盖
- 失败路径也能被回归捕获
- 测试能证明检索、创建、执行、协作链路一致

## 本阶段不做但要预留的内容

- 资产沉淀与个人空间管理
- 市场发布与治理
- 定时任务恢复与运行历史
- 反馈、记忆、推荐和自学习闭环

这些能力会在后续阶段建立在本阶段的 Skill 检索、创建和协作基础之上。
