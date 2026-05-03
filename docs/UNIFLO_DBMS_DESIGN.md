# Uniflo-DBMS 设计方案（与现有前后端对齐）

本文档将 **Uniflo-DBMS 管理子系统（PostgreSQL 版）** 与当前仓库中的 **前端（Vite/React）**、**aiohttp API 服务**、**CLI `uniflo serve`** 放在同一架构下说明：现有能力、数据落点、以及把 PG 元数据库接入后的分层与接口规划。

---

## 1. 目标与边界

### 1.1 目标

- 在 **PostgreSQL** 中维护 DBMS 侧的系统元数据：管理员账号、登录审计、后续可扩展的角色/权限与数据字典表。
- 与 **Uniflo 主应用** 解耦又可集成：主应用继续负责 Agent、对话、工作区、Runs 等；DBMS 子系统负责「谁可以管什么」与审计轨迹。
- API 形态与现有风格一致：**JSON REST**（与当前 `/api/*` 一致），必要时可扩展 **OpenAI 兼容路径** 之外的独立前缀，例如 `/api/dbms/*`。

### 1.2 非目标（首版可不做）

- 用 PG 替换当前 `workspace/runs/runs.json`、`trace/events.jsonl` 等 **本地 JSON/JSONL** 存储（可作为后续阶段）。
- 在首版实现完整 SQL 引擎或自研存储引擎；**PG 作为受信任的存储与事务引擎** 即可。

---

## 2. 与现有 Uniflo 架构的关系

### 2.1 进程与入口

| 组件 | 职责 | 仓库位置 |
|------|------|----------|
| **CLI** | 加载配置、构造 `AgentLoop`、启动 HTTP 服务 | `uniflo/cli/commands.py` → `serve` |
| **HTTP Server** | aiohttp `Application`：OpenAI 兼容接口 + Web UI 静态资源挂载 + 业务 REST | `uniflo/api/server.py` → `create_app` |
| **前端** | 调用同源或代理后的 API；默认开发时代理到后端 | `web/src/lib/api.ts`、`vite.config.ts` |

`serve` 会打印监听地址与 `/v1/chat/completions`；API 端口来自配置（默认 **8900**，见 `uniflo/config/schema.py` 中 `ApiConfig.port`）。

### 2.2 当前 HTTP 路由面（与 DBMS 集成点对齐）

`create_app` 已注册的路由包括（节选，便于对照「在哪里挂 DBMS」）：

- **存活与模型**：`GET /health`、`GET/POST /v1/chat/completions`、`GET /v1/models`
- **渲染与运行时**：`POST /api/render/markdown`、`GET /api/runtime/status`
- **工作区**：`GET /api/workspace/roots|list|search|stats`
- **Runs 与二级技能**：`POST/GET /api/runs`、`GET /api/runs/{id}`、`GET /api/runs/{id}/trace`、`/api/second-level-skills/...`

上述路由在 `uniflo/api/server.py` 的 `create_app` 中集中注册；**新增 DBMS 管理接口建议在同一工厂函数内注册**，便于共享 CORS 中间件、统一错误体、以及可选的鉴权中间件。

### 2.3 当前持久化（文件侧「数据字典」雏形）

| 数据 | 实现 | 说明 |
|------|------|------|
| Runs 列表 | `RunStore` + `write_json` | `workspace/runs/runs.json` |
| Trace | `TraceStore` | `workspace/trace/events.jsonl` |
| 会话与配置 | `SessionManager`、用户 `config.json` 等 | 与 Agent 生命周期相关 |

`uniflo/data/json_store.py` 提供原子写 JSON、追加 JSONL——适合单机与开发；**DBMS 元数据（多管理员、审计、权限）更适合 PG**。

### 2.4 前端如何访问后端（集成 DBMS API 时沿用）

`web/src/lib/api.ts` 使用 `VITE_API_BASE_URL`（生产/直连）或开发时代理；所有 `fetch` 以 `API_PREFIX` 为前缀。新增例如 `POST /api/dbms/auth/login` 时，建议：

- 在 `api.ts` 增加类型安全的封装函数（与 `fetchRuntimeStatus`、`fetchWorkspaceRoots` 同模式）。
- 开发环境保持 **Vite 代理到 `uniflo serve`**，避免浏览器 CORS 与误打到 HTML。

