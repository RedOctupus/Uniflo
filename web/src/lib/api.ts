import type {
  DbmsChatRunRow,
  DbmsDeviceRow,
  DbmsLoginLogsPayload,
  DbmsLoginPayload,
  DbmsSessionRow,
  DbmsUsersListPayload,
} from "@/types/dbms";
import type { AppItem, AppItemKind, CatalogSchemaPayload } from "@/types/catalog";
import type { MarketItemRow, MarketMetaPayload, MarketSource } from "@/types/market";
import type { SecondLevelSkillDetail, SecondLevelSkillMeta } from "@/types/secondLevelSkill";

export type { AppItem, AppItemKind, CatalogSchemaPayload };
export type { MarketItemRow, MarketMetaPayload, MarketSource };
export type { SecondLevelSkillDetail, SecondLevelSkillMeta };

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

export const API_PREFIX = normalizeApiBase();

/** 拼接 API 路径（含 `VITE_API_BASE_URL` 前缀时用于绝对 URL）。 */
export function buildApiPath(path: string): string {
  const p = path.startsWith("/") ? path : `/${path}`;
  return `${API_PREFIX}${p}`;
}

/** Attach DBMS JWT when present (for ``require_auth_for_chat`` on the server). */
function sessionDbmsAuthHeaders(): Record<string, string> {
  try {
    const t = sessionStorage.getItem("dbms_token");
    if (t) return { Authorization: `Bearer ${t}` };
  } catch {
    /* ignore */
  }
  return {};
}

export type ChatMessage = { role: "user" | "assistant"; content: string; html?: string };

export type ChatSessionStatus = "idle" | "streaming" | "interrupted" | "cancelled";

export type ChatSessionSnapshot = {
  session_id: string;
  session_key: string;
  messages: ChatMessage[];
  metadata: {
    pending_user_turn?: boolean;
    cancelled?: boolean;
    runtime_checkpoint?: {
      phase?: string;
      assistant_message?: ChatMessage;
      [k: string]: unknown;
    };
  };
  status: ChatSessionStatus;
  cancelled_active_task?: boolean;
};

/** Assistant reply from non-stream chat (Markdown + optional server-rendered HTML). */
export type ChatAssistantPayload = { content: string; html?: string; taskWorkspaceId?: string };

/** multipart 上传与等待模型时的前端进度（XHR upload / upload 完成） */
export type ChatMultipartProgressEvent =
  | { kind: "upload"; loaded: number; total: number; lengthComputable: boolean }
  | { kind: "waiting" };

/** 与后端 `enable_web_search` / `enable_workspace_search` 对应；缺省由服务端视为开启 */
export type ChatSearchOptions = {
  enableWebSearch?: boolean;
  enableWorkspaceSearch?: boolean;
  workspaceRootId?: string;
  workspaceSubpath?: string;
  workspaceId?: string;
  recordRunsInWorkspace?: boolean;
  taskWorkspaceMode?: boolean;
  /** 中止本次请求（流式 / multipart / 非流式回退） */
  signal?: AbortSignal;
  /** 提供时 multipart 改用 XHR，以便上报上传字节进度 */
  onMultipartProgress?: (e: ChatMultipartProgressEvent) => void;
  /** 为 true 时不请求 /api/render/markdown（大段正文避免二次请求与超时） */
  skipClientMarkdownRender?: boolean;
};

function workspaceScopeForRequest(search?: ChatSearchOptions): {
  rootId?: string;
  subpath?: string;
} {
  if (!search || search.enableWorkspaceSearch === false) return {};
  const rootId = search.workspaceRootId?.trim();
  const subpath = search.workspaceSubpath?.trim();
  return {
    ...(rootId ? { rootId } : {}),
    ...(subpath ? { subpath } : {}),
  };
}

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

function normalizeChatSessionSnapshot(raw: unknown): ChatSessionSnapshot {
  const obj = raw && typeof raw === "object" ? (raw as Record<string, unknown>) : {};
  const messagesRaw = Array.isArray(obj.messages) ? obj.messages : [];
  const messages: ChatMessage[] = [];
  for (const item of messagesRaw) {
    if (!item || typeof item !== "object") continue;
    const m = item as Record<string, unknown>;
    const role = m.role;
    const content = m.content;
    if ((role === "user" || role === "assistant") && typeof content === "string") {
      const out: ChatMessage = { role, content };
      if (typeof m.html === "string") out.html = m.html;
      messages.push(out);
    }
  }
  const metadataRaw = obj.metadata && typeof obj.metadata === "object" ? (obj.metadata as Record<string, unknown>) : {};
  const checkpointRaw =
    metadataRaw.runtime_checkpoint && typeof metadataRaw.runtime_checkpoint === "object"
      ? (metadataRaw.runtime_checkpoint as Record<string, unknown>)
      : undefined;
  const assistantRaw =
    checkpointRaw?.assistant_message && typeof checkpointRaw.assistant_message === "object"
      ? (checkpointRaw.assistant_message as Record<string, unknown>)
      : undefined;
  const assistantRole = assistantRaw?.role;
  const assistantContent = assistantRaw?.content;
  const runtime_checkpoint = checkpointRaw
    ? {
        ...checkpointRaw,
        assistant_message:
          assistantRole === "assistant" && typeof assistantContent === "string"
            ? ({ role: "assistant", content: assistantContent } as ChatMessage)
            : undefined,
      }
    : undefined;
  const status = obj.status;
  return {
    session_id: typeof obj.session_id === "string" ? obj.session_id : "",
    session_key: typeof obj.session_key === "string" ? obj.session_key : "",
    messages,
    metadata: {
      pending_user_turn: metadataRaw.pending_user_turn === true,
      cancelled: metadataRaw.cancelled === true,
      ...(runtime_checkpoint ? { runtime_checkpoint } : {}),
    },
    status:
      status === "streaming" || status === "interrupted" || status === "cancelled" || status === "idle"
        ? status
        : "idle",
    cancelled_active_task: obj.cancelled_active_task === true,
  };
}

