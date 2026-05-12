import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { listSessionIdsBoundToWorkspace } from "@/lib/sessionTaskWorkspace";

export type ChatBubble = {
  role: "user" | "assistant";
  content: string;
  html?: string;
  status?: "streaming" | "completed" | "failed" | "interrupted" | "cancelled";
  source?: "local" | "server";
  /** 流式阶段：工具/状态（仅内存；持久化时剥离） */
  progressText?: string;
  /** 流式阶段：模型准备执行的工具/命令计划 */
  executionPlanText?: string;
  /** 流式阶段：模型 reasoning（仅内存；持久化时剥离） */
  thinkingText?: string;
  /** 流式阶段：心跳计数，用于刷新加载指示动画 */
  streamPulse?: number;
  /** 流式阶段：SSE `data:` 原始 JSON 累积（仅内存；持久化时剥离） */
  streamRawText?: string;
};

const KEY_PREFIX = "uniflo.chatHistory.";
const MAX_BUBBLES = 200;
const MAX_CONTENT_CHARS = 20_000;
const MAX_STREAM_RAW_CHARS = 200_000;

/** 与 ChatSessionContext 一致：用于按「最近活跃」挑选迁移来源会话 */
const SESSIONS_INDEX_KEY = "uniflo.chatSessionsIndex";

const WS_CHAT_SCOPE = "ws-chat:";

const CHAT_HISTORY_SYNC = "uniflo:chatHistory:storageWrite";

/** 消息存 localStorage：关闭标签/重启浏览器后仍可恢复；并自动从旧版 sessionStorage 迁出。 */
function readChatHistoryRaw(storageKey: string): string | null {
  try {
    const loc = localStorage.getItem(storageKey);
    if (loc != null && loc !== "") return loc;
    const sess = sessionStorage.getItem(storageKey);
    if (sess != null && sess !== "") {
      try {
        localStorage.setItem(storageKey, sess);
        sessionStorage.removeItem(storageKey);
      } catch {
        /* local 失败时仍返回 session 中的副本 */
      }
      return sess;
    }
    return null;
  } catch {
    return null;
  }
}

function writeChatHistoryRaw(storageKey: string, serial: string) {
  try {
    localStorage.setItem(storageKey, serial);
    try {
      sessionStorage.removeItem(storageKey);
    } catch {
      /* ignore */
    }
    return;
  } catch {
    /* quota / 禁用：退回 sessionStorage，至少本会话可用 */
  }
  try {
    sessionStorage.setItem(storageKey, serial);
  } catch {
    /* ignore */
  }
}

function notifyChatHistoryWrite(storageKey: string) {
  try {
    queueMicrotask(() => {
      window.dispatchEvent(new CustomEvent(CHAT_HISTORY_SYNC, { detail: { key: storageKey } }));
    });
  } catch {
    /* ignore */
  }
}

function safeParse(raw: string | null): ChatBubble[] | null {
  if (!raw) return null;
  try {
    const j = JSON.parse(raw) as unknown;
    if (!Array.isArray(j)) return null;
    const out: ChatBubble[] = [];
    for (const it of j) {
      if (!it || typeof it !== "object") continue;
      const role = (it as { role?: unknown }).role;
      const content = (it as { content?: unknown }).content;
      if ((role === "user" || role === "assistant") && typeof content === "string") {
        const htmlVal = (it as { html?: unknown }).html;
        const statusVal = (it as { status?: unknown }).status;
        const sourceVal = (it as { source?: unknown }).source;
        const b: ChatBubble = { role, content };
        if (typeof htmlVal === "string" && htmlVal.length > 0) b.html = htmlVal;
        if (
          statusVal === "streaming" ||
          statusVal === "completed" ||
          statusVal === "failed" ||
          statusVal === "interrupted" ||
          statusVal === "cancelled"
        ) {
          b.status = statusVal;
        }
        if (sourceVal === "local" || sourceVal === "server") b.source = sourceVal;
        if (role === "assistant") {
          const progressVal = (it as { progressText?: unknown }).progressText;
          const planVal = (it as { executionPlanText?: unknown }).executionPlanText;
          const thinkingVal = (it as { thinkingText?: unknown }).thinkingText;
          const pulseVal = (it as { streamPulse?: unknown }).streamPulse;
          const rawVal = (it as { streamRawText?: unknown }).streamRawText;
          if (typeof progressVal === "string" && progressVal.length > 0) b.progressText = progressVal;
          if (typeof planVal === "string" && planVal.length > 0) b.executionPlanText = planVal;
          if (typeof thinkingVal === "string" && thinkingVal.length > 0) b.thinkingText = thinkingVal;
          if (typeof pulseVal === "number" && Number.isFinite(pulseVal)) b.streamPulse = pulseVal;
          if (typeof rawVal === "string" && rawVal.length > 0) {
            b.streamRawText =
              rawVal.length > MAX_STREAM_RAW_CHARS ? rawVal.slice(-MAX_STREAM_RAW_CHARS) : rawVal;
          }
        }
        out.push(b);
      }
    }
    return out;
  } catch {
    return null;
  }
}

