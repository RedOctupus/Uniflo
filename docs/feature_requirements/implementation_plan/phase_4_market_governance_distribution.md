# 阶段 4：市场流通、发布治理与可信信息

## 阶段目标

在 [阶段 3](./phase_3_asset_persistence_personal_space.md) 的个人资产基础上，建立市场浏览、安装、发布、治理和可信信息展示能力，让 Skill 具备平台化流通能力。阶段 4 的重点是让“可复用资产”真正进入市场体系。

## 阶段交付给用户的结果

- 用户可以浏览、搜索和筛选市场 Skill
- 用户可以查看市场项详情、依赖、作者、版本、来源和可信状态
- 用户可以把市场 Skill 安装到个人空间
- 用户可以把个人 Skill 发布到市场
- 发布前会自动检查依赖、描述、测试和元数据完整性

## 任务 1 将个人资产发布为 Market Item

[对应需求：14.1 市场发布](../implementation_framework_core_function_requirements.md#141-市场发布)

### 这个任务要做什么

把个人空间里的资产发布为市场项，并记录发布说明、版本、权限、审核状态和来源。阶段 4 里这一步负责把个人资产带入市场流通链路。

### 涉及模块与代码位置

- `modules/orchestration/api/market_models.py`
- `modules/orchestration/api/store.py`
- `modules/data_ingest/skill_registry/validator.py`
- `modules/frontend_client/web/src/components/MyComponent/MarketPage.tsx`
- `modules/frontend_client/web/src/components/MyComponent/LibraryPage.tsx`

### 各模块具体要做什么

#### `market_models.py`

- 定义 `market item`、`publish request`、`review state`
- 记录发布说明、版本、权限和来源
- 输入：资产信息、发布元数据、审核状态
- 输出：市场项对象、发布请求对象
- 交付：市场数据模型

#### `store.py`

- 校验资产归属和可发布状态
- 持久化 market item 和发布状态
- 输入：发布请求、资产 ID、审核结果
- 输出：发布结果、市场记录
- 交付：发布存储与状态记录

#### `validator.py`

- 在发布前检查结构、依赖、描述、测试和权限
- 输入：待发布 Skill、manifest、测试信息
- 输出：校验结果、阻断原因、警告信息
- 交付：发布前门禁

#### 前端

- 从资产页发起发布
- 在市场页展示发布状态
- 输入：发布表单、校验结果、资产详情
- 输出：发布操作结果和状态展示
- 交付：发布交互 UI

### 如何整合这些模块的结果

1. `LibraryPage` 发起发布请求
2. `validator` 先做发布前检查
3. `store` 持久化 market item 和审核状态
4. `MarketPage` 展示发布结果和状态

### 整合后的验收方式

- 资产可以成功进入市场
- 发布状态和来源可追踪
- 发布前校验结果可见

## 任务 2 实现市场浏览、搜索、筛选、详情和安装

[对应需求：14.2 市场浏览与安装](../implementation_framework_core_function_requirements.md#142-市场浏览与安装)

### 这个任务要做什么

让用户能在市场里浏览、搜索、筛选、查看详情并安装 Skill。阶段 4 里市场页面是用户发现外部能力的重要入口。

### 涉及模块与代码位置

- `modules/orchestration/api/market_models.py`
- `modules/orchestration/api/store.py`
- `modules/data_ingest/skill_registry/registry.py`
- `modules/frontend_client/web/src/components/MyComponent/MarketPage.tsx`

### 各模块具体要做什么

#### `market_models.py`

- 提供列表、搜索、筛选、详情和安装接口的数据模型
- 输入：市场查询条件、安装请求
- 输出：market item 列表、详情、安装响应
- 交付：市场 API 数据契约

#### `store.py`

- 支持按类型、标签、来源、状态和可信度过滤
- 输入：查询条件、分页参数
- 输出：市场列表和详情
- 交付：市场数据存储查询

#### `registry.py`

- 在安装时写入本地或个人空间索引
- 输入：安装目标、市场来源、版本信息
- 输出：注册结果、本地可用记录
- 交付：安装后的注册同步

#### `MarketPage.tsx`

- 实现搜索、筛选、详情抽屉和安装状态反馈
- 输入：市场列表、安装动作、详情数据
- 输出：用户可见市场界面
- 交付：市场浏览 UI

### 如何整合这些模块的结果

1. `MarketPage` 发起浏览和安装请求
2. `market_models` 和 `store` 返回市场项数据
3. `registry` 在安装完成后同步本地索引
4. 前端展示安装结果并刷新列表状态

### 整合后的验收方式

- 能搜索到市场项
- 能查看详情并完成安装
- 安装后个人空间同步可见

## 任务 3 建立市场审核、可信标记、重复检测和回滚策略

[对应需求：14.3 市场治理](../implementation_framework_core_function_requirements.md#143-市场治理)、[17.1 第三方依赖治理](../implementation_framework_core_function_requirements.md#171-第三方依赖治理)

### 这个任务要做什么

把市场治理能力做出来，包括审核状态机、可信标记、重复检测、来源追踪、准入和回滚策略。阶段 4 的目标是让市场项不是“只要能发布就行”，而是“发布前可治理”。

### 涉及模块与代码位置

- `shared/schemas/skill_source.py`
- `modules/orchestration/api/market_models.py`
- `modules/orchestration/api/store.py`
- `modules/audit_trace/store/run_store.py`
- `modules/data_ingest/skill_registry/sources/manager.py`
- `modules/data_ingest/skill_registry/validator.py`

### 各模块具体要做什么

#### `skill_source.py`

- 记录来源、版本、可信度和回滚建议
- 输入：来源数据、依赖来源、安装来源
- 输出：source schema
- 交付：来源治理字段

#### `market_models.py`

- 定义审核状态机和可信标记
- 输入：审核规则、市场项、来源信息
- 输出：审核状态、可信标签、重复检测结果
- 交付：市场治理模型

#### `store.py`

- 保存重复检测结果和准入决策
- 输入：重复项检测、治理决策、审核结果
- 输出：治理记录、状态更新
- 交付：市场治理存储

#### `manager.py` / `validator.py`

- 对第三方依赖做准入检查
- 结合版本控制和风险等级给出阻断或警告
- 输入：依赖清单、远程来源、风险策略
- 输出：准入结果、风险报告、回滚建议
- 交付：治理与风险控制

#### `run_store.py`

- 记录发布、审核、回滚和风险标记事件
- 输入：治理事件、风险结果
- 输出：审计记录
- 交付：治理审计

### 如何整合这些模块的结果

1. `skill_source` 和 `market_models` 先定义治理字段
2. `validator` 和 `manager` 判断风险和准入
3. `store` 落库治理决策和重复检测结果
4. `run_store` 记录治理事件和回滚历史

### 整合后的验收方式

- 风险项可控
- 审核结果会影响发布和安装状态
- 回滚策略可记录
- 重复检测可输出明确结论

## 任务 4 展示作者、来源、版本、依赖、审核状态和风险提示

[对应需求：14.4 市场可信信息展示](../implementation_framework_core_function_requirements.md#144-市场可信信息展示)

### 这个任务要做什么

把市场项的可信信息展示给用户，包括作者、来源、版本、依赖、审核状态、重复检测结果和风险提示。阶段 4 里用户在安装和发布前必须看见这些信息。

### 涉及模块与代码位置

- `modules/orchestration/api/market_models.py`
- `modules/orchestration/api/store.py`
- `modules/frontend_client/web/src/components/MyComponent/MarketPage.tsx`

### 各模块具体要做什么

#### `market_models.py`

- 聚合可信信息和治理结果
- 输入：市场项、审核结果、依赖信息、风险标记
- 输出：可信信息对象
- 交付：可信展示数据

#### `store.py`

- 保存可信信息和治理状态
- 输入：作者、版本、依赖、审核、风险
- 输出：可展示的 market item 视图
- 交付：可信数据查询

#### `MarketPage.tsx`

- 在详情页展示可信信息卡片
- 对高风险项给出明显提示或禁用安装按钮
- 输入：可信信息对象
- 输出：可信信息 UI
- 交付：可信展示界面

### 如何整合这些模块的结果

1. `store` 汇总可信信息
2. `market_models` 输出标准可信对象
3. `MarketPage` 以同一对象展示详情和风险
4. 安装按钮状态与治理结果一致

### 整合后的验收方式

- 用户能清楚看到市场项是否可信
- 用户能理解可信或不可信的原因
- 风险提示不会只在后端存在

## 任务 5 发布前调用 Skill 质量校验门禁

[对应需求：8.7 Skill 质量校验](../implementation_framework_core_function_requirements.md#87-skill-质量校验)

### 这个任务要做什么

让市场发布前必须经过结构、依赖、描述、测试和权限校验，避免不合格资产直接进入市场。阶段 4 的门禁逻辑要统一且可解释。

### 涉及模块与代码位置

- `modules/data_ingest/skill_registry/validator.py`
- `modules/data_ingest/skill_registry/registry.py`
- `modules/orchestration/api/market_models.py`
- `modules/frontend_client/web/src/components/MyComponent/MarketPage.tsx`

### 各模块具体要做什么

#### `validator.py`

- 输出逐项校验结果
- 在失败时返回阻断原因
- 输入：Skill 结构、依赖、测试、权限信息
- 输出：校验报告
- 交付：质量门禁核心

#### `registry.py` / `market_models.py`

- 在创建 market item 前强制调用校验
- 根据结果决定是否允许发布
- 输入：校验结果、待发布对象
- 输出：发布许可或阻断响应
- 交付：门禁控制

#### `MarketPage.tsx`

- 展示逐项检查结果
- 对失败原因做明确说明
- 输入：校验报告
- 输出：用户可读提示
- 交付：前端门禁反馈

### 如何整合这些模块的结果

1. 发布前先执行 `validator`
2. `registry` 根据校验结果决定是否注册到市场
3. `market_models` 将结果转成接口响应
4. 前端把失败原因展示给用户

### 整合后的验收方式

- 不合格资产不能发布
- 用户能看懂被阻断的原因
- 校验结果与发布结果一致

## 任务 6 处理市场安装和发布过程中的生命周期变化

[对应需求：8.9 Skill 生命周期管理](../implementation_framework_core_function_requirements.md#89-skill-生命周期管理)

### 这个任务要做什么

把市场发布和市场安装过程中的 Skill 生命周期状态变化管理起来，保证来源、状态和版本始终可追踪。阶段 4 里状态变化必须和市场动作一致。

### 涉及模块与代码位置

- `shared/schemas/assets.py`
- `modules/orchestration/api/asset_models.py`
- `modules/orchestration/api/store.py`
- `modules/data_ingest/skill_registry/registry.py`

### 各模块具体要做什么

#### `shared/schemas/assets.py`

- 定义状态和状态迁移字段
- 输入：当前状态、目标状态、迁移原因
- 输出：生命周期 schema
- 交付：状态模型

#### `asset_models.py` / `store.py`

- 发布时标记为 `published` 或 `pending_review`
- 安装时创建本地副本并记录来源 market item
- 更新本地可用状态
- 输入：状态迁移请求、安装结果
- 输出：更新后的资产状态和来源关系
- 交付：生命周期管理

#### `registry.py`

- 同步安装后的本地可用状态
- 输入：安装完成的 market item
- 输出：注册记录更新
- 交付：安装结果同步

### 如何整合这些模块的结果

1. `assets.py` 定义状态迁移规则
2. `store` 落库市场发布和安装动作
3. `registry` 同步安装后的技能状态
4. 前端根据状态刷新展示

### 整合后的验收方式

- 发布和安装都会产生可追踪状态变化
- 状态与来源一致
- 生命周期变更可查询

## 任务 7 为第三方依赖做准入、风险标记和回滚

[对应需求：17.1 第三方依赖治理](../implementation_framework_core_function_requirements.md#171-第三方依赖治理)

### 这个任务要做什么

对第三方 Skill、vendor 和外部能力依赖建立准入、风险标记、版本控制和回滚能力。阶段 4 里这是市场治理的底层保障。

### 涉及模块与代码位置

- `shared/schemas/skill_manifest.py`
- `shared/schemas/skill_source.py`
- `modules/data_ingest/skill_registry/sources/manager.py`
- `modules/data_ingest/skill_registry/validator.py`

### 各模块具体要做什么

#### `skill_manifest.py` / `skill_source.py`

- 声明第三方依赖和版本范围
- 输入：依赖声明、版本约束、来源信息
- 输出：可治理的 manifest / source
- 交付：第三方依赖描述

#### `manager.py`

- 提供可信来源和下载记录
- 输入：依赖名、版本、风险策略
- 输出：候选来源、安装记录
- 交付：外部来源管理

#### `validator.py`

- 在发布和安装前复用统一风险检查
- 输入：依赖、来源、版本
- 输出：准入结果、风险报告、回滚建议
- 交付：风险控制门禁

### 如何整合这些模块的结果

1. `skill_manifest` 和 `skill_source` 声明依赖
2. `manager` 提供来源和安装记录
3. `validator` 做统一风险判断
4. `market_models` 和 `store` 记录最终治理结果

### 整合后的验收方式

- 风险依赖可以阻断发布或安装
- 风险处理结果可审计
- 版本控制和回滚建议可追踪

## 任务 8 为市场发布、安装、治理和可信信息补测试

[对应需求：18.1 单元/服务测试](../implementation_framework_core_function_requirements.md#181-单元服务测试)

### 这个任务要做什么

为市场浏览、安装、发布、治理和可信信息补测试，确保市场链路和治理链路不会回归。阶段 4 需要覆盖成功路径和阻断路径。

### 涉及模块与代码位置

- `tests/service/*`
- `tests/skill_library/*`
- `tests/audit_trace/*`

### 各模块具体要做什么

#### 测试覆盖

- 发布成功和发布被阻断
- 安装成功、去重和版本冲突
- 可信信息展示所需数据
- 风险依赖阻断和回滚

#### 测试输入输出

- 输入：市场项、发布请求、安装请求、风险依赖场景
- 输出：测试断言、状态变化、审计记录
- 交付：市场治理测试集

### 如何整合这些模块的结果

1. 单元测试验证校验和治理逻辑
2. 服务测试验证 API 和存储整合
3. 审计测试验证发布、安装和回滚事件
4. 前端测试验证可信信息展示

### 整合后的验收方式

- 核心市场能力有稳定测试覆盖
- 阻断路径也能被验证
- 市场治理和可信信息行为一致

## 本阶段不做但要预留的内容

- 定时任务恢复与运行历史
- 反馈、记忆、推荐和自学习闭环

这些能力会在后续阶段建立在市场发布、安装和治理数据之上。
