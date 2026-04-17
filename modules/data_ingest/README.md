# Data Ingest Module

## 目标

负责从外部平台接入公开数据，并把结果统一转换成系统内可编排的结构化对象。

当前模块是 5 个核心模块之一，对应团队中的“数据接入模块”负责人。

## 负责范围

- 平台 connector 和 adapter
- 数据接入模型
- 数据接入 tool
- 平台 skill 注册与扫描
- Skill Factory 生成后的平台 skill 资产落盘
- `DataResult / Record` 的生产
- 数据接入阶段的缓存、重试、限流、错误归集

## 不负责

- 不负责推荐、排序、聚合和最终结果生成
- 不负责 workflow 顺序控制
- 不负责前端页面展示
- 不负责 trace 持久化存储

## 输入 / 输出

### 输入

- 用户请求中抽取出的查询语句
- 编排模块传入的 `platform`、`category`、`query`
- Skill Factory 生成的 skill 元数据和 adapter 配置

### 输出

- `DataResult`
- skill manifest / registry entry
- 数据接入阶段的错误和运行摘要

公共契约见：

- [data_result.md](../../docs/contracts/data_result.md)
- [skill_manifest.md](../../docs/contracts/skill_manifest.md)

## 当前目录说明

- `core/`
  connector、模型、服务主实现
- `tools/`
  给编排模块调用的数据接入工具
- `skill_registry/`
  本地技能库扫描、注册和 Skill Factory
- `tests/`
  数据接入模块测试

## 当前实现状态

已经迁入当前结构的核心能力：

- 平台数据模型和统一输出结构
- 默认平台 connector
- `data_ingest_fetch` tool
- skill registry / skill factory 主实现
- 本地 `skills/user/` 与 `skills/default/` 目录扫描

后续新增平台时，应直接在本模块扩展，而不是新建旧式 `backend/app/...` 目录。

## 本模块关注的大功能

相关文档：

- [模块分工](../../docs/architecture/module_ownership.md)
- [详细功能拆解](../../docs/architecture/feature_breakdown_by_module.md)
- [对外接口清单](../../docs/architecture/module_public_interfaces.md)

### 主责大功能

- 跨平台信息采集与整理
- Skill 管理与注册

### 配合大功能

- 自动补齐缺失 skill
- 自动创建缺失 skill
- 自动工作流编排
- 业务结果生成
- 真实场景验收

### 本模块重点功能点

- 平台接入能力
  - 负责提供 connector、adapter 和统一接入接口。
  - 美团数据源使用仓库内置默认 skill `skills/default/meituan-travel`，由
    `meituan` connector 通过 CLI 调用，覆盖酒店、景点、商铺、商品、
    美食、休闲等本地生活信息；运行环境需要提前配置
    `~/.config/meituan-travel/config.json`。
- 统一输出契约
  - 负责稳定产出 `DataResult / Record`。
- 采集稳定性策略
  - 负责缓存、重试、限流、容错和结果校验。
- 技能库存储规范
  - 负责 skill 资产目录结构和核心文件规范。
- skill registry
  - 负责 skill 扫描、索引、过滤和加载。
- skill bundle 加载
  - 负责按 `skill_id` 返回可执行 skill 全量资产。

### 本模块常见工作项

- 新接一个平台数据源
  - 例如新增天气、本地生活、地图等 connector。
- 扩展 `DataResult` 字段
  - 需要同时保证老 workflow 还能消费。
- 增加真实 adapter
  - 例如把 mock adapter 替换为 HTTP API / SaaS / scraper。
- 扩展 skill manifest 规则
  - 例如补平台标签、场景标签、版本字段。
- 支持下载后注册新 skill
  - 让远程 skill 能落到本地 `skills/user/` 并进入 registry。

## 对外接口

详细说明见：

- [模块对外接口总览](../../docs/architecture/module_public_interfaces.md)
- [本模块接口清单文件](./public_api.py)

接口逐条说明优先参考总文档中的 `modules/data_ingest` 小节；这里保留摘要，方便负责人快速查看。

### 本模块推荐被其他模块使用的入口

- `modules.data_ingest.skill_registry`
  - 当前最明确的局部公开入口，适合拿 skill registry 和 skill factory 能力。
- `modules.data_ingest.tools.data_ingest_fetch`
  - 当前统一的数据接入工具入口。
- `shared.schemas.data_result`
  - 当前统一的数据接入结果契约。

### 典型输入 / 输出对象

- 输入
  - `platform`
  - `category`
  - `query`
- 输出
  - `DataResult`
  - `SkillManifest`
  - `SkillBundle`

### 当前推荐使用的公开能力

- `skill_library.list_manifests(...)`
  - 用于列出当前本地技能库中的 skill。
- `skill_library.load_bundle(skill_id)`
  - 用于加载指定 skill 的完整资产。
- `skill_factory.create_skill(...)`
  - 用于创建并持久化本地 skill。
- `data_ingest_fetch`
  - 用于统一执行一次数据接入。

### 不要直接依赖的内部实现

- `core/connectors.py`
  - 这是平台接入细节，不建议其他模块直接绑定具体 connector。
- `core/service.py`
  - 这是内部服务实现，不建议跳过统一入口直接调用。
- `skill_registry/registry.py`
  - 除非在扩展本模块，否则不建议直接依赖内部扫描细节。

## 迁移规则

如果成员之前的代码在旧结构里，按下面规则迁：

- 旧 `backend/app/data_ingest/*`
  迁到 `modules/data_ingest/core/*`
- 旧 `backend/app/tool/data_ingest_tool.py`
  迁到 `modules/data_ingest/tools/`
- 旧 `backend/app/skill_library/*`
  迁到 `modules/data_ingest/skill_registry/`
- 旧 `backend/skills/*`
  迁到仓库根 `skills/user/`

如果你的代码同时包含：

- 平台抓取逻辑
- 平台字段映射
- skill manifest

优先拆成：

1. `core/` 中的 connector / model / service
2. `skill_registry/` 中的 manifest / factory / registry
3. `skills/user/` 或 `skills/default/` 中的技能资产文件

## 开发约定

- 新平台接入只改本模块和 `skills/`
- 不在 `apps/` 写数据接入逻辑
- 不把推荐规则放进 connector
- 不返回自由文本替代 `DataResult`
- 新增字段时必须同步更新契约文档

## 自测方式

推荐至少执行：

```bash
.venv/bin/python -m pytest tests/data_ingest/test_service.py tests/skill_library/test_factory.py
```

如果改动影响 workflow，再补：

```bash
.venv/bin/python -m pytest tests/service/test_workflow_runner.py
```
