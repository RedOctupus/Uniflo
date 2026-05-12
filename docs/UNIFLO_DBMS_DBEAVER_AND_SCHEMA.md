# `uniflo_dbms` 库：DBeaver 导航说明与表字段参考

本文说明在 **DBeaver**（或其它 PostgreSQL 客户端）中连接到存放 Uniflo DBMS 元数据的库时，界面里 **Databases**、**Administer**、**System info** 等节点**在 PostgreSQL 语义下分别是什么**，并逐表解释 **`public` 架构下由 Alembic 迁移创建的每张表、每个字段**的含义。库名默认写作 `uniflo_dbms`；实际以 `UNIFLO_DBMS__DATABASE_URL` 中的库名为准。

相关设计总览见 [UNIFLO_DBMS_DESIGN.md](./UNIFLO_DBMS_DESIGN.md)，环境变量见 [ENV_DBMS.md](./ENV_DBMS.md)。

---

## 1. DBeaver 里「连接 → 顶层节点」在说什么

以下描述针对 **PostgreSQL 连接**；DBeaver 小版本之间子节点名称可能略有差异，但大类一致。

### 1.1 Databases（数据库）

- **含义**：当前这台 **PostgreSQL 服务器实例** 上的**所有逻辑数据库**的列表。
- **与 Uniflo 的关系**：Uniflo DBMS 的配置项 `database_url` 指向其中**某一个**库（常见命名为 `uniflo_dbms`）。其它库（如安装自带的 `postgres`）是 PostgreSQL 默认库，**不是** Uniflo 业务表所在位置，除非你故意把 URL 指过去。
- **操作注意**：在 DBeaver 里展开 **`uniflo_dbms` → Schemas → public → Tables`** 才能看到下文中的应用表。连错库会以为「没有表」。

### 1.2 Administer（管理 / 运维）

- **含义**：DBeaver 把**实例级或库级的管理视图**归在这一类（不同版本可能叫 *Administer*、*Manage* 或分散在菜单 **Tools → Session Manager** 等）。
- **常见子能力**（名称因版本而异）：
  - **会话 / 锁**：谁连着库、是否阻塞；排查长事务、死锁。
  - **用户 / 角色（Login / Role）**：PostgreSQL 的**数据库登录角色**（`CREATE ROLE`），与 Uniflo 应用表里的 **`sys_users`（业务用户）不是同一概念**。
  - **备份 / 还原向导**：对接 `pg_dump` / `pg_restore` 等。
- **与 Uniflo 的关系**：这里看到的是 **PostgreSQL 服务器管理面**；Uniflo 的「管理员账号、登录审计」在应用表 **`sys_users` / `sys_login_logs`** 里维护。

### 1.3 System info（系统信息）

- **含义**：当前连接的 **PostgreSQL 版本、编码、时区、服务器地址、当前数据库**等摘要信息；有的版本在连接属性、Dashboard 或右键 **View system info** 中展示。
- **与 Uniflo 的关系**：用于确认「连的是哪台主机、哪个 PG 大版本、`DateTime` 是否带时区」等；**不**存放 Uniflo 业务数据。

### 1.4 其它常见节点（便于对照）

| 节点 | 含义 |
|------|------|
| **Schemas → public** | 默认迁移未指定 schema 时，表建在 **`public`**。 |
| **Tables / Views** | 业务表与视图；Uniflo DBMS 当前以 **表** 为主。 |
| **Sequences** | 若某列用序列（如 `SERIAL`），会在此出现；当前迁移里 **`BigInteger` 自增** 也会对应内部序列。 |
| **Extensions** | 已安装的 PG 扩展（如 `pgcrypto` 提供 `gen_random_uuid()`）；取决于库初始化。 |
| **alembic_version** | Alembic 迁移工具维护的**版本表**（一行记录当前 applied revision，如 `001_dbms` / `002_dbms`），**勿手改**。 |

---

## 2. 应用表总览（`public` 架构）

| 表名 | 用途摘要 |
|------|----------|
| **sys_users** | 业务用户账号（登录名、密码哈希、角色、状态、资料与套餐档位）。 |
| **sys_login_logs** | 登录成功/失败审计（IP、UA、时间）。 |
| **storage_devices** | 用户登记的「存储设备」元数据（类型、挂载路径、是否共享等）。 |
| **dbms_chat_sessions** | 聊天会话头（按用户 + 外部会话键归并）。 |
| **dbms_chat_runs** | 单次对话/补全落库摘要（预览文本、token、耗时、状态）。 |
| **dbms_operation_logs** | 关键业务操作审计（注册、管理员建用户、禁用用户等）。 |
| **dbms_resource_access_logs** | 对 `/api/dbms/*` 的抽样请求审计（路径、方法、结果）。 |
| **alembic_version** | Alembic 迁移版本（工具表）。 |

表之间的主要关系：

- `sys_users.user_id` ← `storage_devices.owner_user_id`
- `sys_users.user_id` ← `dbms_chat_sessions.user_id` ← `dbms_chat_runs.session_id` / `user_id`
- `sys_login_logs` 仅通过 **`username`** 与 `sys_users.username` 逻辑关联（无外键，便于失败登录也记日志）

---

## 3. 逐表字段说明

### 3.1 `sys_users`（系统用户 / 账号）

| 字段 | 类型（迁移定义） | 说明 |
|------|------------------|------|
| **user_id** | `UUID`，主键，默认 `gen_random_uuid()` | 用户稳定内部标识；JWT `sub` 等常对应该列。 |
| **username** | `VARCHAR(64)`，唯一，非空 | 登录名。 |
| **password_hash** | `VARCHAR(255)`，非空 | **bcrypt** 哈希后的密码，**不是**明文。 |
| **role** | `VARCHAR(32)`，默认 `admin` | 应用内角色；常见值 **`admin`**、**`user`**（管理员可创建用户等）。 |
| **status** | `VARCHAR(16)`，默认 `active` | 账号是否可用；常见 **`active`**、**`disabled`**。 |
| **last_login_at** | `TIMESTAMPTZ`，可空 | 最近一次**成功**登录时间（应用更新）。 |
| **last_login_ip** | `VARCHAR(45)`，可空 | 最近一次成功登录的客户端 IP（IPv4/IPv6 文本）。 |
| **created_at** | `TIMESTAMPTZ`，默认 `NOW()` | 行创建时间。 |
| **updated_at** | `TIMESTAMPTZ`，默认 `NOW()` | 行最后更新时间。 |
| **email** | `VARCHAR(255)`，可空，唯一索引（002） | 注册/资料用邮箱；**允许多个 NULL**（PG 唯一约束语义）。 |
| **nickname** | `VARCHAR(128)`，可空（002） | 显示昵称。 |
| **plan_tier** | `VARCHAR(16)`，默认 `free`，非空（002） | 套餐档位，与「允许登记的存储设备类型」相关；代码中约定 **`free` / `pro` / `max` / `ultra`**（`admin` 在设备类型上会按代码走放宽逻辑）。 |

### 3.2 `sys_login_logs`（登录审计）

| 字段 | 类型 | 说明 |
|------|------|------|
| **log_id** | `BIGSERIAL` / `BIGINT` 自增，主键 | 日志行号。 |
| **username** | `VARCHAR(64)`，非空 | 尝试登录的用户名（**失败**时也可能不存在于 `sys_users`）。 |
| **login_status** | `VARCHAR(16)`，非空 | **`success`** 或 **`failed`** 等（应用写入）。 |
| **fail_reason** | `VARCHAR(128)`，可空 | 失败原因短文本（如密码错误）；成功时常为空。 |
| **ip_address** | `VARCHAR(45)`，可空 | 客户端 IP。 |
| **user_agent** | `TEXT`，可空 | 浏览器或客户端 `User-Agent` 头。 |
| **login_time** | `TIMESTAMPTZ`，默认 `NOW()` | 事件发生时间。 |

索引：`username`、`login_time` 上各有 btree，便于按用户、时间筛选。

### 3.3 `storage_devices`（存储设备登记）

| 字段 | 类型 | 说明 |
|------|------|------|
| **device_id** | `UUID`，主键，默认 `gen_random_uuid()` | 设备记录 ID。 |
| **owner_user_id** | `UUID`，非空，外键 → `sys_users.user_id` | 归属用户；用户删除时 **CASCADE** 删除设备行。 |
| **device_type** | `VARCHAR(32)`，非空 | 设备类型，如 **`local`**、**`smb`**、**`nas`**、**`cloud`** 等；与 `plan_tier` / `role` 校验有关。 |
| **device_name** | `VARCHAR(128)`，非空 | 展示用名称。 |
| **mount_path** | `TEXT`，非空 | 挂载路径或等价描述（业务含义由前端/API 约定）。 |
| **is_shared** | `BOOLEAN`，默认 `false` | 是否共享类设备标记。 |
| **created_at** | `TIMESTAMPTZ`，默认 `NOW()` | 创建时间。 |
| **updated_at** | `TIMESTAMPTZ`，默认 `NOW()` | 最后更新时间。 |

索引：`owner_user_id`（`idx_storage_devices_owner`）。

### 3.4 `dbms_chat_sessions`（聊天会话头）

| 字段 | 类型 | 说明 |
|------|------|------|
| **session_id** | `UUID`，主键，默认 `gen_random_uuid()` | 会话内部 ID。 |
| **user_id** | `UUID`，非空，外键 → `sys_users.user_id` | 所属用户。 |
| **title** | `TEXT`，可空 | 会话标题；当前持久化逻辑可能为 **NULL**，由前端后续编辑或扩展。 |
| **model** | `VARCHAR(256)`，可空 | 最近使用的模型名（会话更新时可能刷新）。 |
| **external_session_key** | `VARCHAR(256)`，可空 | 前端/浏览器侧会话键，用于**同一用户多条连接合并到同一会话**；与 `user_id` 组合唯一（部分唯一索引：仅当 `external_session_key IS NOT NULL`）。 |
| **created_at** | `TIMESTAMPTZ`，默认 `NOW()` | 创建时间。 |
| **updated_at** | `TIMESTAMPTZ`，默认 `NOW()` | 最后活动时间。 |

### 3.5 `dbms_chat_runs`（单次对话/补全落库行）

| 字段 | 类型 | 说明 |
|------|------|------|
| **run_id** | `BIGSERIAL`，主键 | 单次运行行 ID。 |
| **session_id** | `UUID`，非空，外键 → `dbms_chat_sessions.session_id` | 所属会话；会话删除时 **CASCADE** 删运行记录。 |
| **user_id** | `UUID`，非空，外键 → `sys_users.user_id` | 冗余用户 ID，便于按用户查询。 |
| **request_preview** | `TEXT`，可空 | 请求正文**截断预览**（非完整消息历史）。 |
| **response_preview** | `TEXT`，可空 | 模型回复**截断预览**。 |
| **prompt_tokens** | `INTEGER`，默认 `0` | 提示 token 数（若上游未提供则可能为 0）。 |
| **completion_tokens** | `INTEGER`，默认 `0` | 生成 token 数。 |
| **duration_ms** | `INTEGER`，默认 `0` | 请求耗时（毫秒）。 |
| **status** | `VARCHAR(32)`，默认 `success` | 运行状态（如 **`success`** / 错误摘要等，由写入逻辑决定）。 |
| **source_run_id** | `VARCHAR(128)`，可空，唯一 | 与工作区 JSON Run 等的**幂等键**；`INSERT ... ON CONFLICT (source_run_id) DO NOTHING` 防重复导入。 |
| **created_at** | `TIMESTAMPTZ`，默认 `NOW()` | 写入时间。 |

### 3.6 `dbms_operation_logs`（业务操作审计）

| 字段 | 类型 | 说明 |
|------|------|------|
| **log_id** | `BIGSERIAL`，主键 | 行号。 |
| **user_id** | `UUID`，可空 | 操作者用户 ID（匿名注册等场景可为空）。 |
| **username** | `VARCHAR(64)`，可空 | 操作者登录名冗余。 |
| **operation** | `VARCHAR(64)`，非空 | 操作类型代码。当前代码中出现的值包括：**`public_register`**（自助注册）、**`admin_create_user`**、**`admin_patch_user_status`**（及未来扩展）。 |
| **target_type** | `VARCHAR(64)`，可空 | 对象类型，如 **`user`**。 |
| **target_id** | `VARCHAR(256)`，可空 | 对象标识，如被操作 **`username`**。 |
| **details** | `JSONB`，可空 | 附加结构化信息（如 `role`、`status`、`plan_tier`、`ip` 等）。 |
| **ip_address** | `VARCHAR(45)`，可空 | 操作来源 IP。 |
| **created_at** | `TIMESTAMPTZ`，默认 `NOW()` | 记录时间。 |

索引：`created_at`、`user_id`。

### 3.7 `dbms_resource_access_logs`（DBMS API 请求抽样审计）

在配置开启 **`audit_dbms_requests`** 且未因采样丢弃时，由后台队列写入。

| 字段 | 类型 | 说明 |
|------|------|------|
| **log_id** | `BIGSERIAL`，主键 | 行号。 |
| **user_id** | `UUID`，可空 | 已解析 JWT 的用户 ID。 |
| **username** | `VARCHAR(64)`，可空 | 用户名冗余。 |
| **resource_type** | `VARCHAR(64)`，非空 | 当前实现固定写入 **`dbms_api`**，表示「这是一条 DBMS HTTP API 访问记录」。 |
| **resource_path** | `TEXT`，非空 | 请求路径（截断到约 2048 字符量级，防过长）。 |
| **access_action** | `VARCHAR(16)`，非空 | **HTTP 方法**（如 `GET`、`POST`）截断写入。 |
| **access_result** | `VARCHAR(32)`，非空 | **`ok`**（HTTP 状态码小于 400）或 **`error`**。 |
| **ip_address** | `VARCHAR(45)`，可空 | 客户端 IP（尊重 `X-Forwarded-For` 首段时的实现）。 |
| **created_at** | `TIMESTAMPTZ`，默认 `NOW()` | 记录时间。 |

索引：`created_at`。

---

## 4. 与 DBeaver「系统对象」的区分（避免混淆）

| 你在 DBeaver 里看到的 | 实际是什么 |
|----------------------|------------|
| **Login / Role（登录角色）** | PostgreSQL 实例账号（连接字符串里的 `user`），由 DBA `CREATE ROLE` 管理。 |
| **`sys_users` 表** | Uniflo **应用层**用户，用于 Web 登录 JWT、会话归属等。 |
| **Database → uniflo_dbms** | 一个逻辑库；**表都在此库内**（默认 `public`）。 |
| **System info 里的 Version** | PostgreSQL 大版本；与 Uniflo Python 包版本无关。 |

---

## 5. 迁移版本与运维提示

- **001_dbms**：创建 `sys_users`、`sys_login_logs`，并插入开发用默认 `admin`（密码哈希见迁移文件注释；**生产务必改密**）。
- **002_dbms**：扩展 `sys_users` 三列；新建 `storage_devices`、`dbms_chat_sessions`、`dbms_chat_runs`、`dbms_operation_logs`、`dbms_resource_access_logs`。

查看当前 applied revision：

```sql
SELECT * FROM alembic_version;
```

应用侧迁移命令：`uniflo dbms-migrate`（详见 [ENV_DBMS.md](./ENV_DBMS.md)）。

---

**文档维护**：若迁移 `003_*` 增加表或列，请在本文件追加小节并对照 `uniflo/dbms/migrations/versions/` 更新。