function loadSessionsIndexMeta(): Array<{ id: string; updatedAt: number }> {
  try {
    const raw = localStorage.getItem(SESSIONS_INDEX_KEY);
    if (!raw) return [];
    const j = JSON.parse(raw) as unknown;
    if (!Array.isArray(j)) return [];
    const out: Array<{ id: string; updatedAt: number }> = [];
    for (const it of j) {
      if (!it || typeof it !== "object") continue;
      const id = (it as { id?: unknown }).id;
      const updatedAt = (it as { updatedAt?: unknown }).updatedAt;
      if (typeof id === "string" && typeof updatedAt === "number") out.push({ id, updatedAt });
    }
    return out;
  } catch {
    return [];
  }
}

/** 条数与正文长度限制；保留流式用字段（progress / thinking / raw）供界面实时更新 */
function applyChatLimits(b: ChatBubble[]): ChatBubble[] {
  const sliced = b.slice(-MAX_BUBBLES);
  return sliced.map((x) => {
    const content =
      x.content.length > MAX_CONTENT_CHARS ? x.content.slice(-MAX_CONTENT_CHARS) : x.content;
    const t: ChatBubble = { role: x.role, content };
    if (x.html) t.html = x.html;
    if (x.status) t.status = x.status;
    if (x.source) t.source = x.source;
    if (x.role === "assistant") {
      if (x.progressText) t.progressText = x.progressText;
      if (x.executionPlanText) t.executionPlanText = x.executionPlanText;
      if (x.thinkingText) t.thinkingText = x.thinkingText;
      if (x.streamPulse != null) t.streamPulse = x.streamPulse;
      if (x.streamRawText) {
        t.streamRawText =
          x.streamRawText.length > MAX_STREAM_RAW_CHARS
            ? x.streamRawText.slice(-MAX_STREAM_RAW_CHARS)
            : x.streamRawText;
      }
    }
    return t;
  });
}

/** 持久化最终正文与可审计的过程字段；raw SSE 做上限裁剪，避免写爆存储。 */
function persistableBubble(x: ChatBubble): ChatBubble {
  const t: ChatBubble = { role: x.role, content: x.content };
  if (x.html) t.html = x.html;
  if (x.status) t.status = x.status;
  if (x.source) t.source = x.source;
  if (x.role === "assistant") {
    if (x.progressText) t.progressText = x.progressText;
    if (x.executionPlanText) t.executionPlanText = x.executionPlanText;
    if (x.thinkingText) t.thinkingText = x.thinkingText;
    if (x.streamPulse != null) t.streamPulse = x.streamPulse;
    if (x.streamRawText) {
      t.streamRawText =
        x.streamRawText.length > MAX_STREAM_RAW_CHARS
          ? x.streamRawText.slice(-MAX_STREAM_RAW_CHARS)
          : x.streamRawText;
    }
  }
  return t;
}

/**
 * `ws-chat:` 下尚无记录时：从仍绑定该工作区的旧「按会话存储」条目中拷贝一份，避免首页与工作台助手历史割裂。
 */
function migrateLegacySessionBundlesToWorkspaceKey(workspaceKey: string): ChatBubble[] | null {
  const widMarker = `${KEY_PREFIX}${WS_CHAT_SCOPE}`;
  if (!workspaceKey.startsWith(widMarker)) return null;
  const wid = workspaceKey.slice(widMarker.length).trim();
  if (!wid) return null;

  const candidates = listSessionIdsBoundToWorkspace(wid);
  if (!candidates.length) return null;

  const metaById = new Map(loadSessionsIndexMeta().map((m) => [m.id, m.updatedAt]));
  const sorted = [...candidates].sort((a, b) => (metaById.get(b) ?? 0) - (metaById.get(a) ?? 0));

  for (const sid of sorted) {
    const bubbles = safeParse(readChatHistoryRaw(`${KEY_PREFIX}${sid}`));
    if (!bubbles?.length) continue;
    if (!bubbles.some((m) => m.role === "user")) continue;
    const persisted = applyChatLimits(bubbles).map(persistableBubble);
    writeChatHistoryRaw(workspaceKey, JSON.stringify(persisted));
    return bubbles;
  }
  return null;
}