export async function fetchChatSession(sessionId: string): Promise<ChatSessionSnapshot> {
  const r = await fetch(`${API_PREFIX}/api/chat/sessions/${encodeURIComponent(sessionId)}`, {
    method: "GET",
    cache: "no-store",
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  return normalizeChatSessionSnapshot(await r.json());
}

export async function cancelChatSession(sessionId: string): Promise<ChatSessionSnapshot> {
  const r = await fetch(`${API_PREFIX}/api/chat/sessions/${encodeURIComponent(sessionId)}/cancel`, {
    method: "POST",
    cache: "no-store",
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  return normalizeChatSessionSnapshot(await r.json());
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
  const workspaceScope = workspaceScopeForRequest(opts);
  if (workspaceScope.rootId) body.workspace_root_id = workspaceScope.rootId;
  if (workspaceScope.subpath) body.workspace_subpath = workspaceScope.subpath;
  if (opts?.workspaceId) body.workspace_id = opts.workspaceId;
  if (opts?.recordRunsInWorkspace !== undefined) body.record_runs_in_workspace = opts.recordRunsInWorkspace;
  if (opts?.taskWorkspaceMode !== undefined) body.task_workspace_mode = opts.taskWorkspaceMode;
  const userSig = opts?.signal;
  const timeoutSig = timeoutMs > 0 ? AbortSignal.timeout(timeoutMs) : undefined;
  const signal =
    userSig && timeoutSig
      ? AbortSignal.any([userSig, timeoutSig])
      : userSig ?? timeoutSig;
  const r = await fetch(`${API_PREFIX}/v1/chat/completions`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...sessionDbmsAuthHeaders() },
    body: JSON.stringify(body),
    signal,
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  const j = (await r.json()) as {
    choices?: { message?: { content?: string; uniflo_html?: string; uniflo_task_workspace_id?: string } }[];
  };
  const msg = j.choices?.[0]?.message;
  const content = msg?.content ?? "";
  const html = typeof msg?.uniflo_html === "string" ? msg.uniflo_html : undefined;
  const taskWorkspaceId =
    typeof msg?.uniflo_task_workspace_id === "string" ? msg.uniflo_task_workspace_id : undefined;
  return { content, html, taskWorkspaceId };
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

/** 根据任务工作区摘录生成简短任务名；不传 session_id，避免干扰对话链 */
export async function generateTaskWorkspaceTitle(
  model: string,
  transcript: string,
): Promise<string | null> {
  const trimmed = transcript.trim();
  if (trimmed.length < 4) return null;
  const prompt = [
    "以下是一段「任务工作区」的概要信息（目标描述、执行计划、待办等）。请用 8～20 个字的简体中文概括该项任务的核心主题，作为任务列表与工作台标题。",
    "要求：只输出标题本身；不要引号、书名号、冒号、前缀（如「标题：」「任务：」）；不要换行；不要用「任务工作区」等空泛套话敷衍。",
    "\n---\n",
    trimmed.slice(0, 8000),
  ].join("\n");
  const { content: raw } = await chatCompletionNonStream(model, prompt, undefined, { timeoutMs: 35_000 });
  return sanitizeSessionTitle(raw);
}

/** 单条 SSE data 行解析结果（可与正文并行流式） */
export type StreamDelta = {
  content?: string;
  progress?: string;
  thinking?: string;
  taskWorkspaceId?: string;
  accessRequest?: ToolAccessRequest;
  fileBlocked?: FileBlockedEvent;
  /** 后端 keep-alive；用于刷新加载动画，避免界面静止 */
  heartbeat?: boolean | string;
  finishReason?: string | null;
  rawPayload?: string;
};

export type ToolAccessRequest = {
  request_id: string;
  session_key?: string | null;
  tool_name: string;
  operation: string;
  paths: string[];
  reason: string;
  matched_rule: string;
  risk_level?: "low" | "medium" | "high" | string;
  context?: Record<string, unknown>;
  requested_at?: string;
  expires_at?: string | null;
  status?: string;
  plan_hash?: string | null;
};

export type FileBlockedEvent = {
  event_id: string;
  session_key?: string | null;
  tool_name: string;
  operation: string;
  path: string;
  reason: "file_locked" | string;
  message: string;
  retryable?: boolean;
  context?: Record<string, unknown>;
  created_at?: string;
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
          uniflo_task_workspace_id?: string;
          uniflo_access_request?: ToolAccessRequest;
          uniflo_file_blocked?: FileBlockedEvent;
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
      if (typeof delta.uniflo_task_workspace_id === "string" && delta.uniflo_task_workspace_id.trim()) {
        out.taskWorkspaceId = delta.uniflo_task_workspace_id.trim();
      }
      if (delta.uniflo_access_request && typeof delta.uniflo_access_request === "object") {
        out.accessRequest = delta.uniflo_access_request;
      }
      if (delta.uniflo_file_blocked && typeof delta.uniflo_file_blocked === "object") {
        out.fileBlocked = delta.uniflo_file_blocked;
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
      out.taskWorkspaceId ||
      out.accessRequest ||
      out.fileBlocked ||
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
  const workspaceScope = workspaceScopeForRequest(search);
  if (workspaceScope.rootId) body.workspace_root_id = workspaceScope.rootId;
  if (workspaceScope.subpath) body.workspace_subpath = workspaceScope.subpath;
  if (search?.workspaceId) body.workspace_id = search.workspaceId;
  if (search?.recordRunsInWorkspace !== undefined) body.record_runs_in_workspace = search.recordRunsInWorkspace;
  if (search?.taskWorkspaceMode !== undefined) body.task_workspace_mode = search.taskWorkspaceMode;
  // 清单要求「EventSource」仅适用于 GET 长连接。OpenAI 兼容 chat 为 POST，浏览器标准做法是
  // fetch + ReadableStream.getReader() 分段读；与 EventSource 一样不会把整段 body 攒完再解析，
  // 前提是服务端逐块写入且代理不缓冲（见 vite 代理与后端 SSE 头）。
  // cache:no-store 减轻中间层把响应当作可缓存整包的行为。
  const r = await fetch(`${API_PREFIX}/v1/chat/completions`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
      ...sessionDbmsAuthHeaders(),
    },
    body: JSON.stringify(body),
    cache: "no-store",
    signal: search?.signal,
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

export type GithubIssueWatchEvent = {
  repo: string;
  number: number;
  title: string;
  html_url: string;
  user_login?: string;
  created_at?: string;
};

export async function fetchGithubIssueWatchPoll(): Promise<{
  enabled: boolean;
  events: GithubIssueWatchEvent[];
}> {
  const r = await fetch(`${API_PREFIX}/api/github-issue-watch/poll`);
  if (!r.ok) return { enabled: false, events: [] };
  const j = (await r.json()) as { enabled?: boolean; events?: GithubIssueWatchEvent[] };
  return { enabled: j.enabled === true, events: Array.isArray(j.events) ? j.events : [] };
}

export type VoiceCorrectionPairDto = {
  raw: string;
  corrected: string;
  ts: number;
  hits?: number;
};

export async function fetchVoiceCorrections(): Promise<VoiceCorrectionPairDto[]> {
  const r = await fetch(`${API_PREFIX}/api/voice-corrections`);
  if (!r.ok) return [];
  const j = (await r.json()) as { pairs?: VoiceCorrectionPairDto[] };
  return Array.isArray(j.pairs) ? j.pairs : [];
}

export async function saveVoiceCorrections(pairs: VoiceCorrectionPairDto[]): Promise<void> {
  const r = await fetch(`${API_PREFIX}/api/voice-corrections`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pairs }),
  });
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
}

export type WorkspaceContextStatus = "recommended" | "confirmed" | "rejected";

export type TaskWorkspaceContextRef = {
  id: string;
  kind: "asset" | "memory" | "run" | "library" | string;
  ref_id: string;
  status: WorkspaceContextStatus | string;
  title?: string | null;
  description?: string | null;
  metadata?: Record<string, unknown>;
  resolved?: unknown;
  created_at?: string;
  updated_at?: string;
};

export type TaskWorkspaceTodo = {
  id: string;
  title: string;
  status?: string;
  source?: string | null;
  metadata?: Record<string, unknown>;
  created_at?: string;
  updated_at?: string;
};

export type TaskWorkspaceResultRef = {
  id: string;
  kind: string;
  ref_id: string;
  title?: string | null;
  description?: string | null;
  metadata?: Record<string, unknown>;
  created_at?: string;
};

export type TaskWorkspaceRecord = {
  id: string;
  title: string;
  goal: string;
  user_input: string;
  status: string;
  context_refs: TaskWorkspaceContextRef[];
  run_ids: string[];
  session_key?: string | null;
  execution_plan?: Record<string, unknown> | null;
  todos: TaskWorkspaceTodo[];
  result_refs: TaskWorkspaceResultRef[];
  metadata?: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  locked_root_id?: string | null;
};

export type WorkspaceLedgerRun = {
  run?: RunRecord;
  context_refs?: unknown[];
  tools?: string[];
  skills?: string[];
  trace?: Array<{ id?: string; type?: string; timestamp?: string; data?: unknown }>;
  results?: TaskWorkspaceResultRef[];
};

export type WorkspaceLedger = {
  workspace: TaskWorkspaceRecord;
  confirmed_context_refs: TaskWorkspaceContextRef[];
  recommended_context_refs: TaskWorkspaceContextRef[];
  runs: WorkspaceLedgerRun[];
  todos: TaskWorkspaceTodo[];
  result_refs: TaskWorkspaceResultRef[];
};

export async function fetchTaskWorkspaces(): Promise<TaskWorkspaceRecord[]> {
  const r = await fetch(`${API_PREFIX}/api/workspaces`);
  if (!r.ok) return [];
  const j = (await r.json()) as { data?: TaskWorkspaceRecord[] };
  return j.data ?? [];
}

export async function fetchWorkspaceLedger(id: string): Promise<WorkspaceLedger | null> {
  const r = await fetch(`${API_PREFIX}/api/workspaces/${encodeURIComponent(id)}/ledger`);
  if (!r.ok) return null;
  return (await r.json()) as WorkspaceLedger;
}

export async function createTaskWorkspace(payload: {
  title?: string;
  goal: string;
  user_input?: string;
  session_key?: string;
}): Promise<TaskWorkspaceRecord> {
  const r = await fetch(`${API_PREFIX}/api/workspaces`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  return (await r.json()) as TaskWorkspaceRecord;
}

export async function patchTaskWorkspace(
  id: string,
  fields: { title?: string; goal?: string; user_input?: string; status?: string },
): Promise<TaskWorkspaceRecord> {
  const r = await fetch(`${API_PREFIX}/api/workspaces/${encodeURIComponent(id)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(fields),
  });
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  return (await r.json()) as TaskWorkspaceRecord;
}

export async function deleteTaskWorkspace(id: string): Promise<void> {
  const r = await fetch(`${API_PREFIX}/api/workspaces/${encodeURIComponent(id)}`, { method: "DELETE" });
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
}

async function setWorkspaceContextStatus(
  id: string,
  contextRefIds: string[],
  action: "confirm" | "reject",
): Promise<TaskWorkspaceRecord> {
  const r = await fetch(`${API_PREFIX}/api/workspaces/${encodeURIComponent(id)}/context/${action}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ context_ref_ids: contextRefIds }),
  });
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  return (await r.json()) as TaskWorkspaceRecord;
}

export function confirmWorkspaceContext(id: string, contextRefIds: string[]): Promise<TaskWorkspaceRecord> {
  return setWorkspaceContextStatus(id, contextRefIds, "confirm");
}

export function rejectWorkspaceContext(id: string, contextRefIds: string[]): Promise<TaskWorkspaceRecord> {
  return setWorkspaceContextStatus(id, contextRefIds, "reject");
}

export async function addWorkspaceContext(
  id: string,
  payload: {
    kind: "asset" | "memory" | "run" | "library";
    ref_id: string;
    status?: WorkspaceContextStatus;
    title?: string;
    description?: string;
    metadata?: Record<string, unknown>;
  },
): Promise<TaskWorkspaceRecord> {
  const r = await fetch(`${API_PREFIX}/api/workspaces/${encodeURIComponent(id)}/context`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  return (await r.json()) as TaskWorkspaceRecord;
}

export async function addWorkspaceFileContext(
  id: string,
  payload: { root: string; paths: string[]; status?: WorkspaceContextStatus },
): Promise<{ data: TaskWorkspaceContextRef[] }> {
  const r = await fetch(`${API_PREFIX}/api/workspaces/${encodeURIComponent(id)}/context/files`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  return (await r.json()) as { data: TaskWorkspaceContextRef[] };
}

export async function uploadWorkspaceContextFiles(
  id: string,
  files: File[],
  status: WorkspaceContextStatus = "confirmed",
): Promise<{ data: TaskWorkspaceContextRef[] }> {
  const form = new FormData();
  form.set("status", status);
  files.forEach((file) => form.append("files", file));
  const r = await fetch(`${API_PREFIX}/api/workspaces/${encodeURIComponent(id)}/context/uploads`, {
    method: "POST",
    body: form,
  });
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  return (await r.json()) as { data: TaskWorkspaceContextRef[] };
}

export async function createWorkspaceTodo(
  workspaceId: string,
  payload: {
    title: string;
    source?: string;
    status?: string;
    metadata?: Record<string, unknown>;
  },
): Promise<TaskWorkspaceRecord> {
  const r = await fetch(`${API_PREFIX}/api/workspaces/${encodeURIComponent(workspaceId)}/todos`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  return (await r.json()) as TaskWorkspaceRecord;
}

export async function updateWorkspaceTodo(
  workspaceId: string,
  todoId: string,
  patch: { title?: string; status?: string; metadata?: Record<string, unknown> },
): Promise<TaskWorkspaceRecord> {
  const r = await fetch(
    `${API_PREFIX}/api/workspaces/${encodeURIComponent(workspaceId)}/todos/${encodeURIComponent(todoId)}`,
    { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(patch) },
  );
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  return (await r.json()) as TaskWorkspaceRecord;
}

export async function deleteWorkspaceTodo(workspaceId: string, todoId: string): Promise<TaskWorkspaceRecord> {
  const r = await fetch(
    `${API_PREFIX}/api/workspaces/${encodeURIComponent(workspaceId)}/todos/${encodeURIComponent(todoId)}`,
    { method: "DELETE" },
  );
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  return (await r.json()) as TaskWorkspaceRecord;
}

export async function updatePlanStep(
  workspaceId: string,
  stepId: string,
  updates: Record<string, unknown>,
): Promise<TaskWorkspaceRecord> {
  const r = await fetch(
    `${API_PREFIX}/api/workspaces/${encodeURIComponent(workspaceId)}/plan/steps/${encodeURIComponent(stepId)}`,
    { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(updates) },
  );
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  return (await r.json()) as TaskWorkspaceRecord;
}

export async function runPlanStep(workspaceId: string, stepId: string): Promise<TaskWorkspaceRecord> {
  const r = await fetch(`${API_PREFIX}/api/workspaces/${encodeURIComponent(workspaceId)}/plan/execute`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ step_id: stepId }),
  });
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  return (await r.json()) as TaskWorkspaceRecord;
}

export async function appendPlanStep(
  workspaceId: string,
  body: { name: string; expected_output?: string; description?: string; kind?: string },
): Promise<TaskWorkspaceRecord> {
  const r = await fetch(`${API_PREFIX}/api/workspaces/${encodeURIComponent(workspaceId)}/plan/steps`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  return (await r.json()) as TaskWorkspaceRecord;
}

export async function deletePlanStep(workspaceId: string, stepId: string): Promise<TaskWorkspaceRecord> {
  const r = await fetch(
    `${API_PREFIX}/api/workspaces/${encodeURIComponent(workspaceId)}/plan/steps/${encodeURIComponent(stepId)}`,
    { method: "DELETE" },
  );
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  return (await r.json()) as TaskWorkspaceRecord;
}

export type WorkspaceUndoHistoryItem = {
  steps_back: number;
  label: string;
  at: string | null;
};

export async function fetchWorkspaceUndoHistory(workspaceId: string): Promise<WorkspaceUndoHistoryItem[]> {
  const r = await fetch(`${API_PREFIX}/api/workspaces/${encodeURIComponent(workspaceId)}/undo/history`);
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  const j = (await r.json()) as { data?: WorkspaceUndoHistoryItem[] };
  return Array.isArray(j.data) ? j.data : [];
}

export async function undoWorkspace(workspaceId: string, stepsBack: number = 1): Promise<TaskWorkspaceRecord> {
  const r = await fetch(`${API_PREFIX}/api/workspaces/${encodeURIComponent(workspaceId)}/undo`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ steps_back: stepsBack }),
  });
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  return (await r.json()) as TaskWorkspaceRecord;
}

export async function lockWorkspaceRoot(workspaceId: string, rootId: string): Promise<TaskWorkspaceRecord> {
  const r = await fetch(`${API_PREFIX}/api/workspaces/${encodeURIComponent(workspaceId)}/lock-root`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ root_id: rootId }),
  });
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  return (await r.json()) as TaskWorkspaceRecord;
}

export async function unlockWorkspaceRoot(workspaceId: string): Promise<TaskWorkspaceRecord> {
  const r = await fetch(`${API_PREFIX}/api/workspaces/${encodeURIComponent(workspaceId)}/lock-root`, {
    method: "DELETE",
  });
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  return (await r.json()) as TaskWorkspaceRecord;
}

