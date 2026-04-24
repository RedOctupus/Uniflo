# Module Public Interfaces

## 目的

本说明用于定义当前仓库后端模块的**推荐对外接口**，让开发人员能快速判断：

- 这个模块应该从哪里接入
- 哪些能力属于稳定 public API
- 哪些目录和文件属于内部实现，不建议跨模块直接依赖

这份文档是**协作约定**，不是实现细节模板。

- 它规定的是“推荐公开边界”
- 它不要求模块内部必须采用某一种固定实现方式
- 它也不等于“这些接口都已经收口到模块根 `__init__.py`”
- 它与各模块下的 `public_api.py` 对应：文档负责解释边界，代码文件负责列出接口清单

当前仓库的实际情况是：

- 一些模块已经有局部公开入口
- 一些模块仍然主要通过子目录入口对外暴露能力
- 模块根 `modules/*/__init__.py` 目前还不是完整 public API 层
- 各模块新增的 `public_api.py` 也只是接口清单层，不是可直接替代现有实现的 facade

因此本文会明确区分：

- `当前已有入口`
- `推荐对外入口`
- `内部实现，不建议直接依赖`
- `public_api.py 中建议先列出、后续再实现的接口`

## 使用原则

跨模块协作时，优先遵循以下顺序：

1. 优先使用本文列出的 `当前已有入口`
2. 若当前已有入口不足，再按 `推荐对外入口` 组织新代码
3. 尽量避免直接依赖深层实现文件

如果确实需要访问内部实现，应先判断：

- 这是临时过渡还是长期依赖
- 是否更适合先补一个公开入口

## 1. `modules/data_ingest`

对应接口清单文件：

- [`../../modules/data_ingest/public_api.py`](../../modules/data_ingest/public_api.py)

相关链接：

- [模块 README](../../modules/data_ingest/README.md)
- [功能拆解](./feature_breakdown_by_module.md)
- [数据契约](../contracts/data_result.md)

### 模块职责

负责平台数据接入、统一输出 `DataResult`、connector / adapter 和数据获取。skill 生命周期已迁到 `modules/skill_lifecycle`。

### 当前已有入口

- `modules.data_ingest.public_api` / `modules.data_ingest` 根导出
  - 当前最明确的真实公开入口，已经导出：
    - `fetch`
    - skill lifecycle 兼容转发入口（旧调用保留）

### 推荐对外入口

- `modules.data_ingest.public_api` / `modules.data_ingest` 根导出
  - 用于统一执行数据接入
- `modules.skill_lifecycle.public_api`
  - 用于 skill registry、local library、creation、acquisition、remote source/provider、usability verifier 和 second-level definition lifecycle
- `shared.schemas.data_result`
  - 用于读取和传递 `DataResult`

### 稳定 public API 清单

- `fetch(...)`
  - 推荐的统一数据接入入口，对应 `public_api.py` 中的声明式接口。
- skill lifecycle 兼容转发函数
  - `list_skill_manifests(...)`、`load_skill_bundle(...)`、`register_skill(...)`、`create_skill(...)` 等旧入口继续可用，但新代码应使用 `modules.skill_lifecycle.public_api`。
- `DataResult`
  - 数据接入模块对外的统一输出契约。
- `SkillManifest`
  - skill 的元数据契约。
- `SkillBundle`
  - skill 的完整本地资产契约。

### 输入 / 输出契约

- 输入
  - `platform`
  - `category`
  - `query`
  - 可选 adapter / cache / runtime 参数
- 输出
  - `DataResult`
  - 数据接入阶段错误和运行摘要

### 典型调用方式

- workflow 需要查询、创建、获取、安装或执行 skill 生命周期对象：
  - 调 `modules.skill_lifecycle.public_api`
- 系统需要统一拿数据：
  - 通过 `data_ingest_fetch` 或对应 skill 执行入口拿 `DataResult`

### 接口详细说明

#### `fetch(...)`

- 目标
  - 给编排模块和业务模块一个统一的数据获取边界，不必关心底层到底是 connector、tool 还是 skill 在执行。
- 输入
  - `platform`：目标平台标识，例如 `taobao`、`ctrip`
  - `category`：数据类别，例如 `product`、`hotel`
  - `query`：用户请求或业务检索词
  - `kwargs`：可选运行参数，例如缓存、adapter、分页或上下文
- 输出
  - `DataResult`
