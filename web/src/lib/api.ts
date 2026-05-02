/** 与 `uniflo serve` 默认端口一致。
 * 开发：`npm run dev` 时由 Vite 代理到 `VITE_API_PROXY_TARGET`（默认直连 :8900）。
 * 生产/直连：设置 `VITE_API_BASE_URL` 指向后端（需 CORS）。
 */
function normalizeApiBase(): string {
  const raw = import.meta.env.VITE_API_BASE_URL;
  if (typeof raw !== "string") return "";
  const t = raw.trim();
  if (!t) return "";
  return t.replace(/\/$/, "");
}

const API_PREFIX = normalizeApiBase();

export type ChatMessage = { role: "user" | "assistant"; content: string; html?: string };

/** Assistant reply from non-stream chat (Markdown + optional server-rendered HTML). */
export type ChatAssistantPayload = { content: string; html?: string };

/** 与后端 `enable_web_search` / `enable_workspace_search` 对应；缺省由服务端视为开启 */
export type ChatSearchOptions = {
  enableWebSearch?: boolean;
  enableWorkspaceSearch?: boolean;
};

export type HealthInfo = {
  status: string;
  model?: string;
  workspace?: string | null;
};

/** GET /health — 后端存活时返回 status、model、workspace 路径 */
export async function fetchHealth(): Promise<HealthInfo | null> {
  try {
    const r = await fetch(`${API_PREFIX}/health`, { method: "GET" });
    if (!r.ok) return null;
    return (await r.json()) as HealthInfo;
  } catch {
    return null;
  }
}

/**
 * 解析当前可用模型 id：优先读 /health（与 liveness 一致，经代理时更稳），再回退 /v1/models。
 */
export async function fetchModelId(): Promise<string> {
  const fromHealth = await fetchHealth();
  const hm = fromHealth?.model;
  if (typeof hm === "string" && hm.trim().length > 0) {
    return hm.trim();
  }

  let r: Response;
  try {
    r = await fetch(`${API_PREFIX}/v1/models`);
  } catch (e) {
    const err = e instanceof Error ? e.message : String(e);
    throw new Error(`无法连接 API（${err}）。请确认已运行 uniflo serve，开发时另开终端执行 npm run dev。`);
  }
  if (!r.ok) {
    throw new Error(`models: HTTP ${r.status}`);
  }
  let j: { data?: { id: string }[] };
  try {
    j = (await r.json()) as { data?: { id: string }[] };
  } catch {
    throw new Error("/v1/models 返回非 JSON，请确认代理指向 uniflo serve");
  }
  const id = j.data?.[0]?.id;
  if (!id) throw new Error("No model in /v1/models");
  return id;
}

export async function chatCompletionNonStream(
  model: string,
  userText: string,
  sessionId?: string,
  opts?: { timeoutMs?: number; fancyHtml?: boolean } & ChatSearchOptions,
): Promise<ChatAssistantPayload> {
  /** 与 uniflo serve 默认 request_timeout（默认 480s / 8min）+ 余量对齐；过短易触发 AbortSignal 误判 */
  const timeoutMs = opts?.timeoutMs ?? 520_000;
  const body: Record<string, unknown> = {
    model,
    stream: false,
    messages: [{ role: "user", content: userText }],
  };
  if (sessionId) body.session_id = sessionId;
  if (opts?.fancyHtml) body.uniflo_render = "fancy_html";
  if (opts?.enableWebSearch !== undefined) body.enable_web_search = opts.enableWebSearch;
  if (opts?.enableWorkspaceSearch !== undefined) body.enable_workspace_search = opts.enableWorkspaceSearch;
  const r = await fetch(`${API_PREFIX}/v1/chat/completions`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal: timeoutMs > 0 ? AbortSignal.timeout(timeoutMs) : undefined,
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  const j = (await r.json()) as {
    choices?: { message?: { content?: string; uniflo_html?: string } }[];
  };
  const msg = j.choices?.[0]?.message;
  const content = msg?.content ?? "";
  const html = typeof msg?.uniflo_html === "string" ? msg.uniflo_html : undefined;
  return { content, html };
}

/** 将完整 Markdown 交给后端渲染为安全 HTML（供流式结束或多轮展示）。 */
export async function renderMarkdownToHtml(markdown: string): Promise<string | null> {
  try {
    const r = await fetch(`${API_PREFIX}/api/render/markdown`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ markdown }),
    });
    if (!r.ok) return null;
    const j = (await r.json()) as { html?: string };
    return typeof j.html === "string" ? j.html : null;
  } catch {
    return null;
  }
}

