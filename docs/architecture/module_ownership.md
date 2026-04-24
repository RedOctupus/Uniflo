# Module Ownership

## 当前仓库结构

当前仓库已经从旧 `backend/app` 结构迁到新的分层结构。现在可以按下面这几层理解整个项目：

### 1. 主开发区

- `apps/`
  - 运行入口层，只负责启动 API、CLI、MCP 等入口，不承载核心业务实现。
- `modules/`
  - 核心业务实现层，业务模块的主要代码都应放在这里。

### 2. 跨模块公共层

- `shared/`
  - 放多个模块共同使用的 schema、配置封装和工具。
  - 只有当一个对象已经明确被多个模块共同消费时，才应该放到这里。

### 3. 仓库级支撑层

- `config/`
  - 全局配置文件，例如应用配置和 MCP 配置。
- `tests/`
  - 统一测试目录。测试责任仍归各模块负责人，不因为目录统一就变成“没人负责”。
- `docs/`
  - 架构、契约、迁移和协作文档。
- `skills/`
  - 本地 skill 资产库，存放 skill 文件和定义，不放 skill runtime 实现代码。

### 4. 非核心但仍需理解的目录

- `integrations/`
  - 外部协议和独立集成服务，不承载 5 个核心模块的主业务逻辑。注意 `modules/orchestration/integrations` 已经清理，不再是当前源码结构的一部分。
- `legacy/`
  - 历史兼容代码，只读不扩展。注意 `modules/orchestration/legacy` 已经清理，不再是当前源码结构的一部分。
- `frontend/`
  - 前端兼容壳；真实前端源码位于 `modules/frontend_client/web`。构建产物目录（如 `dist`、`node_modules`）已被清理，不再作为当前源码结构的一部分。
- `workspace/`、`logs/`
  - 运行产物目录，不放源码。

## Core Modules

1. `modules/data_ingest`
   - 平台 connector、adapter、`DataResult`、数据获取
   - 相关链接：
     - [模块 README](../../modules/data_ingest/README.md)
     - [接口清单](../../modules/data_ingest/public_api.py)
     - [功能拆解](./feature_breakdown_by_module.md)
     - [接口说明](./module_public_interfaces.md)
     - [数据契约](../contracts/data_result.md)
2. `modules/business_logic`
   - 清洗、标准化、聚合、排序、结果构建
   - 相关链接：
     - [模块 README](../../modules/business_logic/README.md)
     - [接口清单](../../modules/business_logic/public_api.py)
     - [功能拆解](./feature_breakdown_by_module.md)
     - [接口说明](./module_public_interfaces.md)
     - [中间结果契约](../../shared/schemas/normalized_result.py)
     - [最终结果契约](../../shared/schemas/final_result.py)
3. `modules/skill_lifecycle`
   - skill registry、local library、creation、acquisition、remote source/provider、usability verifier、second-level skill definition lifecycle
   - 相关链接：
     - [模块 README](../../modules/skill_lifecycle/README.md)
     - [接口清单](../../modules/skill_lifecycle/public_api.py)
     - [接口说明](./module_public_interfaces.md)
4. `modules/personal_space`
   - 用户拥有的本地可复用资产实例；P2-4 保存、列表、详情、更新、禁用/删除、再次执行二级 Skill 个人资产
   - 相关链接：
     - [模块 README](../../modules/personal_space/README.md)
     - [接口清单](../../modules/personal_space/public_api.py)
     - [接口说明](./module_public_interfaces.md)
5. `modules/orchestration`
   - agent/runtime、workflow、task worker、API、runtime tool 调用；不拥有 skill 资产生命周期
   - 相关链接：
     - [模块 README](../../modules/orchestration/README.md)
     - [接口清单](../../modules/orchestration/public_api.py)
     - [功能拆解](./feature_breakdown_by_module.md)
     - [接口说明](./module_public_interfaces.md)
     - [workflow 状态契约](../../shared/schemas/workflow_state.py)
     - [API 入口](../../apps/api/main.py)