- 适用场景
  - workflow 已经明确知道要取哪个平台、哪个类别的数据
  - 后续希望在不同实现之间自由替换，但保持调用方不变
- 当前关系
  - 已经通过 `modules.data_ingest.public_api` 和 `modules.data_ingest` 根目录对外导出
  - `orchestration` 模块目前通过 `modules.orchestration.runtime.tools.data_ingest_fetch` 适配调用此入口
- 对负责人要求
  - 继续保持这个稳定入口，让调用方不再直接碰 `connectors.py` 或 service 内部实现

#### `list_skill_manifests(...)`

- 目标
  - 兼容旧数据接入入口；推荐入口已迁到 `modules.skill_lifecycle.public_api`
- 输入
  - 可选过滤条件，例如 `platform`、`category`、`status`
- 输出
  - `list[SkillManifest]`
- 适用场景
  - workflow 编排前的能力检查
  - skill 管理页的列表展示
  - 自动补 skill 前判断是否真的缺失
- 当前关系
  - 当前已有局部入口是 `skill_library.list_manifests(...)`
- 对负责人要求
  - 不要在 data_ingest 中新增 skill lifecycle 实现

#### `load_skill_bundle(skill_id)`

- 目标
  - 让上层通过 `skill_id` 稳定拿到一个 skill 的完整可执行资产
- 输入
  - `skill_id`
- 输出
  - `SkillBundle`
- 适用场景
  - 执行本地 skill
  - 展示 skill 详情
  - 自动补齐后重新装载 skill
- 当前关系
  - 当前已有局部入口是 `skill_library.load_bundle(skill_id)`
- 对负责人要求
  - 新代码应使用 `modules.skill_lifecycle.public_api.load_skill_bundle`

#### `register_skill(bundle, ...)`

- 目标
  - 把下载得到或新创建的 skill 正式纳入本地技能库
- 输入
  - `SkillBundle`
  - 可选状态、标签或附加元数据
- 输出
  - `SkillManifest`
- 适用场景
  - 自动补 skill 成功后注册
  - 从外部市场或 GitHub 拉回 skill 后落本地
- 当前关系
  - 当前更偏向内部流程能力，尚未统一成显式公开入口
- 对负责人要求
  - 新代码应使用 `modules.skill_lifecycle.public_api.register_skill`

#### `create_skill(...)`

- 目标
  - 让编排模块在找不到现成 skill 时，有一个统一的新 skill 创建入口
- 输入
  - skill 定义信息，例如名称、平台、类别、描述、schema
- 输出
  - `SkillManifest`
- 适用场景
  - Skill Factory 自动创建
  - 人工或半自动创建新 skill
- 当前关系
  - 当前已有接近能力的是 `skill_factory.create_skill(...)`
- 对负责人要求
  - 保证创建流程对上层是一个稳定动作，而不是一堆文件写入细节

### 不建议跨模块依赖的内部实现

- `modules/data_ingest/core/connectors.py`
  - 这里是平台接入实现细节，不建议其他模块直接依赖具体 connector 类。
- `modules/data_ingest/tools/xhs_mediacrawler.py`
  - 这是 `XhsMediaCrawlerTool` 的真实归属地与实现本体。`orchestration` 中对应的文件只是一个兼容转发壳，但不建议其他模块直接绕过 `fetch` 接口来依赖这个具体工具。
- `modules/data_ingest/core/service.py`
  - 这是内部服务实现，不应替代统一工具入口。
- `modules/data_ingest/skill_registry/registry.py`
  - 除非在扩展 registry，本模块外不建议直接依赖内部扫描逻辑。

### 后续若要代码化 public API，建议收口位置

- `modules/data_ingest/__init__.py`
  - 后续可把推荐公开能力统一收口到模块根导出。

## 2. `modules/skill_lifecycle`

对应接口清单文件：

- [`../../modules/skill_lifecycle/public_api.py`](../../modules/skill_lifecycle/public_api.py)

相关链接：

- [模块 README](../../modules/skill_lifecycle/README.md)

### 模块职责

负责 skill registry、local library、parser、factory、P2-1 creation、P2-2 first-level acquisition、remote source/provider、usability verifier，以及 P2-3 second-level skill definition lifecycle。

### 当前已有入口

- `modules.skill_lifecycle.public_api`
- `modules.skill_lifecycle`
- `modules.skill_lifecycle.skill_registry` 内部实现入口

### 推荐对外入口

