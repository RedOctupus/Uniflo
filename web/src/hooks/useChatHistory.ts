import { useCallback, useEffect, useMemo, useState } from "react";

export type ChatBubble = { role: "user" | "assistant"; content: string };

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
        out.push({ role, content });
      }
    }
    return out;
  } catch {
    return null;
  }
}

function trimBubbles(b: ChatBubble[]): ChatBubble[] {
  const sliced = b.slice(-MAX_BUBBLES);
  return sliced.map((x) => ({
    role: x.role,
    content: x.content.length > MAX_CONTENT_CHARS ? x.content.slice(-MAX_CONTENT_CHARS) : x.content,
  }));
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
      const next = trimBubbles(typeof updater === "function" ? updater(prev) : updater);
      try {
        sessionStorage.setItem(key, JSON.stringify(next));
      } catch {
        // ignore quota / storage disabled
      }
      return next;
    });
  }, [key]);

  const reset = useCallback(() => {
    setMessages(initial);
  }, [initial, setMessages]);

  return { messages, setMessages, reset };
}