function readStoredOrMigrated(storageKey: string, fallback: ChatBubble[]): ChatBubble[] {
  try {
    let loaded = safeParse(readChatHistoryRaw(storageKey));
    if (!loaded?.length) {
      const migrated = migrateLegacySessionBundlesToWorkspaceKey(storageKey);
      if (migrated?.length) loaded = migrated;
    }
    return loaded?.length ? loaded : fallback;
  } catch {
    return fallback;
  }
}

const RECOVERED_SORT_BASE = Date.UTC(2020, 0, 1);

function normalizeDiscoveryTitle(text: string): string {
  const t = text.trim().replace(/\s+/g, " ");
  if (!t) return "已恢复的对话";
  return t.length > 48 ? `${t.slice(0, 45)}…` : t;
}

export type DiscoverableSessionMeta = { id: string; title: string; updatedAt: number };

/**
 * 扫描 localStorage / sessionStorage 中的 `uniflo.chatHistory.<id>`，把「有内容但未出现在侧边栏索引」的会话补回列表。
 */
export function discoverOrphanChatSessionsFromStorage(existingIds: Set<string>): DiscoverableSessionMeta[] {
  const out: DiscoverableSessionMeta[] = [];
  const seen = new Set(existingIds);
  let recoveryIdx = 0;

  const consider = (storageKey: string) => {
    if (!storageKey.startsWith(KEY_PREFIX)) return;
    const scope = storageKey.slice(KEY_PREFIX.length);
    if (!scope || scope.startsWith(WS_CHAT_SCOPE)) return;
    if (seen.has(scope)) return;
    const raw = readChatHistoryRaw(storageKey);
    const bubbles = safeParse(raw);
    if (!bubbles?.some((m) => m.role === "user")) return;
    seen.add(scope);
    const firstUser = bubbles.find((m) => m.role === "user");
    out.push({
      id: scope,
      title: normalizeDiscoveryTitle(firstUser?.content ?? "已恢复的对话"),
      updatedAt: RECOVERED_SORT_BASE + recoveryIdx++,
    });
  };

  for (const storage of [localStorage, sessionStorage]) {
    let n = 0;
    try {
      n = storage.length;
    } catch {
      continue;
    }
    for (let i = 0; i < n; i++) {
      let k: string | null = null;
      try {
        k = storage.key(i);
      } catch {
        continue;
      }
      if (k) consider(k);
    }
  }

  return out;
}

function transcriptScore(b: ChatBubble[]): number {
  const users = b.filter((m) => m.role === "user").length;
  const chars = b.reduce((acc, m) => acc + m.content.length, 0);
  return users * 1_000_000 + chars;
}

/** 解除「任务工作区」绑定时把 `ws-chat:` 下正文拷回本会话 id，避免侧栏选中后正文空白。 */
export function copyWorkspaceChatToSession(sessionId: string, workspaceId: string) {
  const sid = sessionId.trim();
  const wid = workspaceId.trim();
  if (!sid || !wid) return;
  const wsKey = `${KEY_PREFIX}${WS_CHAT_SCOPE}${wid}`;
  const sessionKey = `${KEY_PREFIX}${sid}`;
  const wsRaw = readChatHistoryRaw(wsKey);
  const wsBubbles = safeParse(wsRaw);
  if (!wsBubbles?.some((m) => m.role === "user")) return;
  const sessBubbles = safeParse(readChatHistoryRaw(sessionKey));
  const persisted = applyChatLimits(wsBubbles).map(persistableBubble);
  const serial = JSON.stringify(persisted);
  if (!sessBubbles?.length || transcriptScore(wsBubbles) >= transcriptScore(sessBubbles)) {
    writeChatHistoryRaw(sessionKey, serial);
    notifyChatHistoryWrite(sessionKey);
  }
}

export type UseChatHistoryOptions = {
  /** 主 scope 写入时同步镜像到这些 scope（例如任务工作区模式下同时写入当前会话 id） */
  mirrorScopeIds?: string[];
};

