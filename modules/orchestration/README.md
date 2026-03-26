# Orchestration Module

## 目标

负责把 Skill、Agent、Workflow、Runtime 和 API 组织成完整执行链路。

这是当前仓库的核心编排层，对应团队中的“系统 / Agent 编排模块”负责人。

## 负责范围

- Agent 定义和运行
- Workflow 计划与执行
- Runtime / LLM / Tool / MCP
- API 服务和 CLI 入口背后的实现
- Skill runtime
- Prompt
- 任务调度与状态流转

## 不负责

- 不负责平台数据抓取细节
- 不负责最终业务推荐规则
- 不负责 trace 存储实现本体
- 不负责前端页面实现

## 输入 / 输出

### 输入

- 用户请求
- 已注册 skill
- 业务逻辑模块返回的数据处理结果
- 配置、环境变量、LLM provider

### 输出

- `WorkflowState`
- API `task status / result`
- trace event
- tool / skill 调用链

公共契约见：

- [workflow_state.md](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/docs/contracts/workflow_state.md)
- [trace_record.md](/Users/fanyuhang/Documents/OpenUniflo/Uniflo/docs/contracts/trace_record.md)

## 当前目录说明

- `agents/`
  Manus、ToolCall、Browser、Sandbox、SkillFactory、SWE 等 agent
- `api/`
  FastAPI 服务实现
- `cli/`
  命令行运行逻辑
- `planning/`
  workflow 计划编排
- `workflow/`
  workflow state 和 runner
- `runtime/`
  LLM、tool、sandbox、daytona、mcp 等底层运行时
- `skill_runtime/`
  skill engine / parser / registry
- `prompts/`
  agent / planner prompt
- `chart_visualization/`
  数据分析和图表能力
- `legacy/`
  保留一轮兼容说明，不再新增功能

## 当前实现状态

当前仓库主运行链路已经全部依赖本模块：

- `apps/api/main.py`
- `apps/agent_cli/main.py`
- `apps/workflow_cli/main.py`
- `apps/mcp_cli/main.py`

也就是说，这里已经不是迁移中的镜像目录，而是正式主实现目录。

## 迁移规则

如果成员之前的代码在旧结构里，按下面规则迁：

- 旧 `backend/app/agent/*`
  迁到 `modules/orchestration/agents/*`
- 旧 `backend/app/flow/*`
  迁到 `modules/orchestration/planning/*`
- 旧 `backend/app/workflow/*`
  迁到 `modules/orchestration/workflow/*`
- 旧 `backend/app/tool/*`
  迁到 `modules/orchestration/runtime/tools/*`
- 旧 `backend/app/llm.py`
  迁到 `modules/orchestration/runtime/*`
- 旧 `backend/app/mcp/*`
  迁到 `modules/orchestration/runtime/mcp/*`
- 旧 `backend/run_service.py` 等入口
  不再新增；统一走 `apps/*`

如果你的旧代码同时混了：

- tool 实现
- workflow 控制
- API 返回

请拆成三个位置：

1. `runtime/tools/`
2. `workflow/` 或 `planning/`
3. `api/`

## 开发约定

- `apps/` 不写业务实现，只调用这里
- Runtime 代码不直接写前端逻辑
- Prompt 统一放 `prompts/`
- CLI 行为改动要同步检查 `apps/*`
- 影响 workflow 的改动必须至少跑一条端到端任务

## 自测方式

最低要求：

```bash
.venv/bin/python apps/agent_cli/main.py --help
.venv/bin/python -m pytest tests/service/test_workflow_runner.py tests/audit_trace/test_workflow_store.py
```

如果改动 API / workflow / tool 主链，再补：

```bash
.venv/bin/python apps/api/main.py
```

然后调用：

```bash
curl -s http://127.0.0.1:8000/health
curl -s -X POST http://127.0.0.1:8000/workflow/submit -H 'Content-Type: application/json' -d '{"request":"测试请求"}'
```
