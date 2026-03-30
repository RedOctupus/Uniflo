# Scenario Validation Guide

## 目的

本说明提供一条可以在当前仓库中直接复现的场景验证流程，用来确认：

- API 能启动
- workflow 能提交
- skill 能执行
- normalize 能执行
- trace 能写入
- result 能落库并可查询

这份文档验证的是**系统主链路是否可用**，不是验证业务数据是否已经是生产级真实数据。

如果你还要验证 `feature/FBR-v1` 整合进来的 agent/chat 能力，这份文档后半部分也包含 `/api/chat` 的真实可运行检查。

## 从 0 开始准备验证环境

如果你是第一次在本仓库做验证，建议按下面顺序准备。

### 1. 克隆仓库

```bash
git clone git@github.com:OpenUniflo/Uniflo.git
cd Uniflo
```

### 2. 准备 Python 环境

建议使用 Python 3.12+。

如果本地还没有虚拟环境：

```bash
python3 -m venv .venv
source .venv/bin/activate
```

如果仓库已经有 `.venv`，直接激活即可：

```bash
source .venv/bin/activate
```

### 3. 安装 Python 依赖

```bash
pip install -r requirements.txt
```

如果后续需要跑 crawl4ai 相关内容，再额外安装：

```bash
pip install -r requirements-crawl4ai.txt
```

### 4. 准备配置文件

如果本地还没有配置文件，先复制示例：

```bash
cp config/config.example.toml config/config.toml
cp .env.example .env
```

如果你需要真实 LLM 调用，再把 `.env` 或环境变量中对应的 key 配好（具体取决于你的 `config/config.toml`）。
如果当前只是验证主链路可运行，默认配置即可完成这份场景验证。

当前仓库的 chat runtime 会读取 `config/config.toml`（或 `config/config.example.toml`）里的 LLM 配置。
如果你的机器设置了全局 HTTP/SOCKS 代理，而该代理并不能真正访问 LLM 提供方，当前实现会默认**不继承系统代理环境**。
如确实需要让 LLM 客户端继承系统代理，可显式设置：

```bash
export OPENUNIFLO_LLM_TRUST_ENV=1
```

### 5. 确认仓库级目录存在

下面这些目录如果不存在，运行过程中通常会自动创建；如果你想手动确认，也可以先建好：

```bash
mkdir -p workspace logs
```

### 6. 先做一次最小回归

建议在开始场景验证前先跑一次核心测试，确认仓库基础状态正常：

```bash
source .venv/bin/activate
python -m pytest tests/data_ingest/test_service.py tests/skill_library/test_factory.py tests/service/test_workflow_runner.py tests/audit_trace/test_workflow_store.py
```

预期结果：

```text
4 passed
```

如果这一步不通过，建议先修复环境或代码问题，再继续下面的场景验证。

## 场景

验证请求：

```text
我下周去杭州出差两天，帮我整理合适的酒店、小红书出行攻略，并给我一个简洁方案
```

当前这条场景会触发：

- `resolve_missing_skill_ctrip_hotel`
- `search_remote_skill_ctrip_hotel`
- `resolve_missing_skill_xiaohongshu_content`
- `search_remote_skill_xiaohongshu_content`
- `data_ingest_normalize`

## 前提条件

- 当前目录位于仓库根目录
- 已按上面的步骤准备好 `.venv`
- 依赖已安装
- 配置文件已准备好
- 核心回归已通过

## 步骤 1：启动 API

在仓库根目录执行：

```bash
source .venv/bin/activate
python apps/api/main.py --host 127.0.0.1 --port 8001
```

预期日志中出现：

```text
Uvicorn running on http://127.0.0.1:8001
```

说明：

- 本指南默认使用 `8001`，避免本机 Docker/其他服务占用 `8000` 导致启动失败。

## 步骤 2：健康检查

新开一个终端，在仓库根目录执行：

```bash
curl -s http://127.0.0.1:8001/health
```

预期返回：

```json
{"ok":true,"service":"openuniflo-backend","skills":0}
```

说明：

- 当前仓库默认不再内置本地 mock skill bundle。
- 如果后续你已经成功从远程安装过可用 skill，这里的 `skills` 数字可能大于 `0`，属于正常现象。

## 步骤 3：提交场景任务

```bash
curl -s -X POST http://127.0.0.1:8001/workflow/submit \
  -H 'Content-Type: application/json' \
  -d '{"request":"我下周去杭州出差两天，帮我整理合适的酒店、小红书出行攻略，并给我一个简洁方案"}'
```

预期返回类似：

```json
{"ok":true,"task_id":"task_xxxxxxxx"}
```

记录这个 `task_id`，后续所有查询都使用它。

## 步骤 3A：验证 chat runtime 已真实初始化

如果你还要验证整合后的 agent/chat 链路，在提交 workflow 之前先检查：

```bash
curl -s http://127.0.0.1:8001/api/health
curl -s http://127.0.0.1:8001/api/status
```

预期返回里应包含：

- `agent_initialized = true`
- `chat_error = null` 或 `error = null`

这说明 chat runtime 已经不是“未初始化占位状态”，而是当前环境下真实可用。

## 步骤 3B：验证非流式 chat

```bash
curl -s -X POST http://127.0.0.1:8001/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"prompt":"你现在处于自检模式。禁止调用任何工具。请只返回两个大写字母：OK","stream":false}'
```

预期返回类似：

```json
{"content":"OK","status":"success","metadata":{"steps":1,"agent":"UniFlo","timestamp":"..."}}
```

这一步验证的是：

- `/api/chat` 非流式请求能返回 `200`
- `UniFlo`/`Manus` 主代理已经能在当前环境真实执行
- chat 链路没有因为本次迁移而挂掉