export function useChatHistory(scopeId: string, initial: ChatBubble[], opts?: UseChatHistoryOptions) {
  const key = useMemo(() => `${KEY_PREFIX}${scopeId}`, [scopeId]);
  const keyRef = useRef(key);
  keyRef.current = key;
  const mirrorIdsRef = useRef<string[]>(opts?.mirrorScopeIds ?? []);
  mirrorIdsRef.current = opts?.mirrorScopeIds ?? [];

  const visibleScopeRef = useRef(scopeId);
  const initialRef = useRef(initial);
  initialRef.current = initial;
  /** 仅供 patch 兜底：会话级流式若在「另一条对话」前台更新时不能与 React 中另一 scope 混在一起 */
  const messagesRefInternal = useRef<ChatBubble[]>([]);

  const [messages, setMessagesState] = useState<ChatBubble[]>(() =>
    readStoredOrMigrated(key, initial),
  );

  useEffect(() => {
    visibleScopeRef.current = scopeId;
  }, [scopeId]);

  useEffect(() => {
    messagesRefInternal.current = messages;
  }, [messages]);

  useEffect(() => {
    const next = readStoredOrMigrated(key, initialRef.current);
    setMessagesState(next);
  }, [key]);

  useEffect(() => {
    const onSync = (ev: Event) => {
      const k = (ev as CustomEvent<{ key?: string }>).detail?.key;
      if (k !== key) return;
      const next = readStoredOrMigrated(key, initialRef.current);
      setMessagesState(next);
    };
    window.addEventListener(CHAT_HISTORY_SYNC, onSync as EventListener);
    return () => window.removeEventListener(CHAT_HISTORY_SYNC, onSync as EventListener);
  }, [key]);

  useEffect(() => {
    const onStorage = (ev: StorageEvent) => {
      if (ev.storageArea !== localStorage) return;
      if (ev.key !== key) return;
      const next = readStoredOrMigrated(key, initialRef.current);
      setMessagesState(next);
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, [key]);

  const setMessages = useCallback((updater: ((prev: ChatBubble[]) => ChatBubble[]) | ChatBubble[]) => {
    setMessagesState((prev) => {
      const next = applyChatLimits(typeof updater === "function" ? updater(prev) : updater);
      try {
        const serial = JSON.stringify(next.map(persistableBubble));
        writeChatHistoryRaw(key, serial);
        for (const id of mirrorIdsRef.current) {
          const mk = `${KEY_PREFIX}${id}`;
          if (mk === key) continue;
          writeChatHistoryRaw(mk, serial);
          notifyChatHistoryWrite(mk);
        }
        notifyChatHistoryWrite(key);
      } catch {
        // ignore quota / storage disabled
      }
      return next;
    });
  }, [key]);

  /**
   * 按「会话 / 工作区 scope」更新持久化中的消息；仅当用户正在查看该 scope 时同步到当前 React 树。
   * 长流式请求若用户切换历史/路由，不得用另一会话的 `prev` state 做函数式更新（否则会串台）。
   *
   * @param baselineFallback 当该会话在 storage 中尚无记录时，用本次发送前 UI 快照作为起点（须由调用方传入）。
   */
  const patchMessagesForScope = useCallback(
    (
      targetScopeId: string,
      buildNext: (prev: ChatBubble[]) => ChatBubble[],
      baselineFallback?: ChatBubble[],
    ) => {
      const targetKey = `${KEY_PREFIX}${targetScopeId}`;
      const loaded = safeParse(readChatHistoryRaw(targetKey));
      let prev: ChatBubble[];
      if (loaded && loaded.length > 0) {
        prev = loaded;
      } else if (baselineFallback && baselineFallback.length > 0) {
        prev = baselineFallback;
      } else if (visibleScopeRef.current === targetScopeId) {
        prev = messagesRefInternal.current;
      } else {
        prev = [...initialRef.current];
      }

      const next = applyChatLimits(buildNext(prev));
      try {
        const serial = JSON.stringify(next.map(persistableBubble));
        writeChatHistoryRaw(targetKey, serial);
        if (targetKey === keyRef.current) {
          for (const id of mirrorIdsRef.current) {
            const mk = `${KEY_PREFIX}${id}`;
            if (mk === targetKey) continue;
            writeChatHistoryRaw(mk, serial);
            notifyChatHistoryWrite(mk);
          }
        }
        notifyChatHistoryWrite(targetKey);
      } catch {
        /* ignore */
      }

      if (visibleScopeRef.current === targetScopeId) {
        setMessagesState(next);
      }
    },
    [],
  );

  const reset = useCallback(() => {
    setMessages(initial);
  }, [initial, setMessages]);

  return { messages, setMessages, reset, patchMessagesForScope };
}
