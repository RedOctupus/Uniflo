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

- [workflow_state.md](../../docs/contracts/workflow_state.md)
- [trace_record.md](../../docs/contracts/trace_record.md)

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

## 当前实现状态

当前仓库主运行链路已经全部依赖本模块：

- `apps/api/main.py`
- `apps/agent_cli/main.py`
- `apps/workflow_cli/main.py`
- `apps/mcp_cli/main.py`

也就是说，这里已经不是迁移中的镜像目录，而是正式主实现目录。

## 本模块关注的大功能

相关文档：

- [模块分工](../../docs/architecture/module_ownership.md)
- [详细功能拆解](../../docs/architecture/feature_breakdown_by_module.md)
- [对外接口清单](../../docs/architecture/module_public_interfaces.md)

### 主责大功能

- 自动补齐缺失 skill
- 自动创建缺失 skill
- 自动工作流编排
- 工作流复用与沉淀
- 在线任务运行
- MCP 接入与自动补齐

### 配合大功能

- 跨平台信息采集与整理
- Skill 管理与注册
- 业务结果生成
- 调用轨迹与审计
- 前端产品化交互
- 真实场景验收

### 本模块重点功能点

- 场景识别与 workflow 生成
  - 负责把用户目标变成可执行 workflow。
- 缺 skill 识别与补齐编排
  - 负责决定何时补 skill、补什么、补完如何继续执行。
- 缺 skill 兜底创建
  - 负责在没有现成 skill 时触发 Skill Factory 流程。
- workflow registry 与固化
  - 负责复用已有 workflow，并把 ad-hoc workflow 沉淀为模板。
- 任务服务与 worker
  - 负责异步执行、状态流转、结果查询和恢复机制。
- MCP 连接与补齐
  - 负责加载配置、连接 MCP，并为未来自动补齐预留主线。

### 本模块常见工作项

- 新增一个场景的 workflow 模板
  - 例如商品比价、酒店攻略、天气建议。
- 增加一个 runtime tool
  - 例如远程 skill 工具、搜索工具、执行工具。
- 改造 workflow 匹配规则
  - 例如优先复用模板还是临时编排。
- 增加自动补齐策略
  - 例如缺 skill 的搜索、候选排序、安装和重试逻辑。
- 增加新的 API 能力
  - 例如 workflow 固化确认、skill 管理接口。

## 对外接口

详细说明见：

- [模块对外接口总览](../../docs/architecture/module_public_interfaces.md)
- [本模块接口清单文件](./public_api.py)

接口逐条说明优先参考总文档中的 `modules/orchestration` 小节；这里保留摘要，方便负责人快速查看。

### 本模块推荐被其他模块使用的入口

- `modules.orchestration.api`
  - 当前服务侧最明确的公开入口。
- `modules.orchestration.skill_runtime.tools`
  - 当前 skill 执行和解析入口。
- `apps/api/main.py`
  - 当前 API 服务启动入口。
- `apps/agent_cli/main.py`
  - 当前 CLI 入口。

### 典型输入 / 输出对象

- 输入
  - 用户请求
  - 已注册 skill
  - 业务逻辑模块结果
- 输出
  - `WorkflowState`
  - `task_id`
  - task 状态 / 结果
  - trace event

### 当前推荐使用的公开能力

- `app`
  - FastAPI 应用对象，是 HTTP 服务的统一入口。
- `skill_engine_execute`
  - 用于执行本地或远程 skill。
- `skill_engine_parse`
  - 用于只解析 skill 而不执行。
- `/workflow/submit`
  - 用于提交异步 workflow 任务。
- `/workflow/{task_id}/status`
  - 用于查询任务状态。
- `/workflow/{task_id}/result`
  - 用于查询最终结果。
- `/api/chat`
  - 用于触发基于 `UniFlo`/`Manus` 的 agent 式执行；支持普通响应和流式响应。
- `/api/status`
  - 用于查看 agent chat runtime 是否已初始化、是否可真实执行。
- `UniFlo`
  - 当前结构下对旧分支 `UniFlo` 能力的兼容代理入口，内部基于 `Manus` 演进实现。

### Chat Runtime 环境说明

- 默认会在服务启动时预热 `UniFlo` chat runtime，因此 `/api/health` 和 `/api/status` 会反映真实可用性。
- 当前 OpenAI 兼容 LLM 客户端默认**不继承系统代理环境**，避免机器级 HTTP/SOCKS 代理把 chat 链路拖挂。
- 如确实需要继承系统代理，可显式设置环境变量 `OPENUNIFLO_LLM_TRUST_ENV=1`。
- 当前 chat 运行至少要求：
  - `.env` 中存在有效的 `DEEPSEEK_API_KEY`
  - `config/config.toml` 中 `llm` 配置可解析
  - 本地可直接访问配置里的 `base_url`

### 不要直接依赖的内部实现

- `runtime/*`
  - 这里是运行时细节，不建议跨模块直接依赖具体 tool、LLM 或 sandbox 实现。
  - 特别注意：`runtime/tools/xhs_mediacrawler_tool.py` 只是一个向后兼容的转发壳，真正的实现本体已经归属到 `modules/data_ingest/tools/xhs_mediacrawler.py`。**架构规范提醒：新代码不应再把平台接入实现放回 orchestration，且未来新代码依赖请直接从 `data_ingest` 引入。**
- `agents/*`
  - 这里是 agent 具体实现，不应成为其他模块的稳定依赖。
- `planning/*`
  - 这里是 workflow 生成细节，不应被业务模块直接依赖。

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
