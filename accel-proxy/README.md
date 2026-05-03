# Uniflo Accel Proxy

独立 **反向代理 + 内存 TTL 缓存** 层：浏览器或前端把 API 基址指到本服务（默认 `http://127.0.0.1:8001`），由本服务转发到正在运行的 `uniflo serve`（默认 `http://127.0.0.1:8900`）。

**重要**：Uniflo 的对话入口是 **`POST /v1/chat/completions`**（OpenAI 兼容），不是 `POST /api/chat`。本代理按路径透传整个上游，包括 `/v1/*`、`/api/*`、`/health` 等，避免只代理聊天导致 Storage、Integrations 等页面断裂。

## 能力与边界

| 能力 | 说明 |
|------|------|
| 透传 | 方法、路径、Query、Body（含 multipart）、多数 Header |
| SSE | `text/event-stream` 分块透传，不做整包缓冲 |
| 缓存 | 仅 **`POST /v1/chat/completions`**、`Content-Type: application/json`、**非流式**（`stream` 不为 true）；Key 含 **`session_id`** 与规范化 JSON（**注入前**的原始 body，与 SearXNG 命中无关） |
| 联网搜索注入 | 规则判断需联网时，在转发前向 `messages` 注入 **SearXNG** 摘要系统消息；**不**改 Uniflo 业务代码。请求体里 `enable_web_search: false` 时跳过 |
| 超时 | 连接超时与读超时可配置；流式与非流式分离；聊天读超时可配置为 **200 + 合成 completion**（见 `ACCEL_CHAT_TIMEOUT_RETURNS_200`） |
| 504/502 | 默认聊天超时不返回 504；上游不可达时若存在缓存可返回 **STALE-FALLBACK** |
| CSV 后台 | 可选：从助手回复中的 Markdown 表格生成 CSV，下载 **`GET /accel/downloads/{id}`**（与 Uniflo 主界面未自动串联，需手动打开链接） |

**做不到（在不改 Uniflo 的前提下）**：在中间层把「第三方天气接口」与「大模型」并行拆分——那部分仍在 Uniflo Agent 内部执行。本层只做 HTTP 级缓存与超时控制。

### 检索注入与下游首段 SSE（架构约束）

开启 **`ACCEL_ENABLE_WEBSEARCH_INJECTION`** 时，代理需要在 **SearXNG 返回并把摘要写入同一条请求的 `messages`** 之后，才会向 Uniflo 发起上游转发。因此在这段窗口内 **不会产生来自模型的 SSE token**；这与「先搜完再连模型」的单次转发顺序一致，并非可在不改协议的情况下与上游并行「边搜边出字」。

**流式（`stream:true`）**：代理在 `await` 检索与转发上游之前，会先建立 `text/event-stream` 并下发一条 OpenAI 形 `uniflo_progress`，避免浏览器在 SearXNG 阶段长时间零字节；模型 token 仍仅在注入完成且上游开始 SSE 后才到达。

若希望尽早看到对话管线内的活动反馈，通常需在 **Uniflo 侧** 统一输出（例如会话锁排队、`uniflo_progress`、心跳、工具轮进度）。产品可选路径包括：**关闭注入**并依赖 Uniflo **`web_search` 工具**（检索发生在工具轮，自然有工具进度）；或在 Uniflo 内做首轮前检索与同一 SSE（改动较大）。请勿将「代理层注入」与「模型 token 已提前流动」同时当作默认承诺。

## 安装与启动

```bash
cd accel-proxy
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app:app --host 127.0.0.1 --port 8001
```

确保 **`uniflo serve`** 已在 `ACCEL_UPSTREAM_BASE_URL` 指向的地址运行。

## 接入 Uniflo Web

开发默认 **Vite 直连** `uniflo serve`（8900）。若要经本加速层，在仓库根 `.env.development` 设 `VITE_API_PROXY_TARGET=http://127.0.0.1:8001` 并重启 `npm run dev`。

启动顺序：`uniflo serve` → `uvicorn app:app --port 8001`（accel-proxy）→ `npm run dev`。或 `web/` 下 `npm run dev:with-accel` 一键起三层。

生产构建若静态资源与 API 不同源，可设置：

```bash
VITE_API_BASE_URL=http://127.0.0.1:8001
```

## 环境变量