6. `modules/audit_trace`
   - task/trace store、查询、回放结构
   - 相关链接：
     - [模块 README](../../modules/audit_trace/README.md)
     - [接口清单](../../modules/audit_trace/public_api.py)
     - [功能拆解](./feature_breakdown_by_module.md)
     - [接口说明](./module_public_interfaces.md)
     - [trace 契约](../../shared/schemas/trace_record.py)
7. `modules/frontend_client`
   - 前端页面、状态管理、API 对接
   - 相关链接：
     - [模块 README](../../modules/frontend_client/README.md)
     - [功能拆解](./feature_breakdown_by_module.md)
     - [模块分工](./module_ownership.md)

## 负责人需要关注什么

每个模块负责人不是只负责 `modules/<module_name>/` 这个目录本身，而是负责这个模块能力在仓库中的完整落点：

- 主实现通常在 `modules/`
- 共享契约通常在 `shared/`
- 运行配置通常在 `config/`
- 测试通常在 `tests/`
- 协作文档通常在 `docs/`
- skill 相关资产通常在 `skills/`

换句话说，模块负责人负责的是“模块能力在仓库中的整条链”，不是只盯一个目录。

## 每个模块与其他目录的关系

### `shared/`

- `shared/` 只放公共 schema、config、utils
- 禁止把某个模块的私有实现细节塞进 `shared/`
- 禁止跨模块直接依赖私有实现，优先通过公开接口和共享契约协作

具体例子：

- `data_ingest` 负责的数据输出契约在：
  - `shared/schemas/data_result.py`
- `skill_lifecycle` 负责的共享 skill 契约在：
  - `shared/schemas/skill_manifest.py`
  - `shared/schemas/skill_creation.py`
  - `shared/schemas/skill_acquisition.py`
  - `shared/schemas/second_level_skill.py`
- `personal_space` 负责的共享个人资产契约在：
  - `shared/schemas/personal_space.py`
- `business_logic` 负责的中间结果和最终结果契约在：
  - `shared/schemas/normalized_result.py`
  - `shared/schemas/final_result.py`
- `orchestration` 负责的 workflow 状态契约在：
  - `shared/schemas/workflow_state.py`
- `audit_trace` 负责的 trace 契约在：
  - `shared/schemas/trace_record.py`

如果你改了这些共享契约，就不是“只改自己模块内部”，而是改了多个模块的协作边界。

### `config/`

- `config/` 只放仓库级运行配置，不放业务实现
- 当一个模块新增了运行开关、外部服务配置或默认能力配置时，可能需要同步更新这里

具体例子：

- `orchestration` 负责人最常和：
  - `config/config.toml`
  - `config/mcp.json`
  打交道，例如增加 LLM、MCP、worker 相关配置
- `data_ingest` 负责人如果新增真实天气 API 或 adapter，也可能要增加配置项

### `tests/`

- `tests/` 是统一测试目录，但测试责任仍归对应模块负责人

具体例子：

- `data_ingest` 负责人应关注：
  - `tests/data_ingest/`
- `orchestration` 负责人应关注：
  - workflow / service 相关测试
- `audit_trace` 负责人应关注：
  - `tests/audit_trace/`

一句话：测试目录统一，不代表责任模糊。

### `docs/`

- `docs/` 是团队协作契约的一部分，不是做完代码后才可选更新

模块负责人至少要看：

- `docs/architecture/module_ownership.md`
- `docs/architecture/feature_breakdown_by_module.md`
- `docs/architecture/module_public_interfaces.md`
- `docs/contracts/*`

具体例子：

- 如果 `data_ingest` 改了 `DataResult`，除了改代码，还要看：
  - `docs/contracts/data_result.md`
- 如果 `orchestration` 改了 workflow 的协作边界，也应该同步更新架构说明

### `skills/`