### 2.5 实现状态（仓库已落地）

- **后端**：`uniflo/dbms/`（`pool`、`hasher`、`jwt_utils`、`auth` 中间件、`audit`、`routes/` 包、`chat_persist`、`plan_devices`、`migrate_runs_json`）、`create_app(..., runtime_config=...)` 条件注册路由与 asyncpg 池；`uniflo dbms-migrate` + `uniflo dbms-migrate-data` + 根目录 `alembic.ini` + `uniflo/dbms/migrations/versions/001_*`、`002_*`。
- **配置**：根 `Config.dbms`（`UNIFLO_DBMS__*` 环境变量，见 [ENV_DBMS.md](./ENV_DBMS.md)）；`GET /api/runtime/status` 额外返回 `dbms.chat_run_store`、`dbms.workspace_write_requires_admin`。
- **前端**：`Login`、`Register`、`SettingsAccount`、**存储设备**与**会话历史**页、`AuthContext`、`ProtectedRoute`；`VITE_DBMS_AUTH_SCOPE` 非空时覆盖服务端 `ui_auth_scope`；流式/非流式对话在存在 `sessionStorage.dbms_token` 时自动附带 `Authorization`（满足 `require_auth_for_chat`）；若 `chat_run_store` 为 `pg`/`both` 且已登录，则每次聊天完成会异步写入 `dbms_chat_sessions` / `dbms_chat_runs`（按 `user_id` + `external_session_key` 归并会话）。
- **账号与设备 API**：`GET/POST/PATCH/DELETE /api/dbms/devices`；`GET/POST /api/dbms/sessions`、`GET /api/dbms/sessions/{id}`、`GET /api/dbms/sessions/{id}/runs`；`GET /api/dbms/audit/operation-logs`、`GET /api/dbms/audit/resource-access-logs`（admin）。用户 CRUD 与 `001` 一致，并支持 `email` / `nickname` / `plan_tier`（见 `002` 迁移）。**自助注册**：`POST /api/dbms/auth/register`（`allow_public_registration=true`），可选 `email`、`nickname`。

---

## 3. DBMS 逻辑架构：五大组件映射

以下与你在 PG Admin 方案中的模块划分对齐，并映射到 **Uniflo 仓库中的落点**。

| DBMS 组件 | 含义 | PostgreSQL 子系统 | 与 Uniflo 现状 |
|-----------|------|-------------------|----------------|
| **数据字典 / 元数据** | 系统表、目录信息 | `sys_users`、`sys_login_logs` 及后续 `sys_roles` 等 | 部分由 JSON/文件承担；Admin 元数据迁 PG |
| **DDL** | 定义 schema | `CREATE TABLE IF NOT EXISTS ...`、迁移脚本（Alembic/sql 文件） | 可由独立迁移包或启动时 `init` 任务执行 |
| **DCL** | 登录、账号状态、改密、角色 | 校验密码、禁用账号、写审计 | 当前 HTTP API **无统一账号体系**；在此处引入 |
| **安全与完整性** | 密码存储、审计 | **bcrypt**（实现于 `uniflo/dbms/hasher.py`）；登录成功/失败写入 `sys_login_logs` | 与 `uniflo/security` 网络策略互补（不同层） |
| **存储管理** | 连接池、备份 | `psycopg2` / `asyncpg` + 连接配置 | 与 `json_store` 并行存在 |
| **事务** | ACID | `autocommit=False`、`commit`/`rollback` | Admin 写操作与审计同事务或相邻事务，避免半写 |

**说明**：实现已使用 bcrypt；生产环境仍须使用强密码、轮换 `JWT_SECRET`，并禁止在日志中输出明文密码。

---

## 4. PostgreSQL 逻辑模型（Admin 底座）

### 4.1 系统表（首版）

- **`sys_users`**：`user_id`（UUID）、`username`（唯一）、`password_hash`、`role`、`status`（`active` / 其他）、`last_login_at`、`last_login_ip`、`created_at`、`updated_at`。
- **`sys_login_logs`**：`log_id`、`username`、`login_status`（`success` / `failed`）、`fail_reason`、`ip_address`、`user_agent`、`login_time`。

### 4.2 初始化流程