| 变量 | 默认 | 说明 |
|------|------|------|
| `ACCEL_UPSTREAM_BASE_URL` | `http://127.0.0.1:8900` | 上游 Uniflo serve 根地址 |
| `ACCEL_LISTEN_HOST` | `127.0.0.1` | 仅启动命令可覆盖；一般用 uvicorn `--host` |
| `ACCEL_LISTEN_PORT` | `8001` | 文档用；实际以 uvicorn `--port` 为准 |
| `ACCEL_CACHE_TTL_SECONDS` | `600` | 响应缓存 TTL（秒），`0` 关闭 |
| `ACCEL_CACHE_MAX_ENTRIES` | `256` | 最大缓存条数 |
| `ACCEL_ENABLE_RESPONSE_CACHE` | `true` | 总开关 |
| `ACCEL_ENABLE_MULTIPART_CACHE` | `false` | multipart 对话默认不缓存（防 OOM） |
| `ACCEL_CACHE_STREAMING_COMPLETIONS` | `false` | 流式结束后聚合缓存（当前未实现聚合，保持 false） |
| `ACCEL_CONNECT_TIMEOUT_S` | `5` | 连接上游超时 |
| `ACCEL_SOCK_READ_NON_STREAM_S` | `30` | 非流式读超时 |
| `ACCEL_SOCK_READ_STREAM_S` | `300` | SSE 读超时 |
| `ACCEL_CORS_ORIGINS` | `*` | 逗号分隔来源；浏览器直连跨域时用 |
| `ACCEL_ENABLE_CSV_EXPORT` | `true` | 后台表格→CSV |
| `ACCEL_TEMP_FILES_DIR` | `./_accel_temp`（相对 accel-proxy 目录） | CSV 等临时文件 |
| `ACCEL_MAX_BODY_BYTES` | `104857600`（100MB） | 拒绝超大请求体，防止 OOM |
| `ACCEL_MAX_DOWNLOAD_ENTRIES` | `512` | 后台 CSV 下载登记条数上限，超出时删最旧条目与文件 |
| `ACCEL_SEARXNG_URL` | `http://127.0.0.1:8080/search` | SearXNG JSON 搜索端点（`?q=&format=json` 由客户端参数拼接） |
| `ACCEL_SEARCH_TIMEOUT_S` | `5` | 单次 SearXNG 请求总超时（秒） |
| `ACCEL_SEARCH_RESULT_NUM` | `6` | 取前 N 条结果写进参考资料 |
| `ACCEL_WEBSEARCH_RESULT_CACHE_TTL_S` | `600` | 仅**搜索结果**内存缓存 TTL；`0` 关闭 |
| `ACCEL_WEBSEARCH_RESULT_CACHE_MAX_ENTRIES` | `256` | 搜索结果缓存条数上限 |
| `ACCEL_ENABLE_WEBSEARCH_INJECTION` | `true` | 总开关；关闭后行为与旧版纯反代一致 |
| `ACCEL_STRIP_MESSAGE_TIME_JSON` | `true` | 对**非流式 JSON** 响应中 assistant 文本去掉 `[Message Time: …]`，并在代理进程 **stdout** 打一行提示 |
| `ACCEL_CHAT_TIMEOUT_RETURNS_200` | `true` | `POST /v1/chat/completions` 读超时返回 **200** + OpenAI 形 JSON，避免 504（设 `false` 可恢复 504） |

## SearXNG 本地部署（推荐 `127.0.0.1:8080`）

本代理只通过 **HTTP JSON** 调 SearXNG，不自行爬页。请在本机固定端口起实例，与 `ACCEL_SEARXNG_URL` 一致。

**一键 Docker（示例）**：

```bash
docker run -d --name searxng -p 127.0.0.1:8080:8080 \
  -e "BASE_URL=http://127.0.0.1:8080/" \
  searxng/searxng:latest
```

首次使用请在容器/数据卷中的 `settings.yml` 里按需启用引擎（如 **bing**、**baidu**、**sogou**；键名以所用镜像文档为准），保存后重启容器。

**验证**：

```bash
curl -sS 'http://127.0.0.1:8080/search?q=hello&format=json' | head -c 400
```

应返回含 `results` 数组的 JSON。随后启动 `accel-proxy`，`GET /accel/health` 中 `searxng_url` 应指向你的端点。

### 可靠性说明

- **TTL 缓存过期**：按全部条目扫描过期时间（不依赖插入顺序误判），避免「应过期却仍命中」。
- **`POST /v1/chat/completions`**：一律使用**长读超时**（`ACCEL_SOCK_READ_STREAM_S`），避免上游返回 SSE 而客户端未带 `stream:true` 时被短超时切断。
- **连接池**：`aiohttp.TCPConnector` 限制并发与 DNS 缓存，减轻上游压力。
- **下载 ID**：仅允许 16 位十六进制，防止路径注入。
- **读体失败**：`resp.read()` 若中途断连，返回结构化 502 并尝试缓存兜底（与连接阶段一致）。
- **ClientSession**：`asyncio.Lock` 保护创建/关闭，避免并发下重复建连；关闭旧会话后再建新会话，减少连接器泄漏。
- **下载路径**：CSV 文件解析为绝对路径后校验必须位于 `ACCEL_TEMP_FILES_DIR` 之下，否则 403。

## 自带端点

- `GET /accel/health` — 代理自身健康与缓存开关说明  
- `GET /accel/downloads/{file_id}` — 可选 CSV 下载  

## 开发备注

- 临时目录默认 `accel-proxy/_accel_temp/`，可加入 `.gitignore`。  
- 生产环境请评估是否在代理前再加一层 TLS 或鉴权。  
