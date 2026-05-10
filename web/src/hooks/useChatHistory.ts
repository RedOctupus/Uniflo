import { useCallback, useEffect, useMemo, useState } from "react";

export type ChatBubble = {
  role: "user" | "assistant";
  content: string;
  html?: string;
  status?: "streaming" | "completed" | "failed" | "interrupted" | "cancelled";
  source?: "local" | "server";
  /** 流式阶段：工具/状态（仅内存；持久化时剥离） */
  progressText?: string;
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
        out.push(b);
      }
    }
    return out;
  } catch {
    return null;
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
      if (x.thinkingText) t.thinkingText = x.thinkingText;
      if (x.streamPulse != null) t.streamPulse = x.streamPulse;
      if (x.streamRawText) t.streamRawText = x.streamRawText;
    }
    return t;
  });
}

/** 写入 sessionStorage：仅持久化用户可见的最终内容，避免把流式中间态写爆存储 */
function persistableBubble(x: ChatBubble): ChatBubble {
  const t: ChatBubble = { role: x.role, content: x.content };
  if (x.html) t.html = x.html;
  if (x.status) t.status = x.status;
  if (x.source) t.source = x.source;
  return t;
}

export function useChatHistory(sessionId: string, initial: ChatBubble[]) {
  const key = useMemo(() => `${KEY_PREFIX}${sessionId}`, [sessionId]);
  const [messages, setMessagesState] = useState<ChatBubble[]>(() => {
    try {
      const loaded = safeParse(sessionStorage.getItem(key));
      return loaded?.length ? loaded : initial;
    } catch {
      return initial;
    }
  });

  useEffect(() => {
    try {
      const loaded = safeParse(sessionStorage.getItem(key));
      if (loaded?.length) setMessagesState(loaded);
      else setMessagesState(initial);
    } catch {
      setMessagesState(initial);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  const setMessages = useCallback((updater: ((prev: ChatBubble[]) => ChatBubble[]) | ChatBubble[]) => {
    setMessagesState((prev) => {
      const next = applyChatLimits(typeof updater === "function" ? updater(prev) : updater);
      try {
        sessionStorage.setItem(key, JSON.stringify(next.map(persistableBubble)));
      } catch {
        // ignore quota / storage disabled
      }
      return next;
    });
  }, [key]);

  const reset = useCallback(() => {
    setMessages(initial);
  }, [initial, setMessages]);

  const patchMessagesForScope = useCallback(
    (scopeId: string, updater: (prev: ChatBubble[]) => ChatBubble[]) => {
      const targetKey = `${KEY_PREFIX}${scopeId}`;
      let prev: ChatBubble[] = [];
      try {
        prev = safeParse(sessionStorage.getItem(targetKey)) ?? [];
      } catch {
        prev = [];
      }
      const next = applyChatLimits(updater(prev));
      try {
        sessionStorage.setItem(targetKey, JSON.stringify(next.map(persistableBubble)));
      } catch {
        /* ignore quota / storage disabled */
      }
      if (targetKey === key) {
        setMessagesState(next);
      }
    },
    [key],
  );

  return { messages, setMessages, reset, patchMessagesForScope };
}
