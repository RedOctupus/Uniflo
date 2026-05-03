# 通过互联网访问 Uniflo（公网部署指南）

目标：让 **局域网以外** 的用户也能用浏览器访问你 Mac 上的 `uniflo serve`，并尽量满足 **HTTPS**（保护 Cookie、会话与上游密钥传输）。

请先阅读 [REMOTE_ACCESS.md](./REMOTE_ACCESS.md) 中的「工作区在服务器」边界与 DBMS 说明；本文侧重 **公网入口与 TLS**。

---

## 0. 前置条件（在 Mac 上）

1. **`uniflo serve` 已可本地访问**  
   - 建议 **`uniflo serve --build-web`**，使 8900 上自带 `web/dist`，公网用户只需一个域名。  
2. **监听**  
   - 若隧道/反代进程与 **本机同一台 Mac**，serve 可只绑 **`127.0.0.1:8900`**（隧道连到本机回环，攻击面更小）。  
   - 若需 **直连公网 IP 打 8900**，才需要 **`0.0.0.0:8900`**，**强烈不推荐**长期裸奔，务必前面有防火墙 + TLS。  
3. **DBMS 与密钥**（公网必做）  
   - 改默认 `admin` 密码；`UNIFLO_DBMS__JWT_SECRET` 用长随机串；按需 `UNIFLO_DBMS__REQUIRE_AUTH_FOR_CHAT=true`、`UNIFLO_DBMS__UI_AUTH_SCOPE=full`；勿随意开启 `UNIFLO_DBMS__ALLOW_PUBLIC_REGISTRATION`。详见 [ENV_DBMS.md](./ENV_DBMS.md)。

---

## 1. 推荐路径 A：Cloudflare Tunnel（无公网 IP、不开家庭路由器端口）

适合：家庭宽带 **无固定公网 IP** 或 **运营商 CGNAT**。

### 1.1 思路

在 Mac 安装 **`cloudflared`**，登录 Cloudflare 账号，把 **`https://你的子域名.cfargotunnel.com` 或自有域名** 的流量 **隧道** 到本机 **`http://127.0.0.1:8900`**。用户全程 **HTTPS** 访问，**不必**在路由器上做端口映射。

### 1.2 概要步骤（以官方文档为准，此处为摘要）

1. 注册 [Cloudflare](https://www.cloudflare.com/)，添加站点或使用 **Zero Trust / Tunnel** 提供的试用域名（以 Cloudflare 当前产品为准）。  
2. 在 Mac 安装 `cloudflared`（Homebrew：`brew install cloudflared`）。  
3. 按 Cloudflare 控制台向导创建 Tunnel，将 **Public Hostname** 的 **Service** 设为 **`http://127.0.0.1:8900`**。  
4. 启动隧道服务（可配置为 **launchd** 开机自启）。  
5. 用户浏览器访问：`https://你的域名/` 等。

### 1.3 与本仓库示例

见 [deploy/cloudflared.example.yml](../deploy/cloudflared.example.yml)（**Ingress 示例**，创建隧道后由控制台生成的 `config.yml` 为准）。

---

## 2. 推荐路径 B：Tailscale + Serve / Funnel

适合：团队或小范围用户，接受 **安装 Tailscale 客户端**。

- **Tailscale**：设备组成虚拟内网，可 **不暴露到整个公网** 即可跨互联网访问（ACL 可控）。  
- **Tailscale Serve / Funnel**（视套餐与策略）：可在 Tailscale 上提供 **HTTPS** 入口，把流量转到本机 `8900`。  
- 官方文档：<https://tailscale.com/kb/>（搜索 *Serve*、*Funnel*、*HTTPS*）。

---

## 3. 路径 C：自有域名 + 公网 IP + Caddy / nginx（TLS 终止）

适合：你有 **固定公网 IP** 或 **动态 DNS**，且愿意维护证书与防火墙。

1. 域名 **A 记录** 指向公网 IP。  
2. 路由器 **端口转发**：外网 **443 → Mac 上 Caddy 的 443**（**不要**直接把 8900 暴露到公网，除非前面再无代理）。  
3. Mac 上 **Caddy** 监听 443，**反向代理**到 `127.0.0.1:8900`，自动 **Let’s Encrypt**（或你提供的证书）。  
4. 用户访问：`https://你的域名/`。

示例配置：[deploy/Caddyfile.example](../deploy/Caddyfile.example)。

---

## 4. 不建议的做法

- **长期** `http://公网IP:8900` **无 TLS、无鉴权** 直连：密钥与会话极易泄露。  
- 把 **PostgreSQL**、**Redis** 等管理端口一并映射到公网。

---

## 5. 验收清单（公网前）

- [ ] 浏览器访问 `https://你的入口/` 与 `/health` 正常。  
- [ ] DBMS：强密码、强 `JWT_SECRET`、按需强制登录与聊天鉴权。  
- [ ] `.env` / 配置中的 **各厂商 API Key** 仅存在于服务器，且访问入口已收敛到可信用户。  
- [ ] 隧道或反代进程 **开机自启**（避免 Mac 重启后断服）。

---

## 6. 相关文件

| 文件 | 说明 |
|------|------|
| [REMOTE_ACCESS.md](./REMOTE_ACCESS.md) | 局域网、工作区边界 |
| [ENV_DBMS.md](./ENV_DBMS.md) | DBMS 环境变量 |
| [deploy/Caddyfile.example](../deploy/Caddyfile.example) | Caddy 反向代理 + HTTPS 示例 |
| [deploy/cloudflared.example.yml](../deploy/cloudflared.example.yml) | Cloudflare Tunnel Ingress 示例 |
| [deploy/README.md](../deploy/README.md) | 部署示例索引 |

**说明**：域名注册、Cloudflare / Tailscale 账号、证书签发与路由器操作 **需在您本机与对应网站完成**，仓库内无法代你执行这些外部步骤；按本文与示例配置即可对齐业界常见做法。