export async function generateWorkspacePlan(workspaceId: string): Promise<TaskWorkspaceRecord> {
  const r = await fetch(`${API_PREFIX}/api/workspaces/${encodeURIComponent(workspaceId)}/generate-plan`, {
    method: "POST",
  });
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  return (await r.json()) as TaskWorkspaceRecord;
}

export async function confirmWorkspacePlan(workspaceId: string): Promise<TaskWorkspaceRecord> {
  const r = await fetch(`${API_PREFIX}/api/workspaces/${encodeURIComponent(workspaceId)}/plan/confirm`, {
    method: "POST",
  });
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  return (await r.json()) as TaskWorkspaceRecord;
}

export type WorkflowStep = {
  id: string;
  kind: "agent" | "skill" | "tool" | "human" | "reflection" | string;
  name: string;
  input: unknown;
  expected_output: string;
  depends_on?: string[];
  output_key?: string | null;
  teaching_note?: string | null;
};

export type WorkflowPlanCanvas = {
  nodes?: Array<{
    id: string;
    x?: number;
    y?: number;
    width?: number;
    height?: number;
  }>;
  edges?: Array<{
    id?: string;
    from: string;
    to: string;
  }>;
};

export type WorkflowPlan = {
  id: string;
  workflow_id?: string;
  workspace_id?: string | null;
  title: string;
  goal: string;
  scenario: string;
  variables?: Record<string, unknown>;
  created_from?: Record<string, unknown>;
  status: string;
  steps: WorkflowStep[];
  canvas?: WorkflowPlanCanvas;
};

export type WorkflowStepRun = {
  step_id: string;
  status: string;
  input?: unknown;
  output?: string | null;
  error?: string | null;
  attempts?: number;
  started_at?: string | null;
  completed_at?: string | null;
  last_run_id?: string | null;
};

export type WorkflowRun = {
  id: string;
  plan_id: string;
  workspace_id?: string | null;
  status: string;
  step_runs: WorkflowStepRun[];
  outputs: Record<string, unknown>;
  final_output?: string | null;
  error?: string | null;
  created_at: string;
  updated_at: string;
};

export type WorkflowTraceEvent = {
  id?: string;
  type?: string;
  timestamp?: string;
  data?: unknown;
  details?: unknown;
};