- `modules.skill_lifecycle.public_api`
  - 新代码统一从这里调用 skill lifecycle 能力。
- `shared.schemas.skill_manifest`
- `shared.schemas.skill_creation`
- `shared.schemas.skill_acquisition`
- `shared.schemas.second_level_skill`

### 稳定 public API 清单

- `list_skill_manifests(...)`
- `load_skill_bundle(skill_id)`
- `register_skill(bundle, ...)`
- `create_skill(...)`
- `create_skill_with_framework(request)`
- `acquire_first_level_skill(request)`
- `assemble_second_level_skill(request)`
- `load_second_level_skill(second_level_skill_id)`
- `execute_second_level_skill(request)`

### 不建议跨模块依赖的内部实现

- `modules/skill_lifecycle/skill_registry/registry.py`
- `modules/skill_lifecycle/skill_registry/sources/*`
- `modules/skill_lifecycle/providers/skillsmp_client.py`
- `modules/data_ingest/skill_registry/*`
  - 这些是兼容转发入口，不是新开发入口。

### 不负责

- data source connector / adapter / `DataResult` fetch
- run/workflow/runtime ownership
- personal-space saved asset instances、Market、Scheduler
- full second-level retrieval/acquisition

## 3. `modules/personal_space`

对应接口清单文件：

- [`../../modules/personal_space/public_api.py`](../../modules/personal_space/public_api.py)

相关链接：

- [模块 README](../../modules/personal_space/README.md)

### 模块职责

负责用户拥有的本地个人资产实例。P2-4 中，它保存已验证可执行的 P2-3 二级 Skill 引用，并提供列表、详情、更新、禁用/删除和再次执行入口。

### 当前已有入口

- `modules.personal_space.public_api`
- `modules.personal_space`

### 推荐对外入口

- `modules.personal_space.public_api`
  - 新代码统一从这里调用个人空间能力。
- `shared.schemas.personal_space`
  - 个人空间资产、请求、结果和失败契约。

### 稳定 public API 清单

- `save_second_level_skill_asset(request)`
- `list_second_level_skill_assets(user_id)`
- `get_second_level_skill_asset(asset_id, user_id)`
- `update_second_level_skill_asset(asset_id, user_id, request)`
- `disable_second_level_skill_asset(asset_id, user_id)`
- `delete_second_level_skill_asset(asset_id, user_id)`
- `execute_second_level_skill_asset(request)`

### 不建议跨模块依赖的内部实现

- `modules/personal_space/store.py`
- `modules/personal_space/service.py`
- 旧 `/assets/second_level_skill` routes
  - 这些是 run/template-era legacy compatibility，不是 P2-4 新个人空间主边界。

### 不负责

- skill registry、creation、acquisition、second-level definition lifecycle
- Market
- Scheduler
- data source connector / adapter
- run/artifact/audit trace ownership

## 4. `modules/business_logic`

对应接口清单文件：

- [`../../modules/business_logic/public_api.py`](../../modules/business_logic/public_api.py)

相关链接：

- [模块 README](../../modules/business_logic/README.md)
- [功能拆解](./feature_breakdown_by_module.md)
- [中间结果契约](../../shared/schemas/normalized_result.py)
- [最终结果契约](../../shared/schemas/final_result.py)

### 模块职责

负责把 `DataResult` 转成业务可用结果，包括标准化、聚合、排序、推荐理由和最终结果对象。

### 当前已有入口

- 当前模块根入口基本还是空壳
- 实际已存在的可用能力主要在：
  - `modules.business_logic.tools.normalize`

### 推荐对外入口

- `modules.business_logic.public_api`
  - 作为核心能力的收口入口
- `shared.schemas.normalized_result`
  - 统一中间结果契约
- `shared.schemas.final_result`
  - 最终结果契约

### 稳定 public API 清单

- `normalize(...)`
  - 推荐的统一标准化入口，对应 `public_api.py` 中的声明式接口。
- `build_result(...)`
  - 推荐的统一结果构建入口。
- `NormalizedResult`
  - 业务处理中间结果契约。
- `FinalResult`
  - 面向前端和用户的最终结果契约。

### 输入 / 输出契约

- 输入
  - `list[DataResult]`
  - 请求上下文
  - workflow 处理阶段上下文
- 输出
  - `NormalizedResult`
  - `FinalResult`

### 典型调用方式

- workflow 采集结束后进入业务处理阶段：
  - 调 `DataNormalizeTool`
