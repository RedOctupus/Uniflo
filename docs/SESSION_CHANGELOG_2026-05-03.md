# 代码变更摘要（2026-05-03，推送分支 `dev0.0.3_yuxi`）

本文档随本次推送一并提交，用于汇总本日（及当前工作区相对原 `dev0.0.4` 基线）的主要代码与文档变更，便于评审与发布说明。

---

## 1. DBMS（PostgreSQL 元数据与账号子系统）

- **新增包** `uniflo/dbms/`：连接池、bcrypt 哈希、JWT、登录审计、聊天落库、设备套餐、异步审计队列等。
- **Alembic**：根目录 `alembic.ini`；迁移 `001_dbms`（`sys_users`、`sys_login_logs`）、`002_dbms`（用户资料列、`storage_devices`、`dbms_chat_sessions` / `dbms_chat_runs`、操作与资源访问审计表）。
- **HTTP**：`create_app` 在配置开启时注册 `/api/dbms/*`（认证、用户、设备、会话、Run、审计）；可选聊天鉴权、工作区写保护（admin）、DBMS 请求抽样审计。
- **CLI**：`uniflo dbms-migrate`、`uniflo dbms-migrate-data` 等与 `uniflo/cli/commands.py` 集成。
- **配置**：`Config.dbms`、`uniflo/config/loader.py` 中 `UNIFLO_DBMS__*` 合并策略（含字符串字段勿误解析为布尔等修复思路）。

---

## 2. 前端（Web）

- **鉴权与账号**：`Login`、`Register`、`AuthContext`、`ProtectedRoute`、`SettingsAccount`；`TopBar` 退出登录；`VITE_DBMS_AUTH_SCOPE` / `dbmsUiScope` 与运行时 `ui_auth_scope` 联动。
- **DBMS 相关页面**：存储设备、会话列表与详情等；`api.ts` 增加 DBMS 与流式请求头（Bearer）等封装。
- **路由**：`App.tsx`、`main.tsx` 等调整；**已移除**实验性「本机存储 / client-bridge」页、侧栏入口与后端 `/api/client-bridge/*`（若基线中曾包含则本分支为删除态）。
- **开发体验**：`vite.config.ts` 代理与 WebSocket、`web/package.json` 的 `dev:all` / `dev:with-accel`；`.env.development` 默认代理 `8900`。

---

## 3. 文档与部署示例

- `docs/UNIFLO_DBMS_DESIGN.md`、`docs/ENV_DBMS.md`：设计与环境变量说明。
- `docs/REMOTE_ACCESS.md`、`docs/PUBLIC_INTERNET_ACCESS.md`：远程与公网访问（已去掉已删除的「本机存储」实验段落的描述）。
- `docs/UNIFLO_DBMS_DBEAVER_AND_SCHEMA.md`：DBeaver 导航说明与 `uniflo_dbms` 库表字段参考。
- `docs/STREAMING_DEBUG.md`、`scripts/verify_streaming_sse.sh`：流式调试与脚本。
- `deploy/`：Caddy、Cloudflare Tunnel 等示例索引与配置片段。

---

## 4. 其它后端与工具

- **Provider / Agent**：多 provider 与 `runner`、`loop`、`hook`、`registry` 等调整（流式、工具消息等，以实际 diff 为准）。
- **工具与中间件**：`fancy_markdown`、`fancy_store`、`url_safe` 等工具模块及对应测试。
- **accel-proxy/**：可选 API 加速/缓存反向代理层（独立 Python 服务说明与配置）。
- **测试**：`tests/test_dbms_unit.py`、`test_fancy_markdown.py`、流式相关测试等。
- **依赖**：`pyproject.toml` 等声明更新。

---

## 5. 明确未纳入版本库的内容

- 根目录 **`.env`**（及匹配 `.gitignore` 的本地密钥文件）**不提交**；请各环境自行配置 `UNIFLO_DBMS__DATABASE_URL` 等变量。

---

## 6. 分支说明

- 分支名：**`dev0.0.3_yuxi`**。  
- 推送远程：**`https://github.com/OpenUniflo/Uniflo.git`**。  
- 当前本地基线标签为 **`dev0.0.4`**，本分支包含其上的全部工作区变更（含未在旧远程出现的文件）。

若需压缩为对外 Release Note，可从本节与各 `docs/*.md` 摘取条目即可。