/** 根据对话摘录生成会话标题；不传 session_id，避免与主对话会话链混淆 */
export async function generateSessionTitle(
  model: string,
  transcript: string,
): Promise<string | null> {
  const trimmed = transcript.trim();
  if (trimmed.length < 4) return null;
  const prompt = [
    "以下是用户与助手的一段多轮对话摘录。请用 8～20 个字的简体中文概括整段对话的核心主题，作为会话列表标题。",
    "要求：只输出标题本身；不要引号、书名号、冒号、前缀（如「标题：」）；不要换行；不要用「对话」二字敷衍。",
    "\n---\n",
    trimmed.slice(0, 8000),
  ].join("\n");
  const { content: raw } = await chatCompletionNonStream(model, prompt, undefined, { timeoutMs: 35_000 });
  return sanitizeSessionTitle(raw);
}

function sanitizeSessionTitle(raw: string): string | null {
  let s = raw
    .trim()
    .replace(/^[\s"「『]+|[\s"』」]+$/g, "")
    .replace(/^(标题|主题|会话|题目)[：:\s]*/i, "")
    .replace(/\s+/g, " ");
  const line = s.split(/\r?\n/)[0]?.trim() ?? "";
  s = line || s;
  if (s.length > 48) s = `${s.slice(0, 45)}…`;
  if (s.length < 2) return null;
  return s;
}

/** 单条 SSE data 行解析结果（可与正文并行流式） */
export type StreamDelta = {
  content?: string;
  progress?: string;
  thinking?: string;
  /** 后端 keep-alive；用于刷新加载动画，避免界面静止 */
  heartbeat?: boolean | string;
  finishReason?: string | null;
  rawPayload?: string;
};

const _SSE_RAW_MAX = 12_000;

function _clipRaw(s: string): string {
  if (s.length <= _SSE_RAW_MAX) return s;
  return `${s.slice(0, _SSE_RAW_MAX)}\n…[truncated ${s.length - _SSE_RAW_MAX} chars]…`;
}

function* yieldSseDataLine(
  payload: string,
  includeRawPayload: boolean,
): Generator<StreamDelta, boolean, unknown> {
  if (payload === "[DONE]") return true;
  const rawPayload = includeRawPayload ? _clipRaw(payload) : undefined;
  try {
    const obj = JSON.parse(payload) as {
      choices?: Array<{
        delta?: {
          content?: string;
          uniflo_progress?: string;
          uniflo_thinking?: string;
          uniflo_heartbeat?: boolean | string;
        };
        finish_reason?: string | null;
      }>;
      error?: { message?: string };
    };
    if (obj.error?.message) {
      yield { content: `Error: ${obj.error.message}`, ...(rawPayload ? { rawPayload } : {}) };
      return false;
    }
    const ch0 = obj.choices?.[0];
    const delta = ch0?.delta;
    const finishReason = ch0?.finish_reason;

    const out: StreamDelta = {};
    if (rawPayload) out.rawPayload = rawPayload;
    if (finishReason != null && finishReason !== "") {
      out.finishReason = finishReason;
    }

    if (delta && typeof delta === "object") {
      if (typeof delta.content === "string" && delta.content.length > 0) {
        out.content = delta.content;
      }
      if (typeof delta.uniflo_progress === "string" && delta.uniflo_progress.length > 0) {
        out.progress = delta.uniflo_progress;
      }
      if (typeof delta.uniflo_thinking === "string" && delta.uniflo_thinking.length > 0) {
        out.thinking = delta.uniflo_thinking;
      }
      if ("uniflo_heartbeat" in delta && delta.uniflo_heartbeat !== undefined && delta.uniflo_heartbeat !== null) {
        const hb = delta.uniflo_heartbeat;
        out.heartbeat = typeof hb === "boolean" ? hb : hb;
      }
    }

    const hasSignal =
      out.content ||
      out.progress ||
      out.thinking ||
      out.heartbeat !== undefined ||
      (out.finishReason != null && out.finishReason !== "");

    if (hasSignal || rawPayload) {
      yield out;
    }
  } catch {
    if (includeRawPayload && payload.trim().length > 0) {
      yield { rawPayload: _clipRaw(payload) };
    }
  }
  return false;
}