1. DBA 创建数据库：`CREATE DATABASE uniflo_dbms;`（库名可配置）。
2. 应用启动或独立 CLI：`init_dbms_system()` 执行 DDL + 可选种子管理员（**仅开发环境**；生产用密钥轮转与强密码策略）。
3. 迁移策略：表结构变更走版本化 SQL 或 Alembic，避免仅靠 `CREATE IF NOT EXISTS` 长期演进。

### 4.3 与「事务模块」的落地方式

- **短事务**：单次登录验证 + 写审计日志可在同一连接内顺序执行；注意失败路径也要写审计（可先 `commit` 审计再返回 401）。
- **与 aiohttp**：可在 handler 内同步调用 `psycopg2`（简单）或引入线程池执行阻塞 PG；更优为 **`asyncpg` + 连接池**，避免阻塞事件循环。

---

## 5. 与 aiohttp Server 的集成设计

### 5.1 挂载位置

- **路径前缀**：已实现为 **`/api/dbms/*`**，与现有 `/api/runs` 等并列。
- **注册点**：`create_app` 在 `runtime_config.dbms.enabled` 时注册路由，共享 `_cors_allow_browser_middleware`；其后附加「可选聊天鉴权」与「DBMS Bearer 解析」中间件。

### 5.2 依赖与生命周期

- `app["dbms_pool"]` 或 `app["dbms_config"]`：在 `on_startup` 创建连接池，`on_cleanup` 关闭。
- 配置来源：环境变量（如 `UNIFLO_DBMS_PG_URL`）或 `config.json` 扩展段，**禁止**把生产密码写进仓库。

### 5.3 鉴权与 HTTP API（建议草案）

以下与现有 JSON 风格对齐（非 OpenAI 错误包装的部分可走统一 `{"ok":false,"error":{...}}` 或沿用 `web.Response` 的 `json_response`）。

| 方法 | 路径 | 说明 |
|------|------|------|
| `POST` | `/api/dbms/auth/login` | body: `username`,`password` → 返回会话 token（JWT 或 opaque server-side session） |
| `POST` | `/api/dbms/auth/logout` | 无状态 JWT：前端清 token 即可 |
| `POST` | `/api/dbms/auth/refresh` | 用有效 Bearer 换新 JWT |
| `POST` | `/api/dbms/users/change-password` | 已登录用户修改密码（`old_password` / `new_password`） |
| `GET` | `/api/dbms/audit/login-logs` | 分页查询（仅 admin） |

与示例 Python 中 `admin_login` / `change_password` / `record_login_log` **一一对应**；CLI 可保留为运维入口，HTTP 为 Web/自动化共用。

### 5.4 与现有 `/v1/chat/completions` 的关系

- **默认**：聊天接口可继续 **不强制** DBMS 登录（本地单用户工具场景）。
- **企业模式**：配置 `dbms.requireAuthForChat`（`UNIFLO_DBMS__REQUIRE_AUTH_FOR_CHAT`）为 `true` 时，中间件对 `POST /v1/chat/completions` 校验 `Authorization: Bearer ...`，未授权返回 401。前端在已登录 DBMS 时会自动附带 Bearer（见 `web/src/lib/api.ts` 中 `sessionDbmsAuthHeaders`）。

---

## 6. 与前端（Web）的集成设计

### 6.1 页面与状态

- **登录页**（可选）：若开启 DBMS 鉴权，首屏或设置页引导登录；token 存 `memory` + `httpOnly` Cookie（推荐）或短期存 `sessionStorage`（次优）。
- **设置 / 管理**：在 `web/src/pages/Settings*.tsx` 扩展「账号与安全」区块：展示最近登录、修改密码入口（调用 `/api/dbms/users/password`）。

### 6.2 客户端封装

在 `web/src/lib/api.ts` 增加：

- `dbmsLogin()`、`dbmsChangePassword()`、`fetchDbmsLoginLogs()`  
与现有 `fetchHealth`、`fetchRuns` 相同模式，统一处理 `API_PREFIX` 与非 JSON 回退错误文案（已存在 HTML 检测逻辑可复用）。

### 6.3 开发联调

- `npm run dev` + 代理到 `uniflo serve`（文档已说明端口默认 8900）；新增 `/api/dbms/*` 应自动走同一代理，无需前端改端口。

---