- 前端或结果构建层需要稳定的结果结构：
  - 使用 `NormalizedResult` / `FinalResult`

### 接口详细说明

#### `normalize(...)`

- 目标
  - 把多个来源不同、字段不同的 `DataResult` 转成统一中间结果
- 输入
  - `list[DataResult]`
  - 可选 `context`，用于携带场景、请求或 workflow 上下文
- 输出
  - `NormalizedResult`
- 适用场景
  - 多源采集结束后的第一步业务处理
  - 需要先把原始抓取结果转成统一结构，再做聚合和推荐
- 当前关系
  - 当前接近这个入口的是 `DataNormalizeTool`
- 对负责人要求
  - 不管内部采用工具类、纯函数还是服务类，上层只应依赖“给一批 `DataResult`，返回 `NormalizedResult`”这个稳定边界

#### `build_result(...)`

- 目标
  - 把中间结果转成用户真正可消费的方案、推荐或摘要
- 输入
  - `NormalizedResult`
  - `request`
  - 可选 `context`
- 输出
  - `FinalResult`
- 适用场景
  - API 返回最终结果前
  - 前端需要统一结果结构时
- 当前关系
  - 当前仓库还没有完全统一到一个显式入口，但这是业务逻辑模块应该沉淀出的稳定边界
- 对负责人要求
  - 把“去重、排序、推荐理由、结果拼装”统一收在业务模块里，不让调用方直接拼结果

#### `NormalizedResult`

- 目标
  - 作为业务处理中间层的稳定契约，承接采集结果与最终结果之间的转换
- 典型内容
  - 来源列表、分组记录、总记录数，以及后续可扩展的标准化字段
- 适用场景
  - workflow 内部跨步骤传递业务处理中间结果

#### `FinalResult`

- 目标
  - 作为 API 层和前端消费的最终结果契约
- 典型内容
  - `request`、`sources`、`total_records`、`summary` 以及结构化结果字段
- 适用场景
  - `/workflow/{task_id}/result`
  - 结果页展示

### 不建议跨模块依赖的内部实现

- 去重、聚合、排序规则的内部实现函数
  - 这些规则会变化，不应被其他模块直接绑定。
- 面向某个具体场景的临时结果拼装代码
  - 应通过统一结果对象对外，而不是直接依赖内部拼装逻辑。

### 后续若要代码化 public API，建议收口位置

- `modules/business_logic/__init__.py`
  - 后续可统一导出 normalize / build_result 级别接口。

## 5. `modules/orchestration`

对应接口清单文件：

- [`../../modules/orchestration/public_api.py`](../../modules/orchestration/public_api.py)

相关链接：

- [模块 README](../../modules/orchestration/README.md)
- [功能拆解](./feature_breakdown_by_module.md)
- [workflow 状态契约](../../shared/schemas/workflow_state.py)
- [API 入口](../../apps/api/main.py)

### 模块职责

负责 workflow、agent、runtime、API、task worker、skill 运行时以及系统级编排逻辑。

### 当前已有入口

- `modules.orchestration.api`
  - 当前已暴露：
    - `app`
    - `workflow_store`
- `modules.orchestration.skill_runtime.tools`
  - 提供 skill 执行和解析能力
- `apps/api/main.py`
  - 当前服务运行入口
- `apps/agent_cli/main.py`
  - 当前 CLI 入口

### 推荐对外入口

- `modules.orchestration.api`
  - 作为后端服务侧公共入口
- `modules.orchestration.skill_runtime.tools`
  - 作为 skill 执行能力入口
- `apps/api/main.py`
  - 作为服务启动入口
- `apps/agent_cli/main.py`
  - 作为 CLI 启动入口

### 稳定 public API 清单

- `submit_workflow(...)`
  - 推荐的 workflow 提交入口。
- `get_workflow_status(task_id)`
  - 推荐的任务状态查询入口。
- `get_workflow_result(task_id)`
  - 推荐的任务结果查询入口。
- `run_chat(...)`
  - 推荐的单次 agent/chat 执行入口。
- `stream_chat(...)`
  - 推荐的流式 agent/chat 执行入口。
- `get_agent_status(...)`
  - 推荐的 agent runtime 状态查询入口。
- `run_ad_hoc_workflow(...)`
  - 推荐的一次性 workflow 执行入口。
- `save_workflow_template(...)`
  - 推荐的 workflow 模板沉淀入口。
