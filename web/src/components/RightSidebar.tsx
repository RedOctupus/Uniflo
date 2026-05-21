import { useMemo } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAppState } from "@/context/AppState";
import { useChatSession } from "@/context/ChatSessionContext";

function formatTime(ts: number): string {
  const d = new Date(ts);
  const now = new Date();
  const sameDay =
    d.getFullYear() === now.getFullYear() &&
    d.getMonth() === now.getMonth() &&
    d.getDate() === now.getDate();
  if (sameDay) {
    return d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
  }
  return d.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

export function RightSidebar() {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const { rightSidebarCollapsed, setRightSidebarCollapsed } = useAppState();
  const { sessionId, sessions, newConversation, switchSession, removeSession } = useChatSession();

  const ordered = useMemo(
    () => [...sessions].sort((a, b) => b.updatedAt - a.updatedAt),
    [sessions],
  );

  const onChatHome = pathname === "/chat";

  const onNewChat = () => {
    newConversation();
    if (!onChatHome) navigate("/chat");
  };

  if (rightSidebarCollapsed) {
    return (
      <aside className="hidden w-[52px] shrink-0 flex-col items-center gap-3 border-l border-surface-border bg-white py-4 dark:bg-ink md:flex">
        <button
          type="button"
          title="Expand sessions panel"
          aria-label="Expand sessions panel"
          onClick={() => setRightSidebarCollapsed(false)}
          className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-surface-border text-sm text-ink-muted transition hover:border-brand hover:text-brand"
        >
          ◀
        </button>
        <button
          type="button"
          title="New chat"
          aria-label="New chat"
          onClick={onNewChat}
          className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-brand text-sm font-semibold text-white shadow-sm transition hover:bg-brand/90"
        >
          +
        </button>
        {!onChatHome && (
          <Link
            to="/chat"
            title="Open AI chat page"
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-surface-border text-sm text-brand transition hover:bg-brand/5"
          >
            ◆
          </Link>
        )}
      </aside>
    );
  }

  return (
    <aside className="hidden w-[220px] shrink-0 flex-col border-l border-surface-border bg-white py-4 pl-3 pr-2 dark:bg-ink md:flex">
      <div className="mb-3 flex items-center justify-between gap-1 px-1">
        <p className="text-xs font-semibold uppercase tracking-wide text-ink-muted">Chats</p>
        <button
          type="button"
          title="Collapse sessions panel"
          aria-label="Collapse sessions panel"
          onClick={() => setRightSidebarCollapsed(true)}
          className="shrink-0 rounded-lg p-1.5 text-xs text-ink-muted transition hover:bg-surface-card hover:text-brand"
        >
          ▶
        </button>
      </div>

      <button
        type="button"
        onClick={onNewChat}
        className="mb-4 w-full rounded-xl bg-brand px-3 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-brand/90"
      >
        + New Chat
      </button>

      {!onChatHome && (
        <Link
          to="/chat"
          className="mb-3 block rounded-lg border border-surface-border px-2 py-1.5 text-center text-xs font-medium text-brand hover:bg-brand/5"
        >
          Open AI Chat →
        </Link>
      )}

      <div className="min-h-0 flex-1 overflow-y-auto">
        <p className="mb-2 px-1 text-[11px] font-medium text-ink-muted">Chat History</p>
        {ordered.length === 0 ? (
          <p className="px-1 text-xs text-ink-muted">No records yet</p>
        ) : (
          <ul className="space-y-1">
            {ordered.map((s) => {
              const active = s.id === sessionId;
              return (
                <li key={s.id}>
                  <div
                    className={[
                      "group flex items-start gap-1 rounded-lg border px-2 py-1.5 transition",
                      active
                        ? "border-brand/40 bg-brand/10"
                        : "border-transparent hover:border-surface-border hover:bg-surface-card/80",
                    ].join(" ")}
                  >
                    <button
                      type="button"
                      title={s.title}
                      onClick={() => {
                        switchSession(s.id);
                        if (!onChatHome) navigate("/chat");
                      }}
                      className="min-w-0 flex-1 text-left"
                    >
                      <span
                        className={[
                          "line-clamp-2 text-xs font-medium leading-snug",
                          active ? "text-brand" : "text-ink dark:text-slate-100",
                        ].join(" ")}
                      >
                        {s.title}
                      </span>
                      <span className="mt-0.5 block text-[10px] text-ink-muted">
                        {formatTime(s.updatedAt)}
                      </span>
                    </button>
                    <button
                      type="button"
                      title="Delete this chat"
                      onClick={(e) => {
                        e.stopPropagation();
                        removeSession(s.id);
                      }}
                      className="shrink-0 rounded p-1 text-[11px] text-ink-muted opacity-0 transition hover:bg-danger/10 hover:text-danger group-hover:opacity-100"
                    >
                      ✕
                    </button>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      <p className="mt-3 border-t border-surface-border pt-3 px-1 text-[10px] leading-relaxed text-ink-muted">
        Titles are auto-summarized by the model after each reply. If API is unavailable, the first user message is used temporarily. Records are stored in this browser.
      </p>
    </aside>
  );
}