- `skills/` 是本地 skill 定义资产库，不是 skill runtime 或个人空间资产实例的实现目录

具体例子：

- `skill_lifecycle` 负责人主要负责：
  - skill 如何被扫描、加载、注册、创建、获取、验证，以及二级定义如何组装/执行
- `personal_space` 负责人主要负责：
  - 用户保存的二级 Skill 个人资产如何被保存、管理、禁用/删除和再次执行
- `orchestration` 负责人主要负责：
  - 什么时候选择 skill、执行 skill、补齐 skill

一句话：`skill_lifecycle` 管可执行 skill 定义，`personal_space` 管用户保存的可复用资产实例，`orchestration` 管怎么调用。

### `integrations/`

- `integrations/` 放外部协议和独立集成服务
- 核心模块可以使用它，但不应把主业务实现继续写进这里

具体例子：

- `orchestration` 负责人最可能需要和 `integrations/` 打交道
  - 比如接外部协议、外部 Skill 市场、独立 MCP 服务
- 但 `business_logic` 不应该直接深耦合到 `integrations/` 内部实现

### `legacy/`

- `legacy/` 是历史兼容区，不是当前主开发区
- 默认不要往这里新增真实功能

具体例子：

- 需要对照旧实现、排查兼容问题时可以查
- 但新功能应回到 `modules/` / `shared/` / `apps/`

## Runtime Shell

- `apps/` 只放运行入口
- `config/` 只放全局配置
- `tests/` 只放统一测试入口
- 根 `.venv/` 是唯一默认 Python 虚拟环境

具体例子：

- `apps/api/main.py`
  - 只负责启动 API 服务
  - 真正 workflow / task / skill 执行逻辑仍在 `modules/orchestration`
- 如果有人开始在 `apps/` 里写大量业务逻辑，说明边界又在退化

## Detailed Feature Breakdown

- 详细的大功能拆解、模块归属、功能点和工作项说明，见：
  - `docs/architecture/feature_breakdown_by_module.md`

## Module Public Interfaces

- 模块推荐对外入口、稳定 public API 和内部实现边界，见：
  - `docs/architecture/module_public_interfaces.md`

## Non-Module Directories

- `frontend/`
  兼容壳；真实前端实现位于 `modules/frontend_client/web`。其中构建产物 `dist` 和 `node_modules` 已不作为源码结构。
- `integrations/`
  外部协议与独立集成服务，不承载 5 个核心模块业务逻辑。`modules/orchestration/integrations` 已被清理。
- `legacy/`
  冻结兼容代码，只读不扩展。`modules/orchestration/legacy` 已被清理。
- `workspace/`、`logs/`
  运行产物目录，不放源码

## 给模块负责人的一句话说明

- `data_ingest` 负责人
  - 你主负责 `modules/data_ingest`，同时要对 `shared` 里的 `DataResult` 契约以及对应测试负责。
- `skill_lifecycle` 负责人
  - 你主负责 `modules/skill_lifecycle`，同时要对 `shared` 里的 skill 契约、`skills/` 里的 skill 资产可用性，以及 P2-1/P2-2/P2-3 回归测试负责。
- `business_logic` 负责人
  - 你主负责 `modules/business_logic`，同时要维护 `NormalizedResult/FinalResult` 这类共享结果契约，并保证前后模块能稳定消费。
- `orchestration` 负责人
  - 你主负责 `modules/orchestration`，同时要主导 `apps/` 入口、`config/` 运行配置、部分 `integrations/` 接入，以及 workflow 主链测试。
- `audit_trace` 负责人
  - 你主负责 `modules/audit_trace`，同时要维护 `TraceRecord` 契约，并保证 trace / task / result 的查询和展示字段稳定。
- `frontend_client` 负责人
  - 你主负责 `modules/frontend_client`，同时要对接 `orchestration` API、消费共享结果契约，并明确 `frontend/` 只是兼容壳。