- `execute_skill(...)`
  - 推荐的 skill 执行入口。
- `parse_skill(...)`
  - 推荐的 skill 解析入口。
- `WorkflowState`
  - workflow 运行中的核心状态契约。
- `WorkflowRunResult`
  - workflow 完成后的统一结果契约。

### 输入 / 输出契约

- 输入
  - 用户请求
  - 已注册 skill
  - 业务逻辑模块输出
  - 配置和环境变量
- 输出
  - `WorkflowState`
  - `task_id`
  - task 状态查询结果
  - 最终结果
  - chat 响应 payload / SSE 流
  - trace 事件

### 典型调用方式

- 启动 API 服务：
  - 运行 `apps/api/main.py`
- 提交任务：
  - 调 `/workflow/submit`
- 查询状态：
  - 调 `/workflow/{task_id}/status`
- 执行本地或远程 skill：
  - 调 `skill_engine_execute`

### 接口详细说明

#### `submit_workflow(...)`

- 目标
  - 提供统一的任务提交边界，让外部调用方不用直接操作 worker 或存储层
- 输入
  - 用户请求字符串
  - 可选上下文参数
- 输出
  - `task_id`
- 适用场景
  - API 层提交异步任务
  - CLI 或前端触发 workflow
- 当前关系
  - 当前 HTTP 形式对应 `/workflow/submit`
- 对负责人要求
  - 让“创建任务、入队、准备执行”成为一个稳定动作

#### `get_workflow_status(task_id)`

- 目标
  - 提供统一的状态查询边界
- 输入
  - `task_id`
- 输出
  - 任务状态、更新时间、trace 摘要等
- 适用场景
  - 前端轮询状态
  - 排查任务是否卡住
- 当前关系
  - 当前 HTTP 形式对应 `/workflow/{task_id}/status`
- 对负责人要求
  - 调用方不必知道状态存在 audit_trace 还是 API models 里

#### `get_workflow_result(task_id)`

- 目标
  - 提供统一的结果查询边界
- 输入
  - `task_id`
- 输出
  - `WorkflowRunResult` 或 API 序列化结果
- 适用场景
  - 结果页加载
  - 集成方获取任务产出
- 当前关系
  - 当前 HTTP 形式对应 `/workflow/{task_id}/result`

#### `run_chat(prompt, ...)`

- 目标
  - 提供一个和 workflow 任务链并行存在的 agent 式执行入口，用于吸收旧分支 `UniFlo` 主链能力。
- 输入
  - `prompt`
  - 可选 `session_id`、`stream`、上下文参数
- 输出
  - 普通模式下返回结构化 chat 响应
  - 流式模式下返回 SSE 响应流
- 适用场景
  - 需要直接驱动 agent/tool 主链，而不是提交异步 workflow 任务
  - 需要逐步观察 agent 执行过程
- 当前关系
  - 当前实现已经落在 `modules.orchestration.api` 的 `/api/chat`
  - 具体 agent runtime 在 `modules.orchestration.api.chat_service`
- 对负责人要求
  - 保持 chat 能力是“增量接口”，不能破坏当前 workflow API 主链
  - 保证当前环境下可以真实运行，不长期停留在“未初始化 / 仅占位”状态

#### `stream_chat(prompt, ...)`

- 目标
  - 提供事件流式的 agent 执行输出，而不是只在结束时给最终文本。
- 输入
  - `prompt`
  - 可选 `session_id`
- 输出
  - `StreamingResponse`
- 适用场景
  - 前端需要显示 agent 执行过程
  - 调试 agent/tool 主链时需要逐步观察事件
- 当前关系
  - 当前实现作为 `/api/chat` 的 `stream=true` 模式
- 对负责人要求
  - 流式输出应明确区分 `start`、`thinking`、`response`、`complete`、`error`
  - 当 agent 已给出无工具的最终回答时，应尽快结束事件流，而不是继续空转到 `max_steps`

#### `get_agent_status()`

- 目标
  - 提供 agent chat runtime 的可用性和真实运行状态，而不是让调用方自己猜测 agent 是否能初始化。
- 输入
  - 无
- 输出
  - 当前是否已初始化
  - 最近一次初始化错误
  - 时间戳 / 服务状态
- 适用场景
  - 前端或运维侧判断 `/api/chat` 是否当前可用
  - 环境缺少依赖、配置错误或网络不可达时给出明确状态
