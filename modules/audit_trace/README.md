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
