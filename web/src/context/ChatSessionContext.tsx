import React, {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
} from "react";
import {
  clearTaskWorkspaceBinding,
  migrateLegacyGlobalToSessions,
} from "@/lib/sessionTaskWorkspace";

const SESSION_KEY = "uniflo.chatSessionId";
const CHAT_HISTORY_PREFIX = "uniflo.chatHistory.";
const SESSIONS_INDEX_KEY = "uniflo.chatSessionsIndex";
const MAX_INDEX = 50;

export type ChatSessionMeta = {
  id: string;
  title: string;
  updatedAt: number;
};

function readOrCreateSessionId(): string {
  try {
    let id = sessionStorage.getItem(SESSION_KEY);
    if (!id) {
      id = crypto.randomUUID();
      sessionStorage.setItem(SESSION_KEY, id);
    }
    return id;
  } catch {
    return `session-${Date.now()}`;
  }
}

function loadIndex(): ChatSessionMeta[] {
  try {
    const raw = localStorage.getItem(SESSIONS_INDEX_KEY);
    if (!raw) return [];
    const j = JSON.parse(raw) as unknown;
    if (!Array.isArray(j)) return [];
    const out: ChatSessionMeta[] = [];
    for (const it of j) {
      if (!it || typeof it !== "object") continue;
      const id = (it as { id?: unknown }).id;
      const title = (it as { title?: unknown }).title;
      const updatedAt = (it as { updatedAt?: unknown }).updatedAt;
      if (typeof id === "string" && typeof title === "string" && typeof updatedAt === "number") {
        out.push({ id, title, updatedAt });
      }
    }
    return out.slice(0, MAX_INDEX);
  } catch {
    return [];
  }
}

function saveIndex(list: ChatSessionMeta[]) {
  try {
    localStorage.setItem(SESSIONS_INDEX_KEY, JSON.stringify(list.slice(0, MAX_INDEX)));
  } catch {
    /* ignore */
  }
}

function normalizeTitle(text: string): string {
  const t = text.trim().replace(/\s+/g, " ");
  if (!t) return "新对话";
  return t.length > 48 ? `${t.slice(0, 45)}…` : t;
}

type ChatSessionCtx = {
  sessionId: string;
  sessions: ChatSessionMeta[];
  switchSession: (id: string) => void;
  newConversation: () => void;
  touchSession: (id: string, titleHint: string) => void;
  removeSession: (id: string) => void;
};

const Ctx = createContext<ChatSessionCtx | null>(null);

function mergeCurrentIntoList(curId: string, list: ChatSessionMeta[]): ChatSessionMeta[] {
  if (list.some((s) => s.id === curId)) return list;
  return [{ id: curId, title: "新对话", updatedAt: Date.now() }, ...list].slice(0, MAX_INDEX);
}

export function ChatSessionProvider({ children }: { children: React.ReactNode }) {
  const initialId = readOrCreateSessionId();
  const [sessionId, setSessionIdState] = useState<string>(() => initialId);
  const [sessions, setSessionsState] = useState<ChatSessionMeta[]>(() => {
    const list = loadIndex();
    const merged = mergeCurrentIntoList(initialId, list);
    saveIndex(merged);
    migrateLegacyGlobalToSessions(merged.map((s) => s.id));
    return merged;
  });

  const setSessionId = useCallback((id: string) => {
    try {
      sessionStorage.setItem(SESSION_KEY, id);
    } catch {
      /* ignore */
    }
    setSessionIdState(id);
  }, []);

  const switchSession = useCallback(
    (id: string) => {
      if (id === sessionId) return;
      setSessionId(id);
    },
    [sessionId, setSessionId],
  );

  const newConversation = useCallback(() => {
    const id = crypto.randomUUID();
    setSessionsState((prev) => {
      const next = [{ id, title: "新对话", updatedAt: Date.now() }, ...prev.filter((s) => s.id !== id)].slice(
        0,
        MAX_INDEX,
      );
      saveIndex(next);
      return next;
    });
    setSessionId(id);
  }, [setSessionId]);

  const touchSession = useCallback((id: string, titleHint: string) => {
    const title = normalizeTitle(titleHint);
    setSessionsState((prev) => {
      const existing = prev.find((s) => s.id === id);
      const now = Date.now();
      if (existing && existing.title === title) {
        const bumped = prev.map((s) => (s.id === id ? { ...s, updatedAt: now } : s));
        const sorted = [...bumped].sort((a, b) => b.updatedAt - a.updatedAt);
        saveIndex(sorted);
        return sorted;
      }
      let next: ChatSessionMeta[];
      if (!existing) {
        next = [{ id, title, updatedAt: now }, ...prev].slice(0, MAX_INDEX);
      } else {
        const rest = prev.filter((s) => s.id !== id);
        next = [{ ...existing, title, updatedAt: now }, ...rest].slice(0, MAX_INDEX);
      }
      saveIndex(next);
      return next;
    });
  }, []);

  const removeSession = useCallback(
    (id: string) => {
      try {
        sessionStorage.removeItem(`${CHAT_HISTORY_PREFIX}${id}`);
      } catch {
        /* ignore */
      }
      clearTaskWorkspaceBinding(id);

      setSessionsState((prev) => {
        const nextList = prev.filter((s) => s.id !== id);

        if (id !== sessionId) {
          saveIndex(nextList);
          return nextList;
        }
        if (nextList.length > 0) {
          const nextId = nextList[0]!.id;
          queueMicrotask(() => setSessionId(nextId));
          saveIndex(nextList);
          return nextList;
        }
        const nid = crypto.randomUUID();
        const seed = [{ id: nid, title: "新对话", updatedAt: Date.now() }];
        saveIndex(seed);
        queueMicrotask(() => setSessionId(nid));
        return seed;
      });
    },
    [sessionId, setSessionId],
  );

  const value = useMemo(
    () => ({
      sessionId,
      sessions,
      switchSession,
      newConversation,
      touchSession,
      removeSession,
    }),
    [sessionId, sessions, switchSession, newConversation, touchSession, removeSession],
  );

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useChatSession() {
  const v = useContext(Ctx);
  if (!v) throw new Error("useChatSession outside ChatSessionProvider");
  return v;
}