- 当前关系
  - 当前实现为 `/api/status` 和 `/api/health`
- 对负责人要求
  - 保证主服务在 chat runtime 不可用时仍可启动，状态接口要能明确暴露原因
  - 当前环境里默认不应盲目继承机器级代理；如确需沿用系统代理，应通过显式环境变量控制，例如 `OPENUNIFLO_LLM_TRUST_ENV=1`

#### `run_ad_hoc_workflow(...)`

- 目标
  - 运行一个尚未沉淀成模板的一次性 workflow
- 输入
  - 用户请求
  - 可选编排上下文
- 输出
  - `WorkflowState`
- 适用场景
  - 没有固定 workflow 时先动态编排执行
  - 实验性场景或新场景探索
- 当前关系
  - 当前更偏概念性边界，仓库还未统一到一个显式公共入口

#### `save_workflow_template(...)`

- 目标
  - 把执行成功的 workflow 保存为可复用模板
- 输入
  - workflow 定义或运行后图结构
  - 可选命名、标签、版本信息
- 输出
  - workflow template id
- 适用场景
  - 用户确认“把这次流程固定下来”
  - 模板库沉淀
- 当前关系
  - 当前仍是规划中的边界，但应明确归 orchestration 主责

#### `execute_skill(...)`

- 目标
  - 提供统一 skill 执行边界，不让外部直接碰 runtime tool 细节
- 输入
  - `skill_id`、`github_url` 或 `skill_markdown`
  - 可选 `inputs`
- 输出
  - skill 执行报告
- 适用场景
  - 执行本地 skill
  - 执行远程 GitHub skill
  - 自动补 skill 后执行
- 当前关系
  - 当前对应 `skill_engine_execute`

#### `parse_skill(...)`

- 目标
  - 只解析 skill，不执行 skill
- 输入
  - `skill_id`、`github_url` 或 `skill_markdown`
- 输出
  - 结构化 skill 执行计划
- 适用场景
  - 检查 skill 定义
  - 执行前预览 skill 步骤
- 当前关系
  - 当前对应 `skill_engine_parse`

#### `WorkflowState`

- 目标
  - 在 workflow 运行期间保存当前请求上下文、采集结果、中间结果和 trace 引用
- 适用场景
  - workflow 内部节点之间传状态
  - ad-hoc workflow 执行结果表达

#### `WorkflowRunResult`

- 目标
  - 作为 workflow 完成后的统一输出对象，包含最终状态和 traces
- 适用场景
  - 写入任务结果
  - API 返回最终结果

### 不建议跨模块依赖的内部实现

- `modules/orchestration/runtime/*`
  - 这里大多是运行时细节，不建议其他模块直接依赖具体 tool、LLM 或 sandbox 实现。
  - 特别注意：`modules/orchestration/runtime/tools/xhs_mediacrawler_tool.py` 只是一个向后兼容的转发壳，真正的 `XhsMediaCrawlerTool` 实现本体已经归属到 `modules/data_ingest/tools/xhs_mediacrawler.py`，外部不应再直接依赖 orchestration 里的这个兼容壳。
- `modules/orchestration/agents/*`
  - 这里是 agent 具体实现，通常不该作为其他模块的稳定依赖。
- `modules/orchestration/planning/*`
  - 这里是 workflow 生成细节，通常不应被业务模块直接依赖。

### 后续若要代码化 public API，建议收口位置

- `modules/orchestration/__init__.py`
  - 后续可统一导出 workflow service、skill runtime 入口和任务接口。

## 4. `modules/audit_trace`

对应接口清单文件：

- [`../../modules/audit_trace/public_api.py`](../../modules/audit_trace/public_api.py)

相关链接：

- [模块 README](../../modules/audit_trace/README.md)
- [功能拆解](./feature_breakdown_by_module.md)
- [trace 契约](../../shared/schemas/trace_record.py)

### 模块职责

负责任务、trace、运行摘要和后续回放所需的审计数据存储与查询。

### 当前已有入口

- `modules.audit_trace.store`
  - 当前已暴露：
    - `WorkflowStore`
    - `workflow_store`

### 推荐对外入口

- `modules.audit_trace.public_api`
  - 作为当前最明确的审计与持久化入口
- `shared.schemas.trace_record`
  - 作为 trace 结果契约

### 稳定 public API 清单

- `submit_task(request)`
  - 推荐的任务创建入口。