## 7. 数据流示意（Mermaid）

```mermaid
flowchart LR
  subgraph client [Web 前端]
    UI[Settings / Login]
  end
  subgraph serve [uniflo serve aiohttp]
    API[现有 /v1 /api/workspace /api/runs ...]
    DBMS_API[/api/dbms/*]
  end
  subgraph persist [持久化]
    PG[(PostgreSQL uniflo_dbms)]
    FS[workspace JSON JSONL]
  end
  UI --> API
  UI --> DBMS_API
  API --> FS
  DBMS_API --> PG
```

---

## 8. 配置项清单

完整表格、迁移命令与前端 `VITE_DBMS_AUTH_SCOPE` 说明见 **[ENV_DBMS.md](./ENV_DBMS.md)**。要点：嵌套环境变量使用双下划线，例如 `UNIFLO_DBMS__ENABLED`、`UNIFLO_DBMS__DATABASE_URL`。

与仓库根目录 `.env` 的惯例一致：本地密钥勿提交；CLI 已有从 dotenv 加载路径（见 `serve` / `dbms-migrate`）。

---

## 9. 风险与后续扩展

### 9.1 风险

- **阻塞 IO**：若用 `psycopg2` 同步查询，高并发下会阻塞 aiohttp 事件循环 → 优先 **asyncpg** 或线程池隔离。
- **密码学**：单轮 SHA-256 不足以抵抗离线暴力破解 → 生产改用标准密码哈希算法并限制登录速率。
- **审计与隐私**：日志含用户名与 IP，需符合留存策略与 GDPR/本地法规（脱敏、TTL）。

### 9.2 后续扩展（与你在「下一阶段」列表一致）

- DCL：角色表、权限表、资源级授权（与工作区 root 绑定）。
- DDL：受控「元数据迁移」API（仅维护账号，不暴露任意 SQL）。
- DML：若将 Runs/Trace 迁 PG，需定义与现有 `RunRecord` 对等的表结构与增量同步策略。
- 备份恢复：跟随 PG 运维手册（`pg_dump`、PITR）；应用层导出审计 CSV 可作为补充。

---

## 10. 验收清单

- [x] PG 可连，`uniflo dbms-migrate` 创建 `sys_users` / `sys_login_logs`（迁移 `001_dbms`）。
- [x] `POST /api/dbms/auth/login` 成功/失败写入 `sys_login_logs`（含 IP / UA）。
- [x] 前端 `api.ts`：`dbmsLogin` / `dbmsChangePassword` / `dbmsFetchLoginLogs`；设置页账号安全。
- [x] `uniflo serve` 在 `dbms.enabled` 时注册 `/api/dbms/*`；`npm run dev` 仍走同源代理。
- [x] `require_auth_for_chat` 开启且无 Bearer 时，`POST /v1/chat/completions` 返回 401。

---

## 11. 文档与代码对照索引

| 主题 | 文件 |
|------|------|
| 路由注册入口 | `uniflo/api/server.py` → `create_app` |
| DBMS 实现 | `uniflo/dbms/`、`alembic.ini`、`uniflo/cli/commands.py` → `dbms-migrate` |
| 启动与端口 | `uniflo/cli/commands.py` → `serve`；`uniflo/config/schema.py` → `ApiConfig` / `DbmsConfig` |
| 远程访问与工作区边界 | [REMOTE_ACCESS.md](./REMOTE_ACCESS.md) |
| 前端 API 封装 | `web/src/lib/api.ts` |
| 前端路由与鉴权 | `web/src/App.tsx`、`web/src/main.tsx`、`web/src/context/AuthContext.tsx` |
| JSON 原子写 | `uniflo/data/json_store.py` |
| Runs 持久化示例 | `uniflo/runs/service.py` → `RunStore` |

---

**结论摘要**：Uniflo-DBMS 以 **PostgreSQL 为系统目录与审计库**，通过 **`uniflo serve` 同源 REST**（`/api/dbms/*`）与 **Alembic 迁移**交付；前端提供 **`/login` 与 `/settings/account`**，并支持 **`off` / `settings` / `full` 三种 UI 鉴权范围**（见 [ENV_DBMS.md](./ENV_DBMS.md)）。与现有 **文件型 Runs/Trace** 并存，可按阶段再考虑迁移。
