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

- [data_result.md](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/docs/contracts/data_result.md)
- [skill_manifest.md](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/docs/contracts/skill_manifest.md)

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
- 本地 `skills/` 目录扫描

后续新增平台时，应直接在本模块扩展，而不是新建旧式 `backend/app/...` 目录。

## 迁移规则

如果成员之前的代码在旧结构里，按下面规则迁：

- 旧 `backend/app/data_ingest/*`
  迁到 `modules/data_ingest/core/*`
- 旧 `backend/app/tool/data_ingest_tool.py`
  迁到 `modules/data_ingest/tools/`
- 旧 `backend/app/skill_library/*`
  迁到 `modules/data_ingest/skill_registry/`
- 旧 `backend/skills/*`
  迁到仓库根 `skills/`

如果你的代码同时包含：

- 平台抓取逻辑
- 平台字段映射
- skill manifest

优先拆成：

1. `core/` 中的 connector / model / service
2. `skill_registry/` 中的 manifest / factory / registry
3. `skills/` 中的技能资产文件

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