- `get_task(task_id)`
  - 推荐的任务查询入口。
- `list_traces(task_id)`
  - 推荐的 trace 查询入口。
- `complete_task(task_id, result)`
  - 推荐的成功完成记录入口。
- `fail_task(task_id, error, traces=None)`
  - 推荐的失败完成记录入口。
- `TraceRecord`
  - trace 统一契约。
- `TaskRecord`
  - 任务记录契约，当前语义上对应 `WorkflowTask`。
- `WorkflowRunRecord`
  - 运行结果契约，当前语义上对应 `WorkflowRunResult`。

### 输入 / 输出契约

- 输入
  - task 状态更新
  - trace event
  - workflow / skill / tool 执行摘要
- 输出
  - task 查询结果
  - trace 列表
  - `TraceRecord`

### 典型调用方式

- API 提交任务时：
  - 调 `workflow_store.submit_task(...)`
- worker 执行完成后：
  - 调 `workflow_store.complete_task(...)`
- 状态页查询时：
  - 调 `workflow_store.get_task(...)`
  - 调 `workflow_store.list_traces(...)`

### 接口详细说明

#### `submit_task(request)`

- 目标
  - 创建一个可持久化、可查询的任务记录
- 输入
  - 用户请求字符串
- 输出
  - `task_id`
- 适用场景
  - API 收到新请求时
  - workflow 入队前
- 当前关系
  - 当前已有实现是 `workflow_store.submit_task(...)`

#### `get_task(task_id)`

- 目标
  - 查询某个任务当前记录
- 输入
  - `task_id`
- 输出
  - `TaskRecord`，当前语义上对应 `WorkflowTask`
- 适用场景
  - 状态查询
  - 任务恢复
  - 后端排障

#### `list_traces(task_id)`

- 目标
  - 查询一个任务的所有 trace 记录
- 输入
  - `task_id`
- 输出
  - `list[TraceRecord]` 或与其等价的序列化结构
- 适用场景
  - trace 页面展示
  - 后端调试
  - 结果解释

#### `complete_task(task_id, result)`

- 目标
  - 记录任务成功完成，并写入最终结果和 traces
- 输入
  - `task_id`
  - `WorkflowRunRecord`，当前语义上对应 `WorkflowRunResult`
- 输出
  - 无返回值，副作用是更新存储
- 适用场景
  - worker 正常执行完成后

#### `fail_task(task_id, error, traces=None)`

- 目标
  - 记录任务失败，并尽可能保留失败前已产生的 trace
- 输入
  - `task_id`
  - 错误信息
  - 可选 `traces`
- 输出
  - 无返回值，副作用是更新存储
- 适用场景
  - workflow 执行中断
  - 运行时工具失败

#### `TraceRecord`

- 目标
  - 作为单条执行轨迹的统一契约
- 典型内容
  - step id、tool/skill id、输入摘要、输出摘要、状态、时间、artifact path
- 适用场景
  - trace 展示
  - 审计与排障

#### `TaskRecord`

- 目标
  - 作为任务记录的统一语义名称
- 当前关系
  - 当前实际对象更接近 `WorkflowTask`
- 适用场景
  - 各模块讨论任务记录时统一命名，不直接绑定底层实现名称

#### `WorkflowRunRecord`

- 目标
  - 作为任务完成结果的统一语义名称
- 当前关系
  - 当前实际对象更接近 `WorkflowRunResult`
- 适用场景
  - 审计模块和编排模块对齐“最终运行结果”这一概念

### 不建议跨模块依赖的内部实现

- `modules.audit_trace.store.workflow_store.py`
  - 除非在扩展存储实现，否则其他模块不建议直接依赖具体实现文件。
- 未来 `query/`、`replay/` 下的内部查询逻辑
  - 应通过统一查询入口对外，而不是直接操作内部细节。

### 后续若要代码化 public API，建议收口位置

- `modules/audit_trace/__init__.py`
  - 后续可统一导出 trace query / record / task store 相关能力。

## 备注

- 当前文档中的 public API 以“当前已有能力 + 推荐使用方式”为准。
- 它不表示所有模块都已经代码化收口到统一 facade。
- `public_api.py` 只用于帮助负责人明确未来要开发的接口，不接入现有运行链路。
- 如果后续决定进入第二轮重构，可以基于本说明把模块根 `__init__.py` 或单独 facade 文件真正实现为统一 public API 层。
