# 流式 + 思考 / 执行进度：调试与验收

面向「与 DeepSeek / ChatGPT 类似」：**思考区 / 进度区 / 正文**三条通道随 SSE 增量更新，而非整段结束后一次性显示。

## 一、浏览器侧（DevTools）

1. 打开 Web 应用，**F12 → Network**。
2. 发一条流式对话，选中 **`POST .../v1/chat/completions`**。
3. 关注：
   - **Timing → Waiting (TTFB)**：从发起到首字节时间；若极长，多为代理缓冲或未建立 SSE。
   - **Response**：是否出现多条 **`data: {...}`**，且 JSON 中含：
     - `choices[0].delta.content`（正文片段）
     - `choices[0].delta.uniflo_thinking`（推理/思考，若模型提供）
     - `choices[0].delta.uniflo_progress`（工具、排队、校验等）
4. **直连 Uniflo serve**（默认 `:8900`）与 **经 accel-proxy**（如 `:8001`）各测一次；前者排除代理，后者验证检索前是否先有进度帧。

## 二、开发环境 Vite 代理与 SSE

`npm run dev` 时请求经 Vite 转发到 `VITE_API_PROXY_TARGET`。**node-http-proxy 可能缓冲流式响应**，表现为长时间 TTFB、首条 `data:` 很晚才到。仓库已在 [`web/vite.config.ts`](../web/vite.config.ts) 对 `/v1`、`/api` 在检测到 `text/event-stream` 时为**浏览器响应**补 `X-Accel-Buffering: no` 等头以减轻缓冲。

若仍慢，可在 `.env.development` 设 **`VITE_API_BASE_URL=http://127.0.0.1:8900`**（与 uniflo serve 同源需已开 CORS），让浏览器**直连后端**、绕过 Vite 代理。

## 三、命令行快速抽样（仓库脚本）

在项目根目录：

```bash
chmod +x scripts/verify_streaming_sse.sh
./scripts/verify_streaming_sse.sh
./scripts/verify_streaming_sse.sh http://127.0.0.1:8001
```

查看输出里的 **`time_starttransfer`**（首字节）以及前几行是否已有 `uniflo_progress` / `content`。

## 四、手工验收清单（发布前建议跑）

| 场景 | 预期 |
|------|------|
| 普通一句对话 | 正文在主气泡内**持续增长**，非结束时整块弹出 |
| 开启联网 / 工具 | 「处理进度」出现工具或检索相关文案；走 accel 时不应长时间零字节（先有进度 SSE） |
| 推理 / thinking 模型 | 「思考过程」有**流式累积**；正文可晚于思考出现，但不应只有最后一下 |
| 同 session 快速连发两条 | 第二条有**排队**类 `uniflo_progress`，非长时间仅「等待」 |
| 对比首条正文字段 | 同一密钥用官方 `stream:true` 与经 Uniflo 对比**首条含 `content` 的 data 帧**出现的大致延迟（量级即可） |

记录「首条带 `content` 的帧相对请求发送的时间」便于回归对比。

## 五、自动化测试

```bash
pytest tests/test_openai_compat_streaming.py tests/test_api_chat_streaming.py -v
```

- [`tests/test_openai_compat_streaming.py`](../tests/test_openai_compat_streaming.py)：mock `chat.completions.create` 异步流，覆盖字符串分段、list 形 `content`、reasoning+正文、仅 usage 帧。
- [`tests/test_api_chat_streaming.py`](../tests/test_api_chat_streaming.py)：mock `agent_loop.process_direct`（含 `on_stream_end` 结束流），断言完整 SSE 体含 progress / thinking / 正文与 `[DONE]`。

## 六、环境变量（逐项检查清单对应）

| 变量 | 作用 |
|------|------|
| `UNIFLO_STREAM_DEBUG=1` | 打印：`after_body_parse`、`first_sse_write`、`first_model_chunk` 相对请求开始的耗时（毫秒级） |
| `UNIFLO_API_STREAM_TOTAL_TIMEOUT_S` | 流式路径下**整轮** `process_direct` 的 `wait_for` 上限（秒）；未设置时取 `max(应用 request_timeout, 480)` |
| `UNIFLO_STREAM_TTFT_WARN_S` | 首段**正文** token 若超过该秒数打 **warning**（默认 30）；不中断流式 |
| `UNIFLO_LLM_TIMEOUT_S` | 单次上游 LLM 调用（见 `runner` / Provider），与 API 整轮超时独立 |
| `ACCEL_SEARCH_TIMEOUT_S` | accel-proxy 侧 SearXNG 超时（默认 5s 量级，见 accel 配置） |

**说明**：流式**不会**为「避免超时」而攒包；Provider 侧按 chunk 调用 `on_content_delta`。若仍「最后一下才出字」，查 Network TTFB、代理缓冲、或模型是否只给整块 delta。

## 七、常见问题定位

| 现象 | 方向 |
|------|------|
| TTFB 很长 | nginx / CDN / 代理缓冲；确认响应头含 `X-Accel-Buffering: no`、`Cache-Control: no-cache` |
| 有进度无正文流 | Provider `delta.content` 是否逐段发出；见 `openai_compat_provider.chat_stream` |
| 流结束仍空白又自动补全 | 前端 `chatCompletionNonStream` 兜底可能掩盖流式问题，调试时先看 Network 是否曾有 `delta.content` |
