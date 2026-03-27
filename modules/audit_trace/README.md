# Audit Trace Module

## 目标

负责记录和查询系统执行轨迹，确保任务、workflow、skill 和 tool 调用过程可追溯。

对应团队中的“调用轨迹与审计模块”负责人。

## 负责范围

- task / workflow / trace store
- trace 结构定义
- trace 查询模型
- 回放结构预留

## 不负责

- 不负责 workflow 编排逻辑本体
- 不负责平台抓取
- 不负责最终页面展示
- 不负责前端状态管理

## 输入 / 输出

### 输入

- 编排模块上报的 trace event
- task 状态更新
- skill / tool / agent 调用摘要

### 输出

- `TraceRecord`
- task / trace 查询结果
- workflow 对应的 trace 列表

公共契约见：

- [trace_record.md](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/docs/contracts/trace_record.md)
- [workflow_state.md](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/docs/contracts/workflow_state.md)

## 当前目录说明

- `store/`
  当前已落地的 SQLite task / trace 存储
- `models/`
  与 task / workflow / trace 相关的数据模型
- 后续可继续补：
  - `query/`
  - `replay/`
  - `tests/`

## 当前实现状态

当前 `WorkflowStore` 真实实现已经在本模块：

- [workflow_store.py](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/modules/audit_trace/store/workflow_store.py)

编排模块只负责调用，不再持有真实存储实现。

## 本模块关注的大功能

相关文档：

- [模块分工](../../docs/architecture/module_ownership.md)
- [详细功能拆解](../../docs/architecture/feature_breakdown_by_module.md)
- [对外接口清单](../../docs/architecture/module_public_interfaces.md)

### 主责大功能

- 调用轨迹与审计

### 配合大功能

- 跨平台信息采集与整理
- Skill 管理与注册
- 自动补齐缺失 skill
- 自动创建缺失 skill
- 自动工作流编排
- 工作流复用与沉淀
- 在线任务运行
- MCP 接入与自动补齐
- 真实场景验收

### 本模块重点功能点

- trace 记录与查询
  - 负责保存任务执行过程和查询结果。
- task/run 持久化
  - 负责保持任务状态、结果和轨迹摘要可恢复。
- workflow 版本审计
  - 负责记录 ad-hoc workflow 到 template 的沉淀关系。
- MCP / skill / workflow 补齐过程追踪
  - 负责记录“发现缺能力 -> 补齐 -> 重试”的完整过程。

### 本模块常见工作项

- 扩展 `TraceRecord` 字段
  - 例如增加耗时、artifact、错误分类等。
- 补查询接口
  - 例如按 task、workflow、skill 查询 trace。
- 补 replay 数据结构
  - 为后续回放页面或审计工具做准备。
- 优化持久化结构
  - 例如 task/result/trace summary 的拆分与索引。
- 支持 workflow 版本历史
  - 记录某个模板如何从一次任务沉淀出来。

## 对外接口

详细说明见：

- [模块对外接口总览](../../docs/architecture/module_public_interfaces.md)
- [本模块接口清单文件](./public_api.py)

接口逐条说明优先参考总文档中的 `modules/audit_trace` 小节；这里保留摘要，方便负责人快速查看。

### 本模块推荐被其他模块使用的入口

- `modules.audit_trace.store`
  - 当前最明确的审计与持久化入口。
- `shared.schemas.trace_record`
  - 当前统一 trace 契约。

### 典型输入 / 输出对象

- 输入
  - task 状态更新
  - trace event
  - workflow / skill / tool 执行摘要
- 输出
  - task 查询结果
  - trace 列表
  - `TraceRecord`

### 当前推荐使用的公开能力

- `workflow_store.submit_task(...)`
  - 用于持久化新任务。
- `workflow_store.get_task(task_id)`
  - 用于查询指定任务。
- `workflow_store.list_traces(task_id)`
  - 用于查询指定任务的 trace。
- `workflow_store.complete_task(...)`
  - 用于写入任务完成结果。
- `workflow_store.fail_task(...)`
  - 用于写入任务失败状态。

### 不要直接依赖的内部实现

- `store/workflow_store.py`
  - 除非在扩展存储实现，否则不建议跨模块直接依赖具体实现文件。
- 未来 `query/`、`replay/` 下的内部细节
  - 应通过统一查询入口对外，而不是直接操作内部实现。

## 迁移规则

如果成员之前的代码在旧结构里，按下面规则迁：

- 旧 `backend/app/service/store.py`
  迁到 `modules/audit_trace/store/`
- 旧写在 API 层里的 trace 查询逻辑
  优先抽到本模块

简单判断规则：

- 如果代码是在“记录系统发生了什么”
  放本模块
- 如果代码是在“决定系统要做什么”
  放 `modules/orchestration`

## 开发约定

- 不反向依赖前端
- 不把业务决策逻辑写进 trace store
- trace 字段命名要稳定，避免前端或分析工具依赖被频繁打断

## 自测方式

推荐至少执行：

```bash
.venv/bin/python -m pytest tests/audit_trace/test_workflow_store.py tests/service/test_workflow_runner.py
```
