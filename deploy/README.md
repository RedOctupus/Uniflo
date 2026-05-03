# 部署示例（公网 / TLS）

本目录为 **模板**，便于把 `uniflo serve` 以 **HTTPS** 暴露到互联网；具体账号、域名、隧道需在您本机与 Cloudflare / Tailscale 等控制台完成。

| 文件 | 用途 |
|------|------|
| [Caddyfile.example](./Caddyfile.example) | 自有域名 + 公网 IP：Caddy 监听 443，反代 `127.0.0.1:8900` |
| [cloudflared.example.yml](./cloudflared.example.yml) | Cloudflare Tunnel：`ingress` 指向本机 8900 |

完整步骤与取舍见：[docs/PUBLIC_INTERNET_ACCESS.md](../docs/PUBLIC_INTERNET_ACCESS.md)。