export type ChatStreamOptions = ChatSearchOptions & {
  /** 为 false 时不附带 rawPayload，略减内存（默认附带，便于前端展示原始 SSE） */
  includeRawPayload?: boolean;
};

export async function* chatCompletionStream(
  model: string,
  userText: string,
  sessionId?: string,
  search?: ChatStreamOptions,
): AsyncGenerator<StreamDelta, void, unknown> {
  const body: Record<string, unknown> = {
    model,
    stream: true,
    messages: [{ role: "user", content: userText }],
  };
  if (sessionId) body.session_id = sessionId;
  const includeRaw = search?.includeRawPayload !== false;
  if (search?.enableWebSearch !== undefined) body.enable_web_search = search.enableWebSearch;
  if (search?.enableWorkspaceSearch !== undefined) body.enable_workspace_search = search.enableWorkspaceSearch;
  // 清单要求「EventSource」仅适用于 GET 长连接。OpenAI 兼容 chat 为 POST，浏览器标准做法是
  // fetch + ReadableStream.getReader() 分段读；与 EventSource 一样不会把整段 body 攒完再解析，
  // 前提是服务端逐块写入且代理不缓冲（见 vite 代理与后端 SSE 头）。
  // cache:no-store 减轻中间层把响应当作可缓存整包的行为。
  const r = await fetch(`${API_PREFIX}/v1/chat/completions`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
    body: JSON.stringify(body),
    cache: "no-store",
  });
  if (!r.ok || !r.body) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  const reader = r.body.getReader();
  const dec = new TextDecoder();
  let buffer = "";

  const emitBlock = function* (block: string): Generator<StreamDelta, boolean, unknown> {
    for (const line of block.split("\n")) {
      const trimmed = line.trim();
      if (!trimmed.startsWith("data:")) continue;
      const payload = trimmed.slice(5).trim();
      const done = yield* yieldSseDataLine(payload, includeRaw);
      if (done) return true;
    }
    return false;
  };

  while (true) {
    const { done, value } = await reader.read();
    if (value) buffer += dec.decode(value, { stream: true });
    if (done) buffer += dec.decode();

    const parts = buffer.split("\n\n");
    buffer = parts.pop() ?? "";
    for (const block of parts) {
      const ended = yield* emitBlock(block);
      if (ended) return;
    }

    if (done) {
      for (const line of buffer.split("\n")) {
        const trimmed = line.trim();
        if (!trimmed.startsWith("data:")) continue;
        const payload = trimmed.slice(5).trim();
        const ended = yield* yieldSseDataLine(payload, includeRaw);
        if (ended) return;
      }
      break;
    }
  }
}

export type RunRecord = {
  id: string;
  status?: string;
  [k: string]: unknown;
};

export async function fetchRuns(): Promise<RunRecord[]> {
  const r = await fetch(`${API_PREFIX}/api/runs`);
  if (!r.ok) return [];
  const j = (await r.json()) as { data?: RunRecord[] };
  return j.data ?? [];
}

/** multipart：与 JSON 单条消息二选一；适合音视频/多文件（服务端当前为非流式） */
export async function chatMultipart(
  message: string,
  files: File[],
  sessionId?: string,
  search?: ChatSearchOptions,
): Promise<ChatAssistantPayload> {
  const fd = new FormData();
  fd.append("message", message);
  if (sessionId) fd.append("session_id", sessionId);
  if (search?.enableWebSearch !== undefined) {
    fd.append("enable_web_search", search.enableWebSearch ? "true" : "false");
  }
  if (search?.enableWorkspaceSearch !== undefined) {
    fd.append("enable_workspace_search", search.enableWorkspaceSearch ? "true" : "false");
  }
  for (const f of files) fd.append("files", f);
  const r = await fetch(`${API_PREFIX}/v1/chat/completions`, { method: "POST", body: fd });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  const j = (await r.json()) as {
    choices?: { message?: { content?: string; uniflo_html?: string } }[];
  };
  const msg = j.choices?.[0]?.message;
  const content = msg?.content ?? "";
  let html: string | undefined =
    typeof msg?.uniflo_html === "string" ? msg.uniflo_html : undefined;
  if (!html && content.trim()) {
    const rendered = await renderMarkdownToHtml(content);
    if (rendered) html = rendered;
  }
  return { content, html };
}