## 步骤 3C：验证流式 chat

```bash
curl -N -s -X POST http://127.0.0.1:8001/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"prompt":"你现在处于自检模式。禁止调用任何工具。请只返回两个大写字母：OK","stream":true,"session_id":"stream-check"}'
```

预期至少能看到：

- `start`
- `thinking`
- `response`
- `complete`

典型输出类似：

```text
data: {"type":"start",...}
data: {"type":"thinking",...}
data: {"type":"response","content":"OK",...}
data: {"type":"complete","content":"OK",...}
```

## 步骤 4：查询任务状态

优先用接口查询：

```bash
curl -s http://127.0.0.1:8001/workflow/<task_id>/status
curl -s http://127.0.0.1:8001/workflow/task_eaf07bcbbcee/status

```

如果当前本地环境里状态查询偶发不稳定，可以直接查本地 SQLite：

```bash
python -c "import sqlite3; conn=sqlite3.connect('workspace/openuniflo.db'); conn.row_factory=sqlite3.Row; row=conn.execute('select task_id,status,workflow_id,error from workflow_tasks where task_id=?', ('<task_id>',)).fetchone(); print(dict(row) if row else None)"
```

预期结果：

- `status` 为 `completed`
- `workflow_id` 非空
- `error` 为空字符串

## 步骤 5：查询任务结果

优先用接口查询：

```bash
curl -s http://127.0.0.1:8001/workflow/<task_id>/result
curl -s http://127.0.0.1:8001/workflow/task_eaf07bcbbcee/result

```

如果接口查询不稳定，可以直接查库：

```bash
python -c "import sqlite3; conn=sqlite3.connect('workspace/openuniflo.db'); conn.row_factory=sqlite3.Row; row=conn.execute('select result_json from workflow_tasks where task_id=?', ('<task_id>',)).fetchone(); print(row['result_json'] if row else None)"
```

预期结果里至少应包含：

- `summary` 字段存在
- `trace_refs` 字段存在
- 结果对象可以正常反序列化查询

说明：

- 当前场景 A 的主要目的，是验证“workflow 能提交、远程 skill 搜索会触发、结果和 trace 能落库可查询”。
- 由于仓库默认已不再保留本地 mock skill，且远程 SkillsMP 是否存在可安装 skill 取决于线上实际数据，`total_records` 可能为 `0`，这不应再直接判定为主链路失败。

## 步骤 6：查询 trace

```bash
python -c "import sqlite3; conn=sqlite3.connect('workspace/openuniflo.db'); rows=conn.execute('select step_id from workflow_traces where task_id=? order by id asc', ('<task_id>',)).fetchall(); print([r[0] for r in rows])"
```

预期看到类似：

```python
[
  'resolve_missing_skill_ctrip_hotel',
  'search_remote_skill_ctrip_hotel',
  'resolve_missing_skill_xiaohongshu_content',
  'search_remote_skill_xiaohongshu_content',
  'normalize_results'
]
```

## 验收标准

满足下面几点，即可认为当前主链路验证通过：

- API 可以启动
- `/health` 正常
- `/api/health` 和 `/api/status` 反映 chat runtime 可用
- `/api/chat` 非流式请求返回 `200`
- `/api/chat` 流式请求能完整输出 `start/thinking/response/complete`
- workflow 可以提交
- task 状态能进入 `completed`
- result 已写入
- trace 已写入
- trace 中可看到缺失 skill 的解析和远程搜索步骤

## 如何理解这次验证结果

这条验证通过，说明：

- 当前仓库的启动链路正常
- 编排链路正常
- skill 调度正常
- normalize 正常
- trace 存储正常
- 结果持久化正常

但这次验证**不代表业务数据已经是真实生产数据**。

当前场景 A 更适合验证：

- 系统主流程
- 目录重构后的运行完整性
- 模块协作是否通畅

而不是验证“杭州酒店和攻略数据已经真实接入”。

如果你要验证“确实能拿到真实数据并完成自动补 skill”，请优先使用下面的场景 B。

## 验证完成后停止服务

```bash
lsof -tiTCP:8001 -sTCP:LISTEN | xargs -I {} kill {}
```

## 可选：前端联调验证

如果你还要验证迁入后的默认前端，后端启动后再开一个终端：

```bash
cd modules/frontend_client/web
npm install
VITE_API_URL=http://127.0.0.1:8001 
npm run dev -- --host 127.0.0.1 --port 5173
```

预期：

- Vite 正常启动
- 页面可加载默认聊天式 UI
- 对话页可以调用 `/api/chat`
- “工作流与 Skills”页可以读取 `/skills` 并提交 `/workflow/submit`

## 场景 B：天气自动补 Skill（验收自动补齐闭环）

验证请求：

```text
帮我查杭州未来3天天气，给出最高/最低温、降雨概率和风速
```

提交任务：

```bash
curl -s -X POST http://127.0.0.1:8001/workflow/submit \
  -H 'Content-Type: application/json' \
  -d '{"request":"帮我查杭州未来3天天气，给出最高/最低温、降雨概率和风速"}'
```

预期 trace（`/workflow/<task_id>/result` 或 `/workflow/<task_id>/status` 返回的 traces）里包含类似 step：

- `resolve_missing_skill_weather_forecast`
- `search_remote_skill_weather_forecast`
- 远程不可用（例如缺少 `SKILLSMP_API_KEY`）时走本地创建：
  - `create_local_skill_weather_forecast`
  - `register_skill_weather_forecast`
- `retry_workflow_weather_forecast`
- `collect_<weather-skill-id>`
- `normalize_results`

验收点：

- task 进入 `completed`
- 最终 result 的 `total_records` 大于 0