export async function createWorkflowPlan(payload: {
  plan?: Record<string, unknown>;
  title?: string;
  goal?: string;
  user_input?: string;
  scenario?: string;
  variables?: Record<string, unknown>;
  workspace_id?: string;
}): Promise<WorkflowPlan> {
  const r = await fetch(`${API_PREFIX}/api/workflows/plans`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  return (await r.json()) as WorkflowPlan;
}

export async function fetchWorkflowPlans(params: { workspace_id?: string } = {}): Promise<WorkflowPlan[]> {
  const query = new URLSearchParams();
  if (params.workspace_id) query.set("workspace_id", params.workspace_id);
  const suffix = query.toString() ? `?${query.toString()}` : "";
  const r = await fetch(`${API_PREFIX}/api/workflows/plans${suffix}`);
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  const j = (await r.json()) as { data?: WorkflowPlan[] };
  return Array.isArray(j.data) ? j.data : [];
}

export async function confirmWorkflowPlan(planId: string): Promise<WorkflowPlan> {
  const r = await fetch(`${API_PREFIX}/api/workflows/plans/${encodeURIComponent(planId)}/confirm`, {
    method: "POST",
  });
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  return (await r.json()) as WorkflowPlan;
}

export async function updateWorkflowPlan(
  planId: string,
  payload: Partial<WorkflowPlan>,
): Promise<WorkflowPlan> {
  const r = await fetch(`${API_PREFIX}/api/workflows/plans/${encodeURIComponent(planId)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  return (await r.json()) as WorkflowPlan;
}

export async function createWorkflowRun(payload: { plan_id: string; workspace_id?: string }): Promise<WorkflowRun> {
  const r = await fetch(`${API_PREFIX}/api/workflows/runs`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  return (await r.json()) as WorkflowRun;
}

export async function fetchWorkflowRuns(params: { workspace_id?: string } = {}): Promise<WorkflowRun[]> {
  const query = new URLSearchParams();
  if (params.workspace_id) query.set("workspace_id", params.workspace_id);
  const suffix = query.toString() ? `?${query.toString()}` : "";
  const r = await fetch(`${API_PREFIX}/api/workflows/runs${suffix}`);
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  const j = (await r.json()) as { data?: WorkflowRun[] };
  return Array.isArray(j.data) ? j.data : [];
}

export async function runWorkflowStep(
  runId: string,
  stepId: string,
  payload: { user_input?: string } = {},
): Promise<WorkflowRun> {
  const r = await fetch(
    `${API_PREFIX}/api/workflows/runs/${encodeURIComponent(runId)}/steps/${encodeURIComponent(stepId)}/run`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
  );
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  return (await r.json()) as WorkflowRun;
}

export async function resumeWorkflowRun(runId: string, payload: { user_input?: string } = {}): Promise<WorkflowRun> {
  const r = await fetch(`${API_PREFIX}/api/workflows/runs/${encodeURIComponent(runId)}/resume`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  return (await r.json()) as WorkflowRun;
}

export async function fetchWorkflowRun(runId: string): Promise<{
  run: WorkflowRun;
  plan?: WorkflowPlan | null;
  trace?: WorkflowTraceEvent[];
}> {
  const r = await fetch(`${API_PREFIX}/api/workflows/runs/${encodeURIComponent(runId)}`);
  if (!r.ok) throw new Error((await r.text()) || `HTTP ${r.status}`);
  return (await r.json()) as {
    run: WorkflowRun;
    plan?: WorkflowPlan | null;
    trace?: WorkflowTraceEvent[];
  };
}

function _postFormDataMultipart(
  url: string,
  fd: FormData,
  headers: Record<string, string>,
  signal: AbortSignal | undefined,
  onProgress: ((e: ChatMultipartProgressEvent) => void) | undefined,
): Promise<{ ok: boolean; status: number; text: string }> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", url);
    xhr.responseType = "text";
    for (const [k, v] of Object.entries(headers)) {
      if (v) xhr.setRequestHeader(k, v);
    }
    let abortListener: (() => void) | undefined;
    if (signal) {
      if (signal.aborted) {
        reject(new DOMException("Aborted", "AbortError"));
        return;
      }
      abortListener = () => {
        xhr.abort();
      };
      signal.addEventListener("abort", abortListener);
    }
    const cleanup = () => {
      if (signal && abortListener) signal.removeEventListener("abort", abortListener);
    };
    xhr.upload.onprogress = (ev) => {
      onProgress?.({
        kind: "upload",
        loaded: ev.loaded,
        total: ev.total,
        lengthComputable: ev.lengthComputable,
      });
    };
    xhr.upload.onload = () => {
      onProgress?.({ kind: "waiting" });
    };
    xhr.onload = () => {
      cleanup();
      resolve({
        ok: xhr.status >= 200 && xhr.status < 300,
        status: xhr.status,
        text: typeof xhr.response === "string" ? xhr.response : String(xhr.response ?? ""),
      });
    };
    xhr.onerror = () => {
      cleanup();
      reject(new Error("网络错误：无法连接 API"));
    };
    xhr.onabort = () => {
      cleanup();
      reject(new DOMException("Aborted", "AbortError"));
    };
    xhr.send(fd);
  });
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
  const workspaceScope = workspaceScopeForRequest(search);
  if (workspaceScope.rootId) fd.append("workspace_root_id", workspaceScope.rootId);
  if (workspaceScope.subpath) fd.append("workspace_subpath", workspaceScope.subpath);
  if (search?.workspaceId) fd.append("workspace_id", search.workspaceId);
  if (search?.recordRunsInWorkspace !== undefined) {
    fd.append("record_workspace_runs", search.recordRunsInWorkspace ? "true" : "false");
  }
  if (search?.taskWorkspaceMode !== undefined) {
    fd.append("task_workspace_mode", search.taskWorkspaceMode ? "true" : "false");
  }
  for (const f of files) fd.append("files", f);
  const headers = { ...sessionDbmsAuthHeaders() };
  const url = buildApiPath("/v1/chat/completions");
  const useXhr = Boolean(search?.onMultipartProgress);
  let responseText: string;
  let ok: boolean;
  let status: number;
  if (useXhr) {
    const out = await _postFormDataMultipart(url, fd, headers, search?.signal, search?.onMultipartProgress);
    ok = out.ok;
    status = out.status;
    responseText = out.text;
  } else {
    const r = await fetch(url, {
      method: "POST",
      headers,
      body: fd,
      signal: search?.signal,
    });
    ok = r.ok;
    status = r.status;
    responseText = await r.text();
  }
  if (!ok) {
    throw new Error(responseText || `HTTP ${status}`);
  }
  let j: {
    choices?: { message?: { content?: string; uniflo_html?: string; uniflo_task_workspace_id?: string } }[];
  };
  try {
    j = JSON.parse(responseText) as typeof j;
  } catch {
    throw new Error("服务返回非 JSON（multipart 完成态应为 JSON）；请检查 uniflo serve 日志或代理是否截断响应");
  }
  const msg = j.choices?.[0]?.message;
  const content = msg?.content ?? "";
  const taskWorkspaceId =
    typeof msg?.uniflo_task_workspace_id === "string" ? msg.uniflo_task_workspace_id : undefined;
  let html: string | undefined =
    typeof msg?.uniflo_html === "string" ? msg.uniflo_html : undefined;
  if (!search?.skipClientMarkdownRender && !html && content.trim()) {
    try {
      const rendered = await renderMarkdownToHtml(content);
      if (rendered) html = rendered;
    } catch {
      /* 避免异常内容导致整页崩溃 */
    }
  }
  return { content, html, taskWorkspaceId };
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
  source?: "builtin" | "extra" | "custom";
  label: string;
  description: string;
  path: string;
  /** 仅 extra：路径存在且为目录时为 true */
  available?: boolean;
};

export type RuntimeDbmsFlags = {
  enabled: boolean;
  require_auth_for_chat: boolean;
  ui_auth_scope: "off" | "settings" | "full";
  allow_public_registration?: boolean;
  chat_run_store?: "json" | "pg" | "both";
  workspace_write_requires_admin?: boolean;
  login_rate_limit_per_minute?: number;
};

/** GET /api/runtime/status 中的转写配置摘要（不含密钥） */
export type RuntimeTranscriptionFlags = {
  env_override: string | null;
  config_provider: string;
  effective_provider: string;
  openai_api_key_set: boolean;
  groq_api_key_set: boolean;
  any_backend_configured: boolean;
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
  dbms?: RuntimeDbmsFlags;
  cors_mode?: "wildcard" | "allowlist";
  guard_second_level_writes?: boolean;
  transcription?: RuntimeTranscriptionFlags;
};

export async function fetchCatalogSchema(): Promise<CatalogSchemaPayload | null> {
  try {
    const r = await fetch(`${API_PREFIX}/api/catalog/schema`);
    if (!r.ok) return null;
    const j = (await r.json()) as { ok?: boolean; data?: CatalogSchemaPayload };
    return j.ok && j.data ? j.data : null;
  } catch {
    return null;
  }
}

/** GET /api/catalog/items — 统一目录（应用管理 / 商店列表） */
export async function fetchCatalogItems(options?: {
  kinds?: AppItemKind[];
  limit?: number;
}): Promise<{ data: AppItem[]; count: number } | null> {
  try {
    const q = new URLSearchParams();
    if (options?.kinds?.length) q.set("kinds", options.kinds.join(","));
    if (options?.limit != null) q.set("limit", String(options.limit));
    const qs = q.toString();
    const url = `${API_PREFIX}/api/catalog/items${qs ? `?${qs}` : ""}`;
    const r = await fetch(url);
    if (!r.ok) return null;
    const j = (await r.json()) as { ok?: boolean; data?: AppItem[]; count?: number };
    if (!j.ok || !Array.isArray(j.data)) return null;
    return { data: j.data, count: typeof j.count === "number" ? j.count : j.data.length };
  } catch {
    return null;
  }
}

/** GET /api/market/meta — 各来源 live / mock 边界说明 */
export async function fetchMarketMeta(): Promise<MarketMetaPayload | null> {
  try {
    const r = await fetch(`${API_PREFIX}/api/market/meta`);
    if (!r.ok) return null;
    const j = (await r.json()) as { ok?: boolean; data?: MarketMetaPayload };
    return j.ok && j.data ? j.data : null;
  } catch {
    return null;
  }
}

/** GET /api/market/items — 聚合市场列表 */
export async function fetchMarketItems(options?: {
  q?: string;
  source?: MarketSource;
  /** SkillsMP：`keyword`（默认）或 `ai`（需 API 密钥） */
  skillmpSearch?: "keyword" | "ai";
  /** SkillsMP 关键词检索：`sortBy`（仅 keyword 模式；见 GET /api/v1/skills/search） */
  skillmpSort?: "stars" | "recent";
  /** SkillsMP 关键词分页，从 1 起（与官方 `page` 一致） */
  skillmpPage?: number;
  /** 仅拉取 SkillsMP 当前页结果并追加到列表（须 `source=skillmp`） */
  skillmpAppendOnly?: boolean;
  /** Clawhub：浏览模式下一页游标（GET /api/v1/skills?cursor=） */
  clawhubCursor?: string | null;
  /** Clawhub：`keyword` | `ai`（与官方能力对齐；部分场景与关键词共用接口） */
  clawhubSearch?: "keyword" | "ai";
  /** Clawhub 浏览排序：`stars` | `recent`（映射为官方 sort） */
  clawhubSort?: "stars" | "recent";
}): Promise<{
  data: MarketItemRow[];
  count: number;
  warnings?: string[];
  skillmpMeta?: {
    page: number;
    limit: number;
    hasMore: boolean;
    mode?: string;
    total?: number;
    totalPages?: number;
    totalIsExact?: boolean;
  };
  clawhubMeta?: {
    hasMore: boolean;
    nextCursor?: string | null;
    limit: number;
    mode?: string;
    sort?: string;
    searchMode?: string;
  };
  appendOnly?: boolean;
  /** HTTP 非 2xx 或 JSON 异常时的可读说明（仍可能带部分 data） */
  error?: string;
} | null> {
  try {
    const q = new URLSearchParams();
    if (options?.q?.trim()) q.set("q", options.q.trim());
    if (options?.source) q.set("source", options.source);
    if (options?.skillmpSearch) q.set("skillmp_search", options.skillmpSearch);
    if (options?.skillmpSort) q.set("skillmp_sort", options.skillmpSort);
    if (typeof options?.skillmpPage === "number" && options.skillmpPage >= 1) {
      q.set("skillmp_page", String(Math.floor(options.skillmpPage)));
    }
    if (options?.skillmpAppendOnly) q.set("skillmp_append_only", "1");
    if (options?.clawhubCursor) q.set("clawhub_cursor", options.clawhubCursor);
    if (options?.clawhubSearch) q.set("clawhub_search", options.clawhubSearch);
    if (options?.clawhubSort) q.set("clawhub_sort", options.clawhubSort);
    const qs = q.toString();
    const url = `${API_PREFIX}/api/market/items${qs ? `?${qs}` : ""}`;
    const r = await fetch(url);
    const trimmed = (await r.text()).trimStart();
    let j: {
      ok?: boolean;
      data?: MarketItemRow[];
      count?: number;
      warnings?: string[];
      skillmp_meta?: {
        page?: number;
        limit?: number;
        has_more?: boolean;
        mode?: string;
        total?: number;
        total_pages?: number;
        total_is_exact?: boolean;
      };
      clawhub_meta?: {
        has_more?: boolean;
        next_cursor?: string | null;
        limit?: number;
        mode?: string;
        sort?: string;
        search_mode?: string;
      };
      append_only?: boolean;
    };
    try {
      j = JSON.parse(trimmed) as typeof j;
    } catch {
      const looksHtml = trimmed.startsWith("<") || trimmed.startsWith("<!");
      return {
        data: [],
        count: 0,
        error: r.ok
          ? looksHtml
            ? "市场接口返回了网页(HTML)而非 JSON：多为未命中 uniflo serve（检查 Vite 代理/VITE_API_PROXY_TARGET），或 8900 上跑的是旧版本进程，请重启 uniflo serve 并执行 npm run build"
            : "市场接口返回非 JSON，请确认请求到达了本仓库的 uniflo serve"
          : `市场接口不可用（HTTP ${r.status}），请确认 uniflo serve 已启动且 Vite 代理指向正确端口`,
      };
    }
    if (!r.ok) {
      const errBody = j as { error?: { message?: string } };
      const detail =
        typeof errBody.error === "object" && errBody.error?.message
          ? String(errBody.error.message)
          : `HTTP ${r.status}`;
      return {
        data: Array.isArray(j.data) ? j.data : [],
        count: 0,
        error: `市场接口 ${detail}`,
        warnings: j.warnings,
      };
    }
    if (!j.ok || !Array.isArray(j.data)) {
      const errBody = j as { error?: { message?: string } };
      const detail =
        typeof errBody.error === "object" && errBody.error?.message
          ? String(errBody.error.message)
          : "市场接口返回异常";
      return {
        data: [],
        count: 0,
        error: detail,
        warnings: j.warnings,
      };
    }
    const base = {
      data: j.data,
      count: typeof j.count === "number" ? j.count : j.data.length,
      warnings: Array.isArray(j.warnings) ? j.warnings : undefined,
    };
    let skillmpMeta:
      | {
          page: number;
          limit: number;
          hasMore: boolean;
          mode?: string;
          total?: number;
          totalPages?: number;
          totalIsExact?: boolean;
        }
      | undefined;
    const sm = j.skillmp_meta;
    if (sm && typeof sm === "object") {
      const hasM = typeof sm.has_more === "boolean";
      const hasP = typeof sm.page === "number";
      if (hasM || hasP) {
        skillmpMeta = {
          page: typeof sm.page === "number" ? sm.page : 1,
          limit: typeof sm.limit === "number" ? sm.limit : 40,
          hasMore: sm.has_more === true,
          mode: typeof sm.mode === "string" ? sm.mode : undefined,
          total: typeof sm.total === "number" ? sm.total : undefined,
          totalPages: typeof sm.total_pages === "number" ? sm.total_pages : undefined,
          totalIsExact: sm.total_is_exact === true,
        };
      }
    }
    let clawhubMeta:
      | {
          hasMore: boolean;
          nextCursor?: string | null;
          limit: number;
          mode?: string;
          sort?: string;
          searchMode?: string;
        }
      | undefined;
    const ch = j.clawhub_meta;
    if (ch && typeof ch === "object" && typeof ch.has_more === "boolean") {
      clawhubMeta = {
        hasMore: ch.has_more === true,
        nextCursor: typeof ch.next_cursor === "string" ? ch.next_cursor : undefined,
        limit: typeof ch.limit === "number" ? ch.limit : 48,
        mode: typeof ch.mode === "string" ? ch.mode : undefined,
        sort: typeof ch.sort === "string" ? ch.sort : undefined,
        searchMode: typeof ch.search_mode === "string" ? ch.search_mode : undefined,
      };
    }
    if (skillmpMeta || clawhubMeta || j.append_only === true) {
      return {
        ...base,
        ...(skillmpMeta ? { skillmpMeta } : {}),
        ...(clawhubMeta ? { clawhubMeta } : {}),
        appendOnly: j.append_only === true,
      };
    }
    return base;
  } catch {
    return null;
  }
}

export async function postMarketInstall(body: {
  source: MarketSource;
  item_id: string;
}): Promise<boolean> {
  try {
    const r = await fetch(`${API_PREFIX}/api/market/install`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...sessionDbmsAuthHeaders() },
      body: JSON.stringify({ source: body.source, item_id: body.item_id }),
    });
    const j = (await r.json()) as { ok?: boolean };
    return r.ok && j.ok === true;
  } catch {
    return false;
  }
}

export async function postMarketUninstall(body: {
  source: MarketSource;
  item_id: string;
}): Promise<boolean> {
  try {
    const r = await fetch(`${API_PREFIX}/api/market/uninstall`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...sessionDbmsAuthHeaders() },
      body: JSON.stringify({ source: body.source, item_id: body.item_id }),
    });
    const j = (await r.json()) as { ok?: boolean };
    return r.ok && j.ok === true;
  } catch {
    return false;
  }
}

function _parseApiErrorMessage(_r: Response, text: string): string {
  try {
    const j = JSON.parse(text) as { error?: { message?: string } };
    if (j.error && typeof j.error.message === "string") return j.error.message;
  } catch {
    /* ignore */
  }
  return `HTTP ${_r.status}`;
}

/** POST /api/market/user-items — Clawhub / SkillMp 工作区自定义条目 */
export async function postMarketUserItem(body: {
  source: "clawhub" | "skillmp";
  name: string;
  description?: string;
  item_id?: string;
}): Promise<{ ok: true; data: { item_id: string; name: string; description: string } } | { ok: false; message: string }> {
  try {
    const r = await fetch(`${API_PREFIX}/api/market/user-items`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...sessionDbmsAuthHeaders() },
      body: JSON.stringify(body),
    });
    const text = await r.text();
    let j: { ok?: boolean; data?: { item_id: string; name: string; description: string }; error?: { message?: string } };
    try {
      j = JSON.parse(text) as typeof j;
    } catch {
      return { ok: false, message: r.ok ? "市场接口返回非 JSON" : `HTTP ${r.status}` };
    }
    if (!r.ok || !j.ok || !j.data) return { ok: false, message: _parseApiErrorMessage(r, text) };
    return { ok: true, data: j.data };
  } catch {
    return { ok: false, message: "网络错误" };
  }
}

/** PATCH /api/market/user-items */
export async function patchMarketUserItem(body: {
  source: "clawhub" | "skillmp";
  item_id: string;
  name?: string;
  description?: string;
}): Promise<{ ok: true } | { ok: false; message: string }> {
  try {
    const r = await fetch(`${API_PREFIX}/api/market/user-items`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json", ...sessionDbmsAuthHeaders() },
      body: JSON.stringify(body),
    });
    const text = await r.text();
    let j: { ok?: boolean };
    try {
      j = JSON.parse(text) as typeof j;
    } catch {
      return { ok: false, message: r.ok ? "市场接口返回非 JSON" : `HTTP ${r.status}` };
    }
    if (!r.ok || !j.ok) return { ok: false, message: _parseApiErrorMessage(r, text) };
    return { ok: true };
  } catch {
    return { ok: false, message: "网络错误" };
  }
}

/** DELETE /api/market/user-items */
export async function deleteMarketUserItem(body: {
  source: "clawhub" | "skillmp";
  item_id: string;
}): Promise<{ ok: true } | { ok: false; message: string }> {
  try {
    const r = await fetch(`${API_PREFIX}/api/market/user-items`, {
      method: "DELETE",
      headers: { "Content-Type": "application/json", ...sessionDbmsAuthHeaders() },
      body: JSON.stringify(body),
    });
    const text = await r.text();
    let j: { ok?: boolean };
    try {
      j = JSON.parse(text) as typeof j;
    } catch {
      return { ok: false, message: r.ok ? "市场接口返回非 JSON" : `HTTP ${r.status}` };
    }
    if (!r.ok || !j.ok) return { ok: false, message: _parseApiErrorMessage(r, text) };
    return { ok: true };
  } catch {
    return { ok: false, message: "网络错误" };
  }
}

/** GET /api/second-level-skills — 二级技能列表 */
export async function fetchSecondLevelSkills(): Promise<SecondLevelSkillMeta[] | null> {
  try {
    const r = await fetch(`${API_PREFIX}/api/second-level-skills`);
    if (!r.ok) return null;
    const j = (await r.json()) as { data?: SecondLevelSkillMeta[] };
    return Array.isArray(j.data) ? j.data : null;
  } catch {
    return null;
  }
}

/** GET /api/second-level-skills/{id} — 含 SKILL.md 全文 */
export async function fetchSecondLevelSkill(id: string): Promise<SecondLevelSkillDetail | null> {
  try {
    const r = await fetch(`${API_PREFIX}/api/second-level-skills/${encodeURIComponent(id)}`);
    if (!r.ok) return null;
    return (await r.json()) as SecondLevelSkillDetail;
  } catch {
    return null;
  }
}

/** POST /api/second-level-skills — 新建 */
export async function createSecondLevelSkill(body: {
  name: string;
  description?: string;
  content?: string;
}): Promise<SecondLevelSkillMeta | null> {
  try {
    const r = await fetch(`${API_PREFIX}/api/second-level-skills`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...sessionDbmsAuthHeaders() },
      body: JSON.stringify(body),
    });
    if (!r.ok) return null;
    return (await r.json()) as SecondLevelSkillMeta;
  } catch {
    return null;
  }
}

/** PATCH /api/second-level-skills/{id} */
export async function patchSecondLevelSkill(
  id: string,
  body: { name?: string; description?: string | null; content?: string },
): Promise<SecondLevelSkillMeta | null> {
  try {
    const r = await fetch(`${API_PREFIX}/api/second-level-skills/${encodeURIComponent(id)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json", ...sessionDbmsAuthHeaders() },
      body: JSON.stringify(body),
    });
    if (!r.ok) return null;
    return (await r.json()) as SecondLevelSkillMeta;
  } catch {
    return null;
  }
}