export async function fileToDataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const fr = new FileReader();
    fr.onload = () => resolve(String(fr.result));
    fr.onerror = () => reject(fr.error);
    fr.readAsDataURL(file);
  });
}

export type WorkspaceEntry = {
  name: string;
  type: "dir" | "file";
  size: number | null;
  mtime: number;
};

/** 浏览根 id：内置四类 + UNIFLO_WEB_EXTRA_ROOTS 中的自定义 id */
export type WorkspaceRootId = string;

export type WorkspaceRootInfo = {
  id: string;
  source?: "builtin" | "extra";
  label: string;
  description: string;
  path: string;
  /** 仅 extra：路径存在且为目录时为 true */
  available?: boolean;
};

export type RuntimeStatus = {
  model?: string;
  workspace?: string;
  config_path?: string;
  mcp_connected: boolean;
  mcp_servers: string[];
  restrict_to_workspace: boolean;
  extra_storage_roots_configured: number;
  extra_storage_roots_active: number;
};

/** GET /api/runtime/status — MCP、配置路径、额外挂载配置数量（无密钥） */
export async function fetchRuntimeStatus(): Promise<RuntimeStatus | null> {
  try {
    const r = await fetch(`${API_PREFIX}/api/runtime/status`);
    if (!r.ok) return null;
    return (await r.json()) as RuntimeStatus;
  } catch {
    return null;
  }
}

export async function fetchWorkspaceRoots(): Promise<WorkspaceRootInfo[]> {
  const r = await fetch(`${API_PREFIX}/api/workspace/roots`);
  const text = await r.text();
  if (!r.ok) {
    throw new Error(text || `HTTP ${r.status}`);
  }
  const trimmed = text.trimStart();
  if (trimmed.startsWith("<") || trimmed.startsWith("<!")) {
    throw new Error(
      "收到 HTML 而非 JSON：/api 请求未到达 uniflo serve。请用 npm run dev:all 同时启动 API，或设置 VITE_API_PROXY_TARGET 后重启 dev。",
    );
  }
  let j: { roots?: WorkspaceRootInfo[] };
  try {
    j = JSON.parse(text) as { roots?: WorkspaceRootInfo[] };
  } catch {
    throw new Error("根目录接口返回非 JSON，请确认后端为 uniflo serve 且路径为 /api/workspace/roots");
  }
  return j.roots ?? [];
}

export async function fetchWorkspaceList(
  relPath: string,
  rootId: string = "workspace",
): Promise<{
  root: string;
  path: string;
  /** 当前浏览根在磁盘上的绝对路径（与 /api/workspace/roots 无关，便于 roots 接口失败时仍能显示） */
  root_abs?: string;
  truncated: boolean;
  entries: WorkspaceEntry[];
}> {
  const q = new URLSearchParams();
  if (relPath) q.set("path", relPath);
  if (rootId) q.set("root", rootId);
  const r = await fetch(`${API_PREFIX}/api/workspace/list?${q.toString()}`);
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  return (await r.json()) as {
    root: string;
    path: string;
    root_abs?: string;
    truncated: boolean;
    entries: WorkspaceEntry[];
  };
}

export type WorkspaceSearchHit = {
  path: string;
  name: string;
  size: number;
  mtime: number;
};

export async function fetchWorkspaceSearch(
  q: string,
  rootId: string = "workspace",
): Promise<{
  data: WorkspaceSearchHit[];
  truncated: boolean;
  scanned: number;
  root: string;
}> {
  const params = new URLSearchParams({ q, root: rootId });
  const r = await fetch(`${API_PREFIX}/api/workspace/search?${params.toString()}`);
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  return (await r.json()) as {
    data: WorkspaceSearchHit[];
    truncated: boolean;
    scanned: number;
    root: string;
  };
}

export type WorkspaceStats = {
  root: string;
  workspace_path: string;
  workspace_bytes: number;
  file_count: number;
  file_count_truncated: boolean;
  disk_total_bytes: number | null;
  disk_used_bytes: number | null;
  disk_free_bytes: number | null;
  disk_used_percent: number | null;
};

export async function fetchWorkspaceStats(
  rootId: string = "workspace",
): Promise<WorkspaceStats | null> {
  try {
    const q = new URLSearchParams({ root: rootId });
    const r = await fetch(`${API_PREFIX}/api/workspace/stats?${q.toString()}`);
    if (!r.ok) return null;
    return (await r.json()) as WorkspaceStats;
  } catch {
    return null;
  }
}
