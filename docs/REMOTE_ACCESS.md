# 远程访问 Mac 上的 Uniflo：工作区边界与加固

本文说明：**谁访问、文件在哪里、如何安全暴露服务**，并与 [ENV_DBMS.md](./ENV_DBMS.md) 中的账号鉴权配合使用。

**需要跨互联网（公网）访问时**，请另读专门指南：[PUBLIC_INTERNET_ACCESS.md](./PUBLIC_INTERNET_ACCESS.md)（Cloudflare Tunnel、Tailscale、Caddy + 域名等），本文仍以局域网与架构说明为主。

---

## 1. 核心事实：工作区永远在「跑 serve 的那台机器」

- `uniflo serve` 进程内的 **AgentLoop** 与 **`/api/workspace/*`** 只读写 **该进程所在主机** 上的路径（默认工作区类似 `~/.uniflo/workspace`，以及 `roots` 接口返回的 `media`、`data`、`home` 等，均在服务器磁盘上）。
- 访客用浏览器打开 **你 Mac 上的** Uniflo 时，界面里的「文件管理」与 Agent 的读文件、列目录、执行命令等工具，操作的都是 **你的 Mac**，**不是**访客自己电脑上的磁盘。

若需要 **每人操作自己电脑上的文件夹**，仅靠「所有人只连你这一台 serve」无法实现与当前架构完全等价的本机文件 + 同一套服务端 Agent；见下文 **方案 B / C**。

---

## 2. 方案 A：把你的 Mac 当「共享 Uniflo 服务器」（服务器盘）

适用：演示、小团队共用同一工作区与技能；接受「所有文件在 Mac 上」。

### 2.1 监听与启动

- 默认仅绑定本机回环（`127.0.0.1`），局域网其他机器无法直连。需对 **所有接口** 监听时使用 **`0.0.0.0`**（或 IPv6 的 `::`）。
- **环境变量**（与 [`uniflo/config/schema.py`](../uniflo/config/schema.py) 中 `ApiConfig` 对应，`model_config` 使用前缀 `UNIFLO_`、嵌套分隔符 `__`）：

```bash
export UNIFLO_API__HOST=0.0.0.0
export UNIFLO_API__PORT=8900
uniflo serve
```

或临时覆盖（CLI 优先于配置中的默认值时以 CLI 为准，以你本机 `uniflo serve --help` 为准）：

```bash
uniflo serve --host 0.0.0.0 --port 8900
```

- CLI 在 `host` 为 `0.0.0.0` / `::` 时会打印 **安全提示**：仅在可信边界、防火墙或反向代理后使用。

### 2.2 前端怎么给访客用

- **推荐**：`uniflo serve --build-web`（或已生成 `web/dist`），访客通过 **与 API 同源的 HTTPS 入口** 访问（例如 `https://uniflo.example.com/`），避免把 API Key 暴露在公网静态页配置中由你单方控制。
- **开发机分体**：访客机器若跑 Vite，需将 `VITE_API_BASE_URL`（或代理目标）指向 **可达的你 Mac 上的 API 基址**；当前服务端 CORS 对浏览器较宽松，生产仍建议 **同源 + TLS**。

### 2.3 方案 A 安全检查清单（公网 / 半公网前逐项确认）

| 项 | 建议 |
|----|------|
| 绑定地址 | 仅在需要被其他机器访问时使用 `0.0.0.0`；不需要时保持 `127.0.0.1`。 |
| macOS 防火墙 | 「系统设置 → 网络 → 防火墙」中按需放行；或仅允许 **Tailscale / 内网网段**。 |
| 公网暴露 | **不要**长期把家庭宽带 **公网 IP + 明文 HTTP** 直接打在 8900 上；优先 **Tailscale**、**Cloudflare Tunnel**、**WireGuard** 等，前面用 **Caddy / nginx** 做 **HTTPS 终止**。 |
| DBMS | 启用时：`UNIFLO_DBMS__JWT_SECRET` 使用长随机串；**改掉**迁移种子密码 `admin` / `admin123`；按需 `UNIFLO_DBMS__REQUIRE_AUTH_FOR_CHAT=true`、`UNIFLO_DBMS__UI_AUTH_SCOPE=full` 或 `settings`；公网勿开 `UNIFLO_DBMS__ALLOW_PUBLIC_REGISTRATION` 除非明确需要自助注册。详见 [ENV_DBMS.md](./ENV_DBMS.md)。 |
| 敏感 roots | `/api/workspace/roots` 中含 **`home`（服务器当前用户家目录）** 等；远程开放时评估是否需后续产品级「按角色隐藏 root」（当前仓库未默认按 IP 限制）。 |
| API Key / 模型费用 | 服务端 `.env` 中的各厂商 Key 对能连上该端口的客户端等效可见（通过代调用模型）；务必控制网络与鉴权。 |

### 2.4 可选：`config.json` 示例片段

在 `~/.uniflo/config.json`（或项目使用的配置文件）中与 `api` 段等价：

```json
{
  "api": {
    "host": "0.0.0.0",
    "port": 8900
  }
}
```

生产环境请与 **TLS 反向代理**、**DBMS**、**防火墙策略** 一并评审后再上线。

---

## 3. 方案 B（推荐）：访客要「本机文件」——每人本地跑 Uniflo，你的 Mac 当「中心能力」

适用：每人编辑自己电脑上的仓库；你的 Mac 提供 **模型网关 / 内网可达服务** 等。

- 每台访客在自己机器安装并运行 **`uniflo serve`（或等价本地 Agent）**，工作区与文件类工具 **只访问本机路径**。
- 你的 Mac 可承担：
  - **B1**：统一 **OpenAI 兼容上游**（例如仅转发到你内网中的模型或经审批的 Key）；访客本地配置将 **base_url** 指向你提供的 **受控网关**（须单独做鉴权、限流与滥用防护；具体环境变量名以各 Provider / `config` 为准）。
  - **B2**：全员 **Tailscale** 等 mesh VPN，访客本地 `serve` 仍只绑 `127.0.0.1`，通过隧道访问你 Mac 上的其他服务。

**产品选型结论（仓库文档层）**：在需要 **访客本机磁盘** 的场景，**默认推荐方案 B**；无需在 Uniflo 仓库内先实现「服务端 Agent 直读访客磁盘」。

---

## 4. 方案 C：浏览器只连你的 Mac，却要读访客本机盘

当前仓库**未**内置「远程页面直读访客本机磁盘」的浏览器桥；在需要访客本机磁盘的场景仍**默认推荐方案 B**。可选立项方向：

- **轻量 sidecar / Electron**：更强本地能力与离线；协议与分发单独规划。

---

## 5. 相关文档

| 文档 | 内容 |
|------|------|
| [ENV_DBMS.md](./ENV_DBMS.md) | DBMS 环境变量、JWT、`require_auth_for_chat`、`ui_auth_scope` |
| [UNIFLO_DBMS_DESIGN.md](./UNIFLO_DBMS_DESIGN.md) | DBMS 设计与路由索引 |
