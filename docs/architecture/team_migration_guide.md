# Team Migration Guide

## 目的

本说明用于帮助团队成员把基于旧结构开发的内容，迁移到当前仓库结构中，并在迁移后保持功能可运行、职责边界清晰。

当前仓库已经完成主链路重构，新的正式结构是：

- `apps/`
- `modules/`
- `shared/`
- `config/`
- `tests/`
- `skills/`
- `integrations/`
- `legacy/`

后续开发默认不再进入旧 `backend/app` 结构。

## 先理解当前仓库的分层

### 1. 运行壳

- `apps/`
  只放启动入口，不放业务实现

### 2. 5 个核心模块

- `modules/data_ingest`
- `modules/business_logic`
- `modules/orchestration`
- `modules/audit_trace`
- `modules/frontend_client`

### 3. 公共层

- `shared/`
  放公共 schema、config、utils

### 4. 其他仓库级目录

- `config/`
  配置
- `tests/`
  测试
- `skills/`
  技能资产
- `integrations/`
  外部协议和独立集成服务
- `legacy/`
  冻结兼容代码，不再新增功能

## 总迁移规则

一条最重要的规则：

- 新代码先判断“属于哪个模块”
- 再放到对应模块目录
- 不要因为“以前在 backend/app/xxx”就继续沿用旧分层方式

判断方法：

- 抓平台数据：`modules/data_ingest`
- 处理数据并生成结果：`modules/business_logic`
- 编排任务、运行 agent、暴露 API：`modules/orchestration`
- 记录 task/trace：`modules/audit_trace`
- 页面、组件、前端状态：`modules/frontend_client`

## 旧结构到新结构的高频映射

### 数据接入相关

- `backend/app/data_ingest/*`
  -> `modules/data_ingest/core/*`
- `backend/app/tool/data_ingest_tool.py`
  -> `modules/data_ingest/tools/*`
- `backend/app/skill_library/*`
  -> `modules/data_ingest/skill_registry/*`
- `backend/skills/*`
  -> `skills/*`

### 业务逻辑相关

- `backend/app/tool/data_processing_tool.py`
  -> `modules/business_logic/tools/normalize.py`
- 旧 workflow / agent 中硬编码的结果处理规则
  -> `modules/business_logic/*`

### 编排相关

- `backend/app/agent/*`
  -> `modules/orchestration/agents/*`
- `backend/app/flow/*`
  -> `modules/orchestration/planning/*`
- `backend/app/workflow/*`
  -> `modules/orchestration/workflow/*`
- `backend/app/tool/*`
  -> `modules/orchestration/runtime/tools/*`
- `backend/app/llm.py`
  -> `modules/orchestration/runtime/*`
- `backend/app/mcp/*`
  -> `modules/orchestration/runtime/mcp/*`
- `backend/run_service.py`
  -> `apps/api/main.py`
- `backend/main.py`
  -> `apps/agent_cli/main.py`

### 审计相关

- `backend/app/service/store.py`
  -> `modules/audit_trace/store/*`

### 前端相关

- 根 `frontend/src/*`
  -> `modules/frontend_client/web/src/*`
- 根 `frontend/`
  保留兼容壳，不继续写真实页面实现

## 按成员分工的迁移步骤

### 数据接入模块负责人

1. 找出你当前旧代码里的 connector / adapter / skill manifest / 数据模型
2. 迁到 `modules/data_ingest/core` 或 `modules/data_ingest/skill_registry`
3. 如果是技能资产文件，迁到根 `skills/`
4. 确保输出仍符合 `DataResult`

### 业务逻辑模块负责人

1. 找出旧代码里所有清洗、去重、聚合、排序逻辑
2. 从 workflow / tool / API 层里抽离出来
3. 放进 `modules/business_logic`
4. 保证输入是 `DataResult`，输出是稳定结果对象

### 编排模块负责人

1. 找出旧 agent / workflow / tool / API 代码
2. 按职责拆分到 `agents/`、`workflow/`、`planning/`、`runtime/`、`api/`
3. 检查是否把业务规则错误留在本模块
4. 入口只通过 `apps/*` 暴露

### 审计模块负责人

1. 找出旧 task / trace store 和查询逻辑
2. 迁到 `modules/audit_trace`
3. 保证字段名对前端稳定

### 前端模块负责人

1. 找出根 `frontend` 里的真实页面源码
2. 迁到 `modules/frontend_client/web`
3. 根 `frontend` 只保留 Node 依赖和转发配置

## 不要做的事

- 不要在 `apps/` 写业务实现
- 不要把新代码写进 `legacy/`
- 不要把协议适配当成核心业务实现写进 `integrations/`
- 不要把运行产物写进源码目录
- 不要继续恢复旧 `backend/app` 结构

## 迁移单个文件时的判断规则

如果一个文件里混了多种职责，不要原样搬迁。

先拆成：

1. 平台接入
2. 业务处理
3. 编排控制
4. trace 记录
5. 前端展示

然后分别迁到对应模块。

一个简单例子：

- 旧文件既做 HTTP 抓取，又做推荐排序，又拼 API 返回

应该拆成：

- `modules/data_ingest/*` 中的抓取部分
- `modules/business_logic/*` 中的排序部分
- `modules/orchestration/api/*` 中的返回编排部分

## 迁移后必须检查什么

### 代码层检查

- 是否还引用旧 `backend/app` 路径
- 是否把业务逻辑放错模块
- 是否修改了公共契约却没同步文档

### 运行检查

至少执行：

```bash
.venv/bin/python apps/agent_cli/main.py --help
.venv/bin/python -m pytest tests/data_ingest/test_service.py tests/skill_library/test_factory.py tests/service/test_workflow_runner.py tests/audit_trace/test_workflow_store.py
```

如果你改了 API / workflow / tool 主链，再执行：

```bash
.venv/bin/python apps/api/main.py
curl -s http://127.0.0.1:8000/health
```

必要时再提交一条 workflow：

```bash
curl -s -X POST http://127.0.0.1:8000/workflow/submit -H 'Content-Type: application/json' -d '{"request":"测试迁移后的主链路"}'
```

## 提交前检查清单

- 代码已经放到正确模块
- 没有新增对 `legacy/` 的依赖
- 没有把真实实现放进 `frontend/` 兼容壳
- 没有新增旧结构路径
- 核心回归通过
- README / 契约文档已同步

## 参考文档

- [module_ownership.md](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/docs/architecture/module_ownership.md)
- [repository_migration_map.md](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/docs/architecture/repository_migration_map.md)
- [repository_conventions.md](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/docs/architecture/repository_conventions.md)
