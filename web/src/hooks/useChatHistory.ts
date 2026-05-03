import { useCallback, useEffect, useMemo, useRef, useState } from "react";

export type ChatBubble = {
  role: "user" | "assistant";
  content: string;
  html?: string;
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
        const b: ChatBubble = { role, content };
        if (typeof htmlVal === "string" && htmlVal.length > 0) b.html = htmlVal;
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
  return t;
}

export function useChatHistory(sessionId: string, initial: ChatBubble[]) {
  const key = useMemo(() => `${KEY_PREFIX}${sessionId}`, [sessionId]);
  const visibleScopeRef = useRef(sessionId);
  const initialRef = useRef(initial);
  initialRef.current = initial;
  /** 仅供 patch 兜底：会话级流式若在「另一条对话」前台更新时不能与 React 中另一 scope 混在一起 */
  const messagesRefInternal = useRef<ChatBubble[]>([]);

  const [messages, setMessagesState] = useState<ChatBubble[]>(() => {
    try {
      const loaded = safeParse(sessionStorage.getItem(key));
      return loaded?.length ? loaded : initial;
    } catch {
      return initial;
    }
  });

  useEffect(() => {
    visibleScopeRef.current = sessionId;
  }, [sessionId]);

  useEffect(() => {
    messagesRefInternal.current = messages;
  }, [messages]);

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

  /**
   * 按「会话 id」更新 sessionStorage 中的消息；仅当用户正在查看该会话时同步到当前 React 树。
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
      const loaded = safeParse(sessionStorage.getItem(targetKey));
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
        sessionStorage.setItem(targetKey, JSON.stringify(next.map(persistableBubble)));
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

