# DBMS 环境变量与配置

## 服务端（`uniflo serve` / `config.json`）

配置嵌套在根配置的 `dbms` 段（JSON 中为 camelCase，如 `uiAuthScope`），也可用 **pydantic-settings** 环境变量覆盖：

| 环境变量 | 说明 |
|----------|------|
| `UNIFLO_DBMS__ENABLED` | `true` / `false`，是否启用 PostgreSQL DBMS 路由与连接池 |
| `UNIFLO_DBMS__DATABASE_URL` | 异步连接串，如 `postgresql://user:pass@127.0.0.1:5432/uniflo_dbms`（运行时使用 asyncpg） |
| `UNIFLO_DBMS__REQUIRE_AUTH_FOR_CHAT` | 为 `true` 时，`POST /v1/chat/completions` 需携带 `Authorization: Bearer <JWT>` |
| `UNIFLO_DBMS__JWT_SECRET` | HS256 密钥，生产须为**足够长**随机串 |
| `UNIFLO_DBMS__TOKEN_EXPIRE_SECONDS` | JWT 有效期（秒），默认 86400 |
| `UNIFLO_DBMS__UI_AUTH_SCOPE` | `off`：仅设置页自愿登录；`settings`：`/settings/account` 需登录；`full`：除 `/login` 外整站需登录 |
| `UNIFLO_DBMS__ALLOW_PUBLIC_REGISTRATION` | `true` 时允许未登录调用 `POST /api/dbms/auth/register` 自助注册（角色固定 `user`）；**默认 false** |
| `UNIFLO_DBMS__CHAT_RUN_STORE` | `json`（默认，仅文件 RunStore）、`pg`（仅 PG `dbms_chat_*`）、`both`（双写）；需已登录 DBMS 且请求带 Bearer 才会写入 PG |
| `UNIFLO_DBMS__WORKSPACE_WRITE_REQUIRES_ADMIN` | `true` 时 `POST/PUT/PATCH/DELETE /api/workspace/*` 需 **admin** JWT |
| `UNIFLO_DBMS__AUDIT_DBMS_REQUESTS` | `true` 时对 `/api/dbms/*` 做采样审计（写入 `dbms_resource_access_logs`；进程内队列，非高可靠） |
| `UNIFLO_DBMS__AUDIT_DBMS_SAMPLE_RATE` | `0.0`–`1.0`，与上一项配合，默认 `1.0`（全量采样） |

依赖：`pip install 'uniflo[dbms]'`（asyncpg、bcrypt、PyJWT、SQLAlchemy、Alembic、psycopg2-binary）。

**与 `config.json` 的关系**：若存在 `~/.uniflo/config.json`（或 `--config` 指定文件），其中的 `dbms` 段会先载入；随后 **凡在环境里出现的 `UNIFLO_DBMS__*` 都会覆盖同名 DBMS 配置**（便于 `.env` 开关自助注册等，而无需改 JSON）。未出现在环境变量中的字段仍来自配置文件。

## 迁移

```bash
# 可选：将 DSN 写入环境或 ~/.uniflo/config.json 的 dbms.databaseUrl
export UNIFLO_DBMS__DATABASE_URL=postgresql://user:pass@127.0.0.1:5432/uniflo_dbms
uniflo dbms-migrate --revision head
```

迁移 `002_dbms` 会扩展 `sys_users`（`email`、`nickname`、`plan_tier`）并创建 `storage_devices`、`dbms_chat_sessions`、`dbms_chat_runs`、`dbms_operation_logs`、`dbms_resource_access_logs`。

## 将 `runs.json` 导入 PG（可选）

在已迁移 schema 且存在目标用户的前提下：

```bash
uniflo dbms-migrate-data --username admin --workspace ~/.uniflo/workspace --dry-run
uniflo dbms-migrate-data --username admin --workspace ~/.uniflo/workspace
```

Alembic 使用 **同步** `postgresql+psycopg2://` 连接；若仅提供 `postgresql://`，`uniflo/dbms/migrations/env.py` 会替换为 `postgresql+psycopg2://`。

## 开发种子账号

迁移 `001_dbms` 会插入用户 `admin`（若不存在），密码为 **`admin123`**（bcrypt）。**生产环境请立即改密**并轮换 `JWT_SECRET`。

## 前端（Vite）

| 变量 | 说明 |
|------|------|
| `VITE_DBMS_AUTH_SCOPE` | 非空时**覆盖** `/api/runtime/status` 返回的 `dbms.ui_auth_scope`，取值 `off` \| `settings` \| `full` |

优先级：**Vite 环境变量非空则优先**，否则使用服务端 `dbms.uiAuthScope`。

详见仓库根目录示例：[web/.env.example](../web/.env.example)。

## 远程暴露与「工作区在哪台机器」

将 `uniflo serve` 绑定到 `0.0.0.0` 或经隧道对外提供时，**DBMS 与聊天鉴权**须按上表收紧（`JWT_SECRET`、改默认密码、`require_auth_for_chat`、`ui_auth_scope` 等）。

**重要**：`/api/workspace` 与 Agent 文件工具始终操作 **运行 serve 的主机** 上的路径；访客若需操作 **自己电脑** 上的目录，见 [REMOTE_ACCESS.md](./REMOTE_ACCESS.md) 中的方案 B / C。