/** DELETE /api/second-level-skills/{id} */
export async function deleteSecondLevelSkill(id: string): Promise<boolean> {
  try {
    const r = await fetch(`${API_PREFIX}/api/second-level-skills/${encodeURIComponent(id)}`, {
      method: "DELETE",
      headers: { ...sessionDbmsAuthHeaders() },
    });
    const j = (await r.json()) as { ok?: boolean };
    return r.ok && j.ok === true;
  } catch {
    return false;
  }
}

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

export async function createWorkspaceRoot(payload: {
  label?: string;
  path: string;
}): Promise<WorkspaceRootInfo> {
  const r = await fetch(`${API_PREFIX}/api/workspace/roots`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const text = await r.text();
  if (!r.ok) throw new Error(text || `HTTP ${r.status}`);
  const j = JSON.parse(text) as { root?: WorkspaceRootInfo };
  if (!j.root) throw new Error("创建资料目录失败：接口未返回 root");
  return j.root;
}

export async function deleteWorkspaceRoot(rootId: string): Promise<void> {
  const r = await fetch(`${API_PREFIX}/api/workspace/roots/${encodeURIComponent(rootId)}`, {
    method: "DELETE",
  });
  const text = await r.text();
  if (!r.ok) throw new Error(text || `HTTP ${r.status}`);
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
  /** 语义检索且 LLM 排序成功时存在 */
  relevance_score?: number;
  reason?: string;
};

/** POST /api/workspace/search/semantic-rank 与 quick 响应中的候选行 */
export type SemanticSearchCandidateRow = {
  abs_path: string;
  rel_posix: string;
  name: string;
  size: number;
  mtime: number;
};

export type WorkspaceSearchOptions = {
  /** ``file``: 仅文件名；``path``: 完整相对路径（含目录） */
  scope?: "file" | "path";
  /** ``auto``: 含 ``*?[]`` 时用通配；否则子串/多词；``substring`` 强制子串；``glob`` 强制通配 */
  style?: "auto" | "substring" | "glob";
  /** 调用大模型：先粗筛候选、读摘要再排序；失败时降级为按时间排序的候选列表 */
  semantic?: boolean;
  /** 仅粗筛 + 候选列表，不调用 LLM（随后应调用 ``fetchWorkspaceSemanticRank``） */
  semanticQuick?: boolean;
  /** 包含大于 50MB 的文件 */
  includeLarge?: boolean;
  /** 根为家目录时仅扫 Desktop/Documents 等常用子目录 */
  commonDirsOnly?: boolean;
  /** 逗号分隔扩展名（无点），如 ``pdf,md``；与后端允许集合求交 */
  exts?: string;
  /** 覆盖本次排序所用模型（服务端支持时） */
  rerankModel?: string;
  /** 为 true 时粗筛仅用输入原词，不调用大模型做关键词发散 */
  semanticLiteral?: boolean;
  signal?: AbortSignal;
};

export async function fetchWorkspaceSearch(
  q: string,
  rootId: string = "workspace",
  opts?: WorkspaceSearchOptions,
): Promise<{
  data: WorkspaceSearchHit[];
  truncated: boolean;
  scanned: number;
  root: string;
  scope?: string;
  style?: string;
  semantic?: boolean;
  ranked_by_ai?: boolean;
  candidate_count?: number;
  semantic_warning?: string;
  rank_pending?: boolean;
  candidates?: SemanticSearchCandidateRow[];
  semantic_expansion?: string[];
  semantic_expansion_warning?: string;
}> {
  const params = new URLSearchParams({ q, root: rootId });
  if (opts?.scope) params.set("scope", opts.scope);
  if (opts?.style) params.set("style", opts.style);
  if (opts?.semantic) params.set("semantic", "true");
  if (opts?.semanticQuick) params.set("semantic_quick", "true");
  if (opts?.includeLarge) params.set("include_large", "true");
  if (opts?.commonDirsOnly) params.set("common_dirs_only", "true");
  if (opts?.exts) params.set("exts", opts.exts);
  if (opts?.rerankModel) params.set("rerank_model", opts.rerankModel);
  if (opts?.semanticLiteral) params.set("semantic_literal", "true");
  const r = await fetch(`${API_PREFIX}/api/workspace/search?${params.toString()}`, {
    headers: { ...sessionDbmsAuthHeaders() },
    signal: opts?.signal,
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  return (await r.json()) as {
    data: WorkspaceSearchHit[];
    truncated: boolean;
    scanned: number;
    root: string;
    scope?: string;
    style?: string;
    semantic?: boolean;
    ranked_by_ai?: boolean;
    candidate_count?: number;
    semantic_warning?: string;
    rank_pending?: boolean;
    candidates?: SemanticSearchCandidateRow[];
    semantic_expansion?: string[];
    semantic_expansion_warning?: string;
  };
}

export async function fetchWorkspaceSemanticRank(
  q: string,
  rootId: string,
  candidates: SemanticSearchCandidateRow[],
  opts?: { rerankModel?: string; signal?: AbortSignal },
): Promise<{
  data: WorkspaceSearchHit[];
  truncated: boolean;
  scanned: number;
  root: string;
  semantic?: boolean;
  ranked_by_ai?: boolean;
  candidate_count?: number;
  semantic_warning?: string;
}> {
  const r = await fetch(`${API_PREFIX}/api/workspace/search/semantic-rank`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...sessionDbmsAuthHeaders(),
    },
    body: JSON.stringify({
      q,
      root: rootId,
      candidates,
      ...(opts?.rerankModel ? { rerank_model: opts.rerankModel } : {}),
    }),
    signal: opts?.signal,
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  return (await r.json()) as {
    data: WorkspaceSearchHit[];
    truncated: boolean;
    scanned: number;
    root: string;
    semantic?: boolean;
    ranked_by_ai?: boolean;
    candidate_count?: number;
    semantic_warning?: string;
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

export type LibraryStatus = "active" | "archived" | "deleted";

export type LibraryRecord = {
  file_id: string;
  filename: string;
  display_name: string;
  path: string;
  mime: string;
  size: number;
  sha256: string;
  created_at: string;
  updated_at: string;
  tags: string[];
  category?: string | null;
  source?: string | null;
  notes?: string | null;
  status: LibraryStatus;
  archived_at?: string | null;
  deleted_at?: string | null;
  purge_after?: string | null;
  extracted_text_path?: string | null;
  preview: string;
  snippet?: string;
  absolute_path?: string | null;
  absolute_extracted_text_path?: string | null;
};

export type LibraryListResponse = {
  data: LibraryRecord[];
  total: number;
  limit?: number;
  offset?: number;
};

export type LibrarySnapshotRecord = {
  snapshot_id: string;
  created_at: string;
  library_root: string;
  snapshot_path: string;
  record_count: number;
  active_count: number;
  archived_count: number;
  deleted_count: number;
  restored_at?: string | null;
};

export async function fetchLibraryFiles(opts?: {
  includeArchived?: boolean;
  includeDeleted?: boolean;
  limit?: number;
  offset?: number;
}): Promise<LibraryListResponse> {
  const q = new URLSearchParams();
  if (opts?.includeArchived) q.set("include_archived", "true");
  if (opts?.includeDeleted) q.set("include_deleted", "true");
  if (opts?.limit != null) q.set("limit", String(opts.limit));
  if (opts?.offset != null) q.set("offset", String(opts.offset));
  const suffix = q.toString() ? `?${q.toString()}` : "";
  const r = await fetch(`${API_PREFIX}/api/library${suffix}`, {
    headers: { ...sessionDbmsAuthHeaders() },
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  return (await r.json()) as LibraryListResponse;
}

export async function searchLibraryFiles(payload: {
  query?: string;
  tags?: string[] | string;
  category?: string;
  includeArchived?: boolean;
  includeDeleted?: boolean;
  limit?: number;
  offset?: number;
  /** 默认 true：元数据（文件名等）支持轻微拼写差异；设为 false 则仅子串/多词精确包含 */
  fuzzy?: boolean;
}): Promise<LibraryListResponse> {
  const r = await fetch(`${API_PREFIX}/api/library/search`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...sessionDbmsAuthHeaders() },
    body: JSON.stringify(payload),
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  return (await r.json()) as LibraryListResponse;
}

export async function uploadLibraryFiles(
  files: File[],
  meta?: {
    tags?: string[] | string;
    category?: string;
    source?: string;
    notes?: string;
    displayName?: string;
  },
): Promise<LibraryRecord[]> {
  const fd = new FormData();
  for (const file of files) fd.append("files", file);
  if (meta?.tags !== undefined) {
    fd.append(
      "tags",
      Array.isArray(meta.tags) ? JSON.stringify(meta.tags) : String(meta.tags),
    );
  }
  if (meta?.category) fd.append("category", meta.category);
  if (meta?.source) fd.append("source", meta.source);
  if (meta?.notes) fd.append("notes", meta.notes);
  if (meta?.displayName) fd.append("display_name", meta.displayName);
  const r = await fetch(`${API_PREFIX}/api/library`, {
    method: "POST",
    headers: { ...sessionDbmsAuthHeaders() },
    body: fd,
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  const j = (await r.json()) as { data?: LibraryRecord[] };
  return j.data ?? [];
}

export async function importLibrarySourceFile(payload: {
  root: string;
  path: string;
  display_name?: string;
  tags?: string[] | string;
  category?: string;
  notes?: string;
  source?: string;
}): Promise<LibraryRecord> {
  const r = await fetch(`${API_PREFIX}/api/library/import`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...sessionDbmsAuthHeaders() },
    body: JSON.stringify(payload),
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  return (await r.json()) as LibraryRecord;
}

export async function fetchLibraryFileContent(fileId: string): Promise<string> {
  const r = await fetch(`${API_PREFIX}/api/library/${encodeURIComponent(fileId)}/content`, {
    headers: { ...sessionDbmsAuthHeaders() },
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  const j = (await r.json()) as { content?: string };
  return typeof j.content === "string" ? j.content : "";
}

export async function downloadLibraryFile(fileId: string): Promise<Blob> {
  const r = await fetch(`${API_PREFIX}/api/library/${encodeURIComponent(fileId)}/download`, {
    headers: { ...sessionDbmsAuthHeaders() },
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  return await r.blob();
}

async function postLibraryMutation(path: string, method: "POST" | "DELETE"): Promise<LibraryRecord> {
  const r = await fetch(`${API_PREFIX}${path}`, {
    method,
    headers: { ...sessionDbmsAuthHeaders() },
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  return (await r.json()) as LibraryRecord;
}

export async function archiveLibraryFile(fileId: string): Promise<LibraryRecord> {
  return postLibraryMutation(`/api/library/${encodeURIComponent(fileId)}/archive`, "POST");
}

export async function unarchiveLibraryFile(fileId: string): Promise<LibraryRecord> {
  return postLibraryMutation(`/api/library/${encodeURIComponent(fileId)}/unarchive`, "POST");
}

export async function deleteLibraryFile(fileId: string): Promise<LibraryRecord> {
  return postLibraryMutation(`/api/library/${encodeURIComponent(fileId)}`, "DELETE");
}

export async function updateLibraryFileMetadata(
  fileId: string,
  payload: {
    tags?: string[] | string;
    category?: string;
    source?: string;
    notes?: string;
    display_name?: string;
  },
): Promise<LibraryRecord> {
  const r = await fetch(`${API_PREFIX}/api/library/${encodeURIComponent(fileId)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", ...sessionDbmsAuthHeaders() },
    body: JSON.stringify(payload),
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  return (await r.json()) as LibraryRecord;
}

export async function createLibrarySnapshot(): Promise<LibrarySnapshotRecord> {
  const r = await fetch(`${API_PREFIX}/api/library/snapshots`, {
    method: "POST",
    headers: { ...sessionDbmsAuthHeaders() },
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  return (await r.json()) as LibrarySnapshotRecord;
}

export async function fetchLibrarySnapshots(): Promise<{ data: LibrarySnapshotRecord[]; total: number }> {
  const r = await fetch(`${API_PREFIX}/api/library/snapshots`, {
    headers: { ...sessionDbmsAuthHeaders() },
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  return (await r.json()) as { data: LibrarySnapshotRecord[]; total: number };
}

export async function restoreLibrarySnapshot(snapshotId: string): Promise<LibrarySnapshotRecord> {
  const r = await fetch(`${API_PREFIX}/api/library/snapshots/${encodeURIComponent(snapshotId)}/restore`, {
    method: "POST",
    headers: { ...sessionDbmsAuthHeaders() },
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  return (await r.json()) as LibrarySnapshotRecord;
}

export async function deleteLibrarySnapshot(snapshotId: string): Promise<LibrarySnapshotRecord> {
  const r = await fetch(`${API_PREFIX}/api/library/snapshots/${encodeURIComponent(snapshotId)}`, {
    method: "DELETE",
    headers: { ...sessionDbmsAuthHeaders() },
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  return (await r.json()) as LibrarySnapshotRecord;
}

export type DesktopOrganizeRuleSet = {
  byTopic?: boolean;
  byTime?: boolean;
  autoTag?: boolean;
};

export type DesktopOrganizeOperation = {
  op: "mkdir" | "move" | "rename";
  path?: string | null;
  source?: string | null;
  destination?: string | null;
  reason?: string | null;
};

export type DesktopOrganizePlan = {
  plan_id: string;
  created_at: string;
  desktop_root: string;
  summary: string;
  rules: DesktopOrganizeRuleSet;
  operations: DesktopOrganizeOperation[];
  entry_names: string[];
  status: "draft" | "applied";
  snapshot_id?: string | null;
};

export type DesktopSnapshotRecord = {
  snapshot_id: string;
  plan_id: string;
  created_at: string;
  desktop_root: string;
  summary: string;
  operations: DesktopOrganizeOperation[];
  restored_at?: string | null;
  entry_count: number;
  operation_count: number;
  entries?: Array<{
    path: string;
    type: "file" | "dir";
    size?: number | null;
    mtime: number;
  }>;
};

export type DesktopOrganizeStatus = {
  available: boolean;
  desktop_root: string | null;
  reason?: string | null;
  top_level_count: number;
  top_level_truncated?: boolean;
  last_snapshot?: DesktopSnapshotRecord | null;
};

export async function fetchDesktopOrganizeStatus(): Promise<DesktopOrganizeStatus> {
  const r = await fetch(`${API_PREFIX}/api/desktop-organize/status`, {
    headers: { ...sessionDbmsAuthHeaders() },
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  return (await r.json()) as DesktopOrganizeStatus;
}

export async function createDesktopOrganizePlan(
  rules: DesktopOrganizeRuleSet,
): Promise<DesktopOrganizePlan> {
  const r = await fetch(`${API_PREFIX}/api/desktop-organize/plan`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...sessionDbmsAuthHeaders() },
    body: JSON.stringify({ rules }),
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  return (await r.json()) as DesktopOrganizePlan;
}

function _looksLikeDesktopOrganizePlan(x: unknown): x is DesktopOrganizePlan {
  if (!x || typeof x !== "object") return false;
  const o = x as Record<string, unknown>;
  return (
    typeof o.plan_id === "string" &&
    o.plan_id.length > 0 &&
    Array.isArray(o.operations) &&
    typeof o.summary === "string"
  );
}

export type DesktopOrganizePlanStreamEvent =
  | { type: "progress"; text: string }
  | { type: "delta"; text: string }
  | { type: "thinking"; text: string }
  | { type: "done"; plan: DesktopOrganizePlan }
  | { type: "error"; message: string; code?: string };

function _parseDesktopOrganizePlanSsePayload(payload: string): DesktopOrganizePlanStreamEvent | "[DONE]" | null {
  const trimmed = payload.trim();
  if (trimmed === "[DONE]") return "[DONE]";
  if (!trimmed) return null;
  try {
    const o = JSON.parse(trimmed) as Record<string, unknown>;
    const ty = o.type;
    if (ty === "progress" && typeof o.text === "string") {
      return { type: "progress", text: o.text };
    }
    if (ty === "delta" && typeof o.text === "string") {
      return { type: "delta", text: o.text };
    }
    if (ty === "thinking" && typeof o.text === "string") {
      return { type: "thinking", text: o.text };
    }
    if (ty === "done" && o.plan && typeof o.plan === "object") {
      return { type: "done", plan: o.plan as DesktopOrganizePlan };
    }
    if (ty === "error" && typeof o.message === "string") {
      return {
        type: "error",
        message: o.message,
        ...(typeof o.code === "string" ? { code: o.code } : {}),
      };
    }
  } catch {
    /* ignore malformed line */
  }
  return null;
}

function* _yieldDesktopOrganizePlanSseBlock(block: string): Generator<DesktopOrganizePlanStreamEvent | "[DONE]", void> {
  for (const line of block.split("\n")) {
    const t = line.trim();
    if (!t.startsWith("data:")) continue;
    const payload = t.slice(5).trim();
    const parsed = _parseDesktopOrganizePlanSsePayload(payload);
    if (parsed === "[DONE]") {
      yield "[DONE]";
      return;
    }
    if (parsed) yield parsed;
  }
}

/** 流式：POST /api/desktop-organize/plan?stream=1 + Accept: text/event-stream；若服务端回 JSON（代理剥 Accept）则整段解析为 plan。 */
export async function* streamDesktopOrganizePlan(
  rules: DesktopOrganizeRuleSet,
  opts?: { signal?: AbortSignal },
): AsyncGenerator<DesktopOrganizePlanStreamEvent> {
  const r = await fetch(`${API_PREFIX}/api/desktop-organize/plan?stream=1`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
      ...sessionDbmsAuthHeaders(),
    },
    body: JSON.stringify({ rules }),
    cache: "no-store",
    signal: opts?.signal,
  });
  if (!r.ok || !r.body) {
    const t = await r.text().catch(() => "");
    throw new Error(t || `HTTP ${r.status}`);
  }
  const ct = (r.headers.get("content-type") || "").toLowerCase();
  // 部分代理会剥掉 Accept，服务端走 JSON 分支；若仍按 SSE 读则永远收不到 done
  if (ct.includes("application/json") && !ct.includes("text/event-stream")) {
    const j = (await r.json()) as Record<string, unknown>;
    if (j && typeof j.error === "object" && j.error !== null) {
      const err = j.error as { message?: string };
      throw new Error(typeof err.message === "string" ? err.message : "请求失败");
    }
    if (_looksLikeDesktopOrganizePlan(j)) {
      yield { type: "done", plan: j };
      return;
    }
    throw new Error("服务器返回了 JSON，但不是有效的桌面整理计划");
  }

  const reader = r.body.getReader();
  const dec = new TextDecoder();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (value) buffer += dec.decode(value, { stream: true });
    if (done) buffer += dec.decode();
    const parts = buffer.split("\n\n");
    buffer = parts.pop() ?? "";
    for (const block of parts) {
      for (const ev of _yieldDesktopOrganizePlanSseBlock(block)) {
        if (ev === "[DONE]") return;
        yield ev;
      }
    }
    if (done) {
      for (const line of buffer.split("\n")) {
        const trimmed = line.trim();
        if (!trimmed.startsWith("data:")) continue;
        const payload = trimmed.slice(5).trim();
        const parsed = _parseDesktopOrganizePlanSsePayload(payload);
        if (parsed === "[DONE]") return;
        if (parsed) yield parsed;
      }
      break;
    }
  }
}

export async function applyDesktopOrganizePlan(planId: string): Promise<{
  plan: DesktopOrganizePlan;
  snapshot: DesktopSnapshotRecord | null;
  already_applied: boolean;
}> {
  const r = await fetch(`${API_PREFIX}/api/desktop-organize/apply`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...sessionDbmsAuthHeaders() },
    body: JSON.stringify({ plan_id: planId }),
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  return (await r.json()) as {
    plan: DesktopOrganizePlan;
    snapshot: DesktopSnapshotRecord | null;
    already_applied: boolean;
  };
}

export async function fetchDesktopOrganizeSnapshots(): Promise<{
  data: DesktopSnapshotRecord[];
  total: number;
}> {
  const r = await fetch(`${API_PREFIX}/api/desktop-organize/snapshots`, {
    headers: { ...sessionDbmsAuthHeaders() },
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  return (await r.json()) as { data: DesktopSnapshotRecord[]; total: number };
}

export async function restoreDesktopOrganizeSnapshot(snapshotId: string): Promise<{
  snapshot: DesktopSnapshotRecord;
  plan: DesktopOrganizePlan;
}> {
  const r = await fetch(
    `${API_PREFIX}/api/desktop-organize/snapshots/${encodeURIComponent(snapshotId)}/restore`,
    {
      method: "POST",
      headers: { ...sessionDbmsAuthHeaders() },
    },
  );
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  return (await r.json()) as { snapshot: DesktopSnapshotRecord; plan: DesktopOrganizePlan };
}

export async function deleteDesktopOrganizeSnapshot(snapshotId: string): Promise<{
  snapshot: DesktopSnapshotRecord;
  plan: DesktopOrganizePlan | null;
}> {
  const r = await fetch(
    `${API_PREFIX}/api/desktop-organize/snapshots/${encodeURIComponent(snapshotId)}`,
    {
      method: "DELETE",
      headers: { ...sessionDbmsAuthHeaders() },
    },
  );
  if (!r.ok) {
    const t = await r.text();
    throw new Error(t || `HTTP ${r.status}`);
  }
  return (await r.json()) as { snapshot: DesktopSnapshotRecord; plan: DesktopOrganizePlan | null };
}

// --- DBMS (optional PostgreSQL admin) ---

function _dbmsJsonError(json: unknown, fallback: string): string {
  if (!json || typeof json !== "object") return fallback;
  const err = (json as { error?: { message?: string } }).error?.message;
  return typeof err === "string" && err.trim() ? err : fallback;
}

export async function dbmsLogin(username: string, password: string): Promise<DbmsLoginPayload> {
  const r = await fetch(`${API_PREFIX}/api/dbms/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  let json: unknown;
  try {
    json = await r.json();
  } catch {
    throw new Error(`登录失败：HTTP ${r.status}`);
  }
  if (!r.ok || !(json as { ok?: boolean }).ok) {
    throw new Error(_dbmsJsonError(json, "登录失败"));
  }
  return (json as { data: DbmsLoginPayload }).data;
}

export async function dbmsLogout(token: string): Promise<void> {
  await fetch(`${API_PREFIX}/api/dbms/auth/logout`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
  });
}

export async function dbmsRefreshToken(token: string): Promise<DbmsLoginPayload> {
  const r = await fetch(`${API_PREFIX}/api/dbms/auth/refresh`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
  });
  const json = await r.json();
  if (!r.ok || !(json as { ok?: boolean }).ok) {
    throw new Error(_dbmsJsonError(json, "刷新令牌失败"));
  }
  return (json as { data: DbmsLoginPayload }).data;
}

export async function dbmsChangePassword(
  oldPassword: string,
  newPassword: string,
  token: string,
): Promise<void> {
  const r = await fetch(`${API_PREFIX}/api/dbms/users/change-password`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify({ old_password: oldPassword, new_password: newPassword }),
  });
  const json = await r.json();
  if (!r.ok || !(json as { ok?: boolean }).ok) {
    throw new Error(_dbmsJsonError(json, "修改密码失败"));
  }
}

export async function dbmsFetchLoginLogs(
  page: number,
  size: number,
  token: string,
  username?: string,
): Promise<DbmsLoginLogsPayload> {
  const params = new URLSearchParams({ page: String(page), size: String(size) });
  if (username) params.set("username", username);
  const r = await fetch(`${API_PREFIX}/api/dbms/audit/login-logs?${params}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  const json = await r.json();
  if (!r.ok || !(json as { ok?: boolean }).ok) {
    throw new Error(_dbmsJsonError(json, "读取审计日志失败"));
  }
  return (json as { data: DbmsLoginLogsPayload }).data;
}

export async function dbmsPublicRegister(payload: {
  username: string;
  password: string;
  email?: string;
  nickname?: string;
}): Promise<void> {
  const r = await fetch(`${API_PREFIX}/api/dbms/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const json = await r.json();
  if (!r.ok || !(json as { ok?: boolean }).ok) {
    throw new Error(_dbmsJsonError(json, "注册失败"));
  }
}

export async function dbmsListUsers(
  token: string,
  page: number = 1,
  size: number = 50,
): Promise<DbmsUsersListPayload> {
  const params = new URLSearchParams({ page: String(page), size: String(size) });
  const r = await fetch(`${API_PREFIX}/api/dbms/users?${params}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  const json = await r.json();
  if (!r.ok || !(json as { ok?: boolean }).ok) {
    throw new Error(_dbmsJsonError(json, "读取用户列表失败"));
  }
  return (json as { data: DbmsUsersListPayload }).data;
}

export async function dbmsCreateUser(
  token: string,
  payload: {
    username: string;
    password: string;
    role?: "admin" | "user";
    status?: "active" | "disabled";
    email?: string;
    nickname?: string;
    plan_tier?: string;
  },
): Promise<void> {
  const r = await fetch(`${API_PREFIX}/api/dbms/users`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify(payload),
  });
  const json = await r.json();
  if (!r.ok || !(json as { ok?: boolean }).ok) {
    throw new Error(_dbmsJsonError(json, "创建用户失败"));
  }
}

export async function dbmsSetUserStatus(
  token: string,
  username: string,
  status: "active" | "disabled",
): Promise<void> {
  const enc = encodeURIComponent(username);
  const r = await fetch(`${API_PREFIX}/api/dbms/users/${enc}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify({ status }),
  });
  const json = await r.json();
  if (!r.ok || !(json as { ok?: boolean }).ok) {
    throw new Error(_dbmsJsonError(json, "更新用户状态失败"));
  }
}

export async function dbmsListDevices(token: string): Promise<{ items: DbmsDeviceRow[] }> {
  const r = await fetch(`${API_PREFIX}/api/dbms/devices`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  const json = await r.json();
  if (!r.ok || !(json as { ok?: boolean }).ok) {
    throw new Error(_dbmsJsonError(json, "读取设备失败"));
  }
  return (json as { data: { items: DbmsDeviceRow[] } }).data;
}

export async function dbmsCreateDevice(
  token: string,
  payload: { device_type: string; device_name: string; mount_path: string; is_shared?: boolean; owner_user_id?: string },
): Promise<{ device_id: string }> {
  const r = await fetch(`${API_PREFIX}/api/dbms/devices`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify(payload),
  });
  const json = await r.json();
  if (!r.ok || !(json as { ok?: boolean }).ok) {
    throw new Error(_dbmsJsonError(json, "创建设备失败"));
  }
  return (json as { data: { device_id: string } }).data;
}

export async function dbmsDeleteDevice(token: string, deviceId: string): Promise<void> {
  const enc = encodeURIComponent(deviceId);
  const r = await fetch(`${API_PREFIX}/api/dbms/devices/${enc}`, {
    method: "DELETE",
    headers: { Authorization: `Bearer ${token}` },
  });
  const json = await r.json();
  if (!r.ok || !(json as { ok?: boolean }).ok) {
    throw new Error(_dbmsJsonError(json, "删除设备失败"));
  }
}

export async function dbmsListSessions(
  token: string,
  page: number = 1,
  size: number = 20,
): Promise<{ items: DbmsSessionRow[]; total: number; page: number; size: number }> {
  const params = new URLSearchParams({ page: String(page), size: String(size) });
  const r = await fetch(`${API_PREFIX}/api/dbms/sessions?${params}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  const json = await r.json();
  if (!r.ok || !(json as { ok?: boolean }).ok) {
    throw new Error(_dbmsJsonError(json, "读取会话失败"));
  }
  return (json as { data: { items: DbmsSessionRow[]; total: number; page: number; size: number } }).data;
}

export async function dbmsGetSession(token: string, sessionId: string): Promise<DbmsSessionRow> {
  const enc = encodeURIComponent(sessionId);
  const r = await fetch(`${API_PREFIX}/api/dbms/sessions/${enc}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  const json = await r.json();
  if (!r.ok || !(json as { ok?: boolean }).ok) {
    throw new Error(_dbmsJsonError(json, "读取会话失败"));
  }
  return (json as { data: DbmsSessionRow }).data;
}

export async function dbmsListSessionRuns(
  token: string,
  sessionId: string,
  page: number = 1,
  size: number = 30,
): Promise<{ items: DbmsChatRunRow[]; total: number; page: number; size: number }> {
  const enc = encodeURIComponent(sessionId);
  const params = new URLSearchParams({ page: String(page), size: String(size) });
  const r = await fetch(`${API_PREFIX}/api/dbms/sessions/${enc}/runs?${params}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  const json = await r.json();
  if (!r.ok || !(json as { ok?: boolean }).ok) {
    throw new Error(_dbmsJsonError(json, "读取会话 Runs 失败"));
  }
  return (json as { data: { items: DbmsChatRunRow[]; total: number; page: number; size: number } }).data;
}

// ===== Task 19: Runtime Config API =====

/** Provider info from backend (masked, no api_key) */
export type ProviderInfo = {
  configured: boolean;
  api_base?: string | null;
};

/** MCP server info from config */
export type MCPServerInfo = {
  name: string;
  type: "stdio" | "sse" | "streamableHttp";
  enabled: boolean;
};

/** Meta info about config */
export type ConfigMeta = {
  config_path: string;
  restart_required_fields: string[];
};

/** Agent 配置 */
export type AgentsConfig = {
  provider: string;
  model: string;
  workspace: string;
  temperature: number;
  max_tokens: number;
  timezone: string;
  context_window_tokens: number;
  max_tool_results: number;
  max_iterations: number;
  retry_mode: string;
};

/** API 配置 */
export type ApiConfig = {
  port: number;
  host: string;
  timeout: number;
};

/** DBMS 配置 */
export type DbmsConfig = {
  enabled: boolean;
  ui_auth_scope: string;
  require_auth_for_chat: boolean;
};

/** MCP 配置 */
export type McpConfig = {
  servers: MCPServerInfo[];
};

export type ConfigResponse = {
  meta: ConfigMeta;
  agents: AgentsConfig;
  api: ApiConfig;
  providers: Record<string, ProviderInfo>;
  dbms: DbmsConfig;
  mcp: McpConfig;
  tools?: {
    mcp_servers?: Record<string, { enabled: boolean }>;
    disabled_skills?: string[];
  };
  storage?: {
    assets_roots?: string[];
  };
};

/** 可编辑的配置节 */
export type ConfigEditableSection = "agents" | "api" | "providers" | "dbms" | "tools" | "storage";

export type ConfigPayload = {
  agents?: Partial<AgentsConfig>;
  api?: Partial<ApiConfig>;
  providers?: Record<string, { api_key?: string }>;
  dbms?: Partial<DbmsConfig>;
  tools?: {
    disabled_skills?: string[];
  };
  storage?: {
    assets_roots?: string[];
  };
};

export async function fetchConfig(): Promise<ConfigResponse | null> {
  try {
    const r = await fetch(`${API_PREFIX}/api/config`);
    if (!r.ok) return null;
    const j = await r.json() as { ok?: boolean; data?: ConfigResponse };
    return j.ok ? j.data ?? null : null;
  } catch { return null; }
}

export async function saveConfig(config: ConfigPayload): Promise<{ 
  ok: boolean; 
  success?: boolean;
  requires_restart?: boolean; 
  affected_fields?: string[];
  warnings?: string[];
  message?: string;
  error?: string;
}> {
  try {
    const r = await fetch(`${API_PREFIX}/api/config`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(config),
    });
    if (!r.ok) {
      const text = await r.text();
      return { ok: false, error: text || `HTTP ${r.status}` };
    }
    const j = await r.json() as { 
      ok?: boolean; 
      success?: boolean;
      requires_restart?: boolean; 
      affected_fields?: string[];
      warnings?: string[];
      message?: string;
      error?: string;
    };
    return { 
      ok: j.ok ?? j.success ?? true, 
      success: j.success ?? j.ok ?? true,
      requires_restart: j.requires_restart, 
      affected_fields: j.affected_fields,
      warnings: j.warnings,
      message: j.message,
      error: j.error,
    };
  } catch (e) {
    return { ok: false, error: e instanceof Error ? e.message : "Network error" };
  }
}

// ===== Task 20: Cron Tasks API =====
export type CronTaskSchedule = { display: string };
export type CronTaskPayload = {
  kind: "system_event" | "agent";
  message_preview: string;
  deliver?: boolean;
  channel?: string;
};
export type CronTaskState = {
  next_run_display?: string;
  last_run_display?: string;
  last_status?: "ok" | "error" | "skipped";
  last_error?: string;
  run_history: {
    run_at_display: string;
    status: "ok" | "error" | "skipped";
    duration_ms?: number;
    error?: string;
  }[];
};
export type CronTask = {
  id: string;
  name: string;
  enabled: boolean;
  is_system: boolean;
  schedule: CronTaskSchedule;
  payload: CronTaskPayload;
  state: CronTaskState;
};
export type CronServiceStatus = { enabled: boolean; jobs_count: number };
export type ListCronTasksResponse = { tasks: CronTask[]; service_status: CronServiceStatus };

export async function fetchCronTasks(): Promise<ListCronTasksResponse | null> {
  try {
    const r = await fetch(`${API_PREFIX}/api/cron/tasks`);
    if (!r.ok) return null;
    const j = await r.json() as { ok?: boolean; data?: ListCronTasksResponse };
    return j.ok ? j.data ?? null : null;
  } catch { return null; }
}

export async function enableCronTask(taskId: string, enabled: boolean): Promise<boolean> {
  try {
    const r = await fetch(`${API_PREFIX}/api/cron/tasks/${encodeURIComponent(taskId)}/enable`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ enabled }),
    });
    const j = await r.json() as { ok?: boolean };
    return r.ok && j.ok === true;
  } catch { return false; }
}

export async function deleteCronTask(taskId: string): Promise<{ result: "removed" | "protected" | "not_found" } | null> {
  try {
    const r = await fetch(`${API_PREFIX}/api/cron/tasks/${encodeURIComponent(taskId)}`, { method: "DELETE" });
    if (!r.ok) return null;
    const j = await r.json() as { ok?: boolean; result?: "removed" | "protected" | "not_found" };
    return j.ok ? { result: j.result ?? "removed" } : null;
  } catch { return null; }
}

export async function runCronTask(taskId: string, _async: boolean): Promise<{ success: boolean; error?: string } | null> {
  try {
    const r = await fetch(`${API_PREFIX}/api/cron/tasks/${encodeURIComponent(taskId)}/run`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ async: _async }),
    });
    if (!r.ok) return null;
    const j = await r.json() as { ok?: boolean; success?: boolean; error?: string };
    return j.ok ? { success: j.success ?? true, error: j.error } : null;
  } catch { return null; }
}

export type ToolAccessSnapshotOperation = {
  action?: string;
  source?: string | null;
  dest?: string | null;
  source_exists?: boolean;
  dest_exists?: boolean;
  source_before?: Record<string, unknown> | null;
  dest_before?: Record<string, unknown> | null;
};

export type ToolAccessSnapshot = {
  snapshot_id: string;
  tool_name?: string;
  operation?: string;
  created_at?: string;
  restored_at?: string | null;
  plan_hash?: string;
  operation_count?: number;
  folder_root?: string | null;
  is_folder_organize?: boolean;
  actions?: string[];
  preview_paths?: string[];
  operations?: ToolAccessSnapshotOperation[];
};

export type ToolAccessGrantKind = "local_file_tools" | "local_exec";

export type ToolAccessSessionGrant = {
  grant_id: string;
  kind: ToolAccessGrantKind | string;
  session_key?: string | null;
  roots: string[];
  operations: string[];
  risk_level?: "low" | "medium" | "high" | string;
  created_by?: string | null;
  created_at?: string;
  expires_at?: string | null;
  last_used_at?: string | null;
  status?: string;
};

export type ToolAccessSessionGrantPayload = {
  kind: ToolAccessGrantKind;
  session_key?: string | null;
  roots: string[];
  operations?: string[];
};

export async function decideToolAccessRequest(
  requestId: string,
  approved: boolean,
  options?: { sessionGrant?: ToolAccessSessionGrantPayload | null },
): Promise<boolean> {
  const r = await fetch(`${API_PREFIX}/api/tool-access/requests/${encodeURIComponent(requestId)}/decision`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...sessionDbmsAuthHeaders(),
    },
    body: JSON.stringify({
      approved,
      ...(options?.sessionGrant ? { session_grant: options.sessionGrant } : {}),
    }),
  });
  if (!r.ok) return false;
  const j = await r.json() as { ok?: boolean };
  return j.ok === true;
}

export async function fetchToolAccessGrants(sessionKey?: string | null): Promise<ToolAccessSessionGrant[]> {
  const q = new URLSearchParams();
  if (sessionKey) q.set("session_key", sessionKey);
  const r = await fetch(`${API_PREFIX}/api/tool-access/grants${q.toString() ? `?${q.toString()}` : ""}`, {
    headers: { ...sessionDbmsAuthHeaders() },
  });
  if (!r.ok) return [];
  const j = await r.json() as { ok?: boolean; grants?: ToolAccessSessionGrant[] };
  return j.ok ? j.grants ?? [] : [];
}

export async function createToolAccessGrant(payload: ToolAccessSessionGrantPayload): Promise<ToolAccessSessionGrant | null> {
  const r = await fetch(`${API_PREFIX}/api/tool-access/grants`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...sessionDbmsAuthHeaders(),
    },
    body: JSON.stringify(payload),
  });
  if (!r.ok) return null;
  const j = await r.json() as { ok?: boolean; grant?: ToolAccessSessionGrant };
  return j.ok ? j.grant ?? null : null;
}

export async function deleteToolAccessGrant(grantId: string): Promise<boolean> {
  const r = await fetch(`${API_PREFIX}/api/tool-access/grants/${encodeURIComponent(grantId)}`, {
    method: "DELETE",
    headers: { ...sessionDbmsAuthHeaders() },
  });
  if (!r.ok) return false;
  const j = await r.json() as { ok?: boolean };
  return j.ok === true;
}

export async function revokeToolAccessSessionGrants(sessionKey?: string | null): Promise<number> {
  const r = await fetch(`${API_PREFIX}/api/tool-access/grants/revoke-session`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...sessionDbmsAuthHeaders(),
    },
    body: JSON.stringify({ session_key: sessionKey || null }),
  });
  if (!r.ok) return 0;
  const j = await r.json() as { ok?: boolean; revoked?: number };
  return j.ok ? j.revoked ?? 0 : 0;
}

export async function decideFileBlockedEvent(
  eventId: string,
  retry: boolean,
): Promise<boolean> {
  const r = await fetch(`${API_PREFIX}/api/tool-access/file-blocked/${encodeURIComponent(eventId)}/decision`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...sessionDbmsAuthHeaders(),
    },
    body: JSON.stringify({ retry }),
  });
  if (!r.ok) return false;
  const j = await r.json() as { ok?: boolean };
  return j.ok === true;
}

export async function fetchToolAccessSnapshots(): Promise<ToolAccessSnapshot[]> {
  const r = await fetch(`${API_PREFIX}/api/tool-access/snapshots`, {
    headers: { ...sessionDbmsAuthHeaders() },
  });
  if (!r.ok) return [];
  const j = await r.json() as { ok?: boolean; snapshots?: ToolAccessSnapshot[] };
  return j.ok ? j.snapshots ?? [] : [];
}

export async function fetchToolAccessSnapshot(snapshotId: string): Promise<ToolAccessSnapshot | null> {
  const r = await fetch(`${API_PREFIX}/api/tool-access/snapshots/${encodeURIComponent(snapshotId)}`, {
    headers: { ...sessionDbmsAuthHeaders() },
  });
  if (!r.ok) return null;
  const j = await r.json() as { ok?: boolean; snapshot?: ToolAccessSnapshot };
  return j.ok ? j.snapshot ?? null : null;
}

export async function restoreToolAccessSnapshot(snapshotId: string): Promise<{ ok: boolean; conflicts?: unknown[] }> {
  const r = await fetch(`${API_PREFIX}/api/tool-access/snapshots/${encodeURIComponent(snapshotId)}/restore`, {
    method: "POST",
    headers: { ...sessionDbmsAuthHeaders() },
  });
  const j = await r.json().catch(() => ({})) as { ok?: boolean; conflicts?: unknown[] };
  return { ok: r.ok && j.ok === true, conflicts: j.conflicts };
}

export async function deleteToolAccessSnapshot(snapshotId: string): Promise<boolean> {
  const r = await fetch(`${API_PREFIX}/api/tool-access/snapshots/${encodeURIComponent(snapshotId)}`, {
    method: "DELETE",
    headers: { ...sessionDbmsAuthHeaders() },
  });
  if (!r.ok) return false;
  const j = await r.json() as { ok?: boolean };
  return j.ok === true;
}

// ===== MCP Server API (Task 20) =====
export type {
  MCPTransportType,
  MCPServerSummary,
  MCPServerConfig,
  MCPServerPayload,
  MCPTestResult,
} from "@/types/mcp";

export async function fetchMCPServers(): Promise<{ ok: boolean; data: { servers: import("@/types/mcp").MCPServerSummary[] }; error?: string }> {
  try {
    const r = await fetch(`${API_PREFIX}/api/mcp/servers`);
    if (!r.ok) return { ok: false, data: { servers: [] }, error: `HTTP ${r.status}` };
    const j = await r.json() as { ok?: boolean; data?: { servers?: import("@/types/mcp").MCPServerSummary[] }; error?: string };
    return { ok: j.ok ?? false, data: { servers: j.data?.servers ?? [] }, error: j.error };
  } catch (e) {
    return { ok: false, data: { servers: [] }, error: e instanceof Error ? e.message : "Network error" };
  }
}

export async function fetchMCPServer(name: string): Promise<{ ok: boolean; data?: import("@/types/mcp").MCPServerConfig; error?: string }> {
  try {
    const r = await fetch(`${API_PREFIX}/api/mcp/servers/${encodeURIComponent(name)}`);
    if (!r.ok) return { ok: false, error: `HTTP ${r.status}` };
    const j = await r.json() as { ok?: boolean; data?: import("@/types/mcp").MCPServerConfig; error?: string };
    return { ok: j.ok ?? false, data: j.data, error: j.error };
  } catch (e) {
    return { ok: false, error: e instanceof Error ? e.message : "Network error" };
  }
}

export async function createMCPServer(server: import("@/types/mcp").MCPServerPayload): Promise<{ ok: boolean; message?: string }> {
  try {
    const r = await fetch(`${API_PREFIX}/api/mcp/servers`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(server),
    });
    const j = await r.json() as { ok?: boolean; message?: string };
    return { ok: j.ok ?? false, message: j.message };
  } catch (e) {
    return { ok: false, message: e instanceof Error ? e.message : "Network error" };
  }
}

export async function updateMCPServer(name: string, server: Partial<import("@/types/mcp").MCPServerPayload>): Promise<{ ok: boolean; message?: string }> {
  try {
    const r = await fetch(`${API_PREFIX}/api/mcp/servers/${encodeURIComponent(name)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(server),
    });
    const j = await r.json() as { ok?: boolean; message?: string };
    return { ok: j.ok ?? false, message: j.message };
  } catch (e) {
    return { ok: false, message: e instanceof Error ? e.message : "Network error" };
  }
}

export async function deleteMCPServer(name: string): Promise<{ ok: boolean; message?: string }> {
  try {
    const r = await fetch(`${API_PREFIX}/api/mcp/servers/${encodeURIComponent(name)}`, { method: "DELETE" });
    const j = await r.json() as { ok?: boolean; message?: string };
    return { ok: j.ok ?? false, message: j.message };
  } catch (e) {
    return { ok: false, message: e instanceof Error ? e.message : "Network error" };
  }
}

export async function testMCPServer(name: string): Promise<{ ok: boolean; data?: import("@/types/mcp").MCPTestResult; message?: string }> {
  try {
    const r = await fetch(`${API_PREFIX}/api/mcp/servers/${encodeURIComponent(name)}/test`, { method: "POST" });
    const j = await r.json() as { ok?: boolean; data?: import("@/types/mcp").MCPTestResult; message?: string };
    return { ok: j.ok ?? false, data: j.data, message: j.message };
  } catch (e) {
    return { ok: false, message: e instanceof Error ? e.message : "Network error" };
  }
}
