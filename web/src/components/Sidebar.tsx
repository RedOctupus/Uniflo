import { useEffect, useMemo, useState } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { useAppState } from "@/context/AppState";
import { useChatSession } from "@/context/ChatSessionContext";
import { fetchHealth, fetchWorkspaceStats } from "@/lib/api";
import { BrandMark } from "./BrandMark";
import { BrandWordmark } from "./BrandWordmark";
import { StorageRing } from "./StorageRing";
import {
  ProtoIconBell,
  ProtoIconChat,
  ProtoIconFlow,
  ProtoIconInsights,
  ProtoIconPaperclip,
  ProtoIconSettings,
  ProtoIconSliders,
  ProtoIconStar,
} from "./PrototypeIcons";

/** 主导航：文件相关能力收敛到「文件管理」，记忆收敛到设置。 */
const NAV = [
  { to: "/welcome", label: "Chat", title: "Chat", Icon: ProtoIconChat, end: true },
  { to: "/workspace", label: "Flow", title: "Task Workspace", Icon: ProtoIconFlow, end: true },
  { to: "/summarize", label: "Insights", title: "Insights", Icon: ProtoIconInsights, end: true },
  { to: "/market", label: "Market", title: "App Market", Icon: ProtoIconStar, end: true },
  { to: "/storage", label: "File Hub", title: "File management, search, library, and storage", Icon: ProtoIconPaperclip, end: false },
  { to: "/settings", label: "Settings", title: "Settings", Icon: ProtoIconSettings, end: true },
] as const;

function formatTime(ts: number): string {
  const d = new Date(ts);
  const now = new Date();
  const sameDay =
    d.getFullYear() === now.getFullYear() &&
    d.getMonth() === now.getMonth() &&
    d.getDate() === now.getDate();
  if (sameDay) return d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
  return d.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

function ChevronLeft() {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
      <path d="M10 12L6 8l4-4" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
function ChevronRight() {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
      <path d="M6 12l4-4-4-4" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
function ChevronDown({ open }: { open: boolean }) {
  return (
    <svg
      width="12" height="12" viewBox="0 0 12 12" fill="none" aria-hidden="true"
      className={`transition-transform duration-200 ${open ? "rotate-180" : ""}`}
    >
      <path d="M2 4l4 4 4-4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

const ASIDE_BASE =
  "z-20 hidden shrink-0 flex-col overflow-hidden border border-white/55 bg-white/30 shadow-[0_24px_70px_rgba(70,54,95,0.14),inset_0_1px_0_rgba(255,255,255,0.70)] backdrop-blur-2xl md:m-3 md:flex md:rounded-[24px] dark:border-white/[0.07] dark:bg-[rgba(10,12,28,0.78)] dark:shadow-[0_24px_70px_rgba(0,0,0,0.44),inset_0_1px_0_rgba(255,255,255,0.06)] dark:backdrop-blur-2xl";

export function Sidebar({
  onNotify,
  collapsed,
  onToggleCollapse,
}: {
  onNotify: (msg: string, tone?: "ok" | "err" | "info") => void;
  collapsed: boolean;
  onToggleCollapse: () => void;
}) {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const { theme, setTheme, apiConnected, setApiConnected } = useAppState();
  const { sessionId, sessions, newConversation, switchSession, removeSession } = useChatSession();
  const [storagePct, setStoragePct] = useState(0);
  const [sessionsOpen, setSessionsOpen] = useState(true);
  const isChatTab = pathname === "/chat" || pathname === "/welcome";
  const ordered = useMemo(
    () => [...sessions].sort((a, b) => b.updatedAt - a.updatedAt),
    [sessions],
  );

  useEffect(() => {
    let alive = true;
    const ping = async () => {
      const h = await fetchHealth();
      if (!alive) return;
      setApiConnected(h?.status === "ok" ? true : false);
    };
    void ping();
    const id = window.setInterval(() => void ping(), 30_000);
    return () => { alive = false; window.clearInterval(id); };
  }, [setApiConnected]);

  useEffect(() => {
    let alive = true;
    const load = async () => {
      const s = await fetchWorkspaceStats();
      if (!alive) return;
      const p = s?.disk_used_percent;
      setStoragePct(typeof p === "number" && !Number.isNaN(p) ? Math.round(Math.min(100, Math.max(0, p))) : 0);
    };
    void load();
    const id = window.setInterval(() => void load(), 60_000);
    return () => { alive = false; window.clearInterval(id); };
  }, []);

  const cycleTheme = () => {
    const order: Array<"system" | "light" | "dark"> = ["system", "light", "dark"];
    const i = order.indexOf(theme === "system" || theme === "light" || theme === "dark" ? theme : "system");
    const next = order[(i + 1) % order.length];
    setTheme(next);
    onNotify(`Theme: ${next === "system" ? "System" : next === "dark" ? "Dark" : "Light"}`, "info");
  };

  const openNewChat = () => { newConversation(); navigate("/welcome"); };
  const openSession = (id: string) => { switchSession(id); navigate("/welcome"); };

  // ── Collapsed icon-only sidebar ──────────────────────────────────────────
  if (collapsed) {
    return (
      <aside className={`${ASIDE_BASE} w-[56px] py-4`}>
        <div className="flex flex-col items-center gap-1">
          <Link to="/welcome" title="Welcome page" aria-label="Open UniFlo welcome page" className="mb-1 rounded-[14px] p-2 transition hover:bg-white/30 dark:hover:bg-white/[0.07]">
            <BrandMark className="h-7 w-7" />
          </Link>

          <nav className="flex flex-1 flex-col items-center gap-1">
            {NAV.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                title={item.title}
                className={({ isActive }) =>
                  [
                    "flex h-9 w-9 items-center justify-center rounded-[12px] border transition",
                    isActive
                      ? "border-white/70 bg-white/34 text-ink shadow-[inset_0_1px_0_rgba(255,255,255,0.74)] dark:border-[rgba(120,100,255,0.22)] dark:bg-[rgba(80,60,200,0.18)] dark:text-onDark"
                      : "border-transparent text-ink/60 hover:border-white/48 hover:bg-white/22 hover:text-ink dark:text-onDark/55 dark:hover:bg-white/[0.05]",
                  ].join(" ")
                }
              >
                <item.Icon className="h-5 w-5" />
              </NavLink>
            ))}
          </nav>
        </div>

        <div className="mt-auto flex flex-col items-center gap-2 pb-2">
          <div className="flex justify-center">
            <StorageRing pct={storagePct} collapsed />
          </div>
          <button
            type="button"
            title="Expand sidebar"
            onClick={onToggleCollapse}
            className="flex h-8 w-8 items-center justify-center rounded-[10px] border border-white/40 bg-white/20 text-ink-muted transition hover:bg-white/34 dark:border-white/10 dark:bg-white/[0.045] dark:text-onDark/55"
          >
            <ChevronRight />
          </button>
        </div>
      </aside>
    );
  }

  // ── Expanded sidebar ─────────────────────────────────────────────────────
  return (
    <aside className={`${ASIDE_BASE} w-[232px] px-4 py-5`}>
      <div className="flex items-center justify-between gap-2">
        <Link
          to="/welcome"
          title="Open welcome page"
          aria-label="Open UniFlo welcome page"
          className="flex min-w-0 flex-1 items-center gap-3 rounded-[18px] px-3 py-2.5 text-left transition hover:bg-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#24368f]/30 dark:hover:bg-white/[0.07]"
        >
          <BrandMark className="h-9 w-9 shrink-0" />
          <BrandWordmark className="min-w-0 truncate text-[20px] font-semibold" />
        </Link>
        <button
          type="button"
          title="Collapse sidebar"
          onClick={onToggleCollapse}
          className="flex h-7 w-7 shrink-0 items-center justify-center rounded-[10px] border border-white/40 bg-white/20 text-ink-muted transition hover:bg-white/34 dark:border-white/10 dark:bg-white/[0.045] dark:text-onDark/55"
        >
          <ChevronLeft />
        </button>
      </div>

      <nav className="mt-6 flex min-h-0 flex-1 flex-col gap-1.5 overflow-y-auto pr-1">
        {NAV.map((item) => (
          <div key={item.to}>
            <NavLink
              to={item.to}
              end={item.end}
              title={item.title}
              className={({ isActive }) =>
                [
                  "group flex h-[52px] items-center gap-3 rounded-[15px] border px-4 text-[15px] font-medium transition",
                  isActive
                    ? "border-white/70 bg-white/34 text-ink shadow-[inset_0_1px_0_rgba(255,255,255,0.74),0_12px_30px_rgba(120,83,62,0.12)] dark:border-[rgba(120,100,255,0.22)] dark:bg-[rgba(80,60,200,0.18)] dark:text-onDark dark:shadow-[0_8px_20px_rgba(80,50,200,0.22)]"
                    : "border-transparent text-ink/75 hover:border-white/48 hover:bg-white/22 hover:text-ink dark:text-onDark/65 dark:hover:border-white/[0.08] dark:hover:bg-white/[0.05]",
                ].join(" ")
              }
            >
              {({ isActive }) => (
                <>
                  <span className={["flex h-6 w-6 shrink-0 items-center justify-center", isActive ? "opacity-100" : "opacity-75 group-hover:opacity-95"].join(" ")}>
                    <item.Icon className="h-full w-full" />
                  </span>
                  <span className="flex-1">{item.label}</span>
                </>
              )}
            </NavLink>

            {/* Chat sessions sub-list */}
            {item.to === "/welcome" && isChatTab ? (
              <div className="mt-1.5 rounded-[15px] border border-white/38 bg-white/18 p-2 shadow-[inset_0_1px_0_rgba(255,255,255,0.54)] dark:border-white/10 dark:bg-white/[0.04]">
                <button
                  type="button"
                  onClick={openNewChat}
                  className="mb-2 flex h-9 w-full items-center justify-center rounded-[12px] bg-[#20337f] px-3 text-sm font-semibold text-white shadow-[0_10px_22px_rgba(32,51,127,0.20)] transition hover:bg-[#172761] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#24368f]/30 dark:bg-white/[0.12] dark:text-onDark dark:hover:bg-white/[0.18]"
                >
                  + New Chat
                </button>

                <button
                  type="button"
                  onClick={() => setSessionsOpen((o) => !o)}
                  className="flex w-full items-center gap-1.5 px-1 pb-0.5 text-[10px] font-medium uppercase tracking-[0.10em] text-caption transition hover:text-ink dark:text-onDark/50 dark:hover:text-onDark/80"
                >
                  <span className="flex-1 text-left">Recent</span>
                  <ChevronDown open={sessionsOpen} />
                </button>

                {sessionsOpen ? (
                  ordered.length === 0 ? (
                    <p className="px-1 py-2 text-xs text-caption dark:text-onDark/55">No records</p>
                  ) : (
                    <ul className="mt-1 max-h-[min(30dvh,16rem)] space-y-1 overflow-y-auto pr-1">
                      {ordered.map((s) => {
                        const active = s.id === sessionId;
                        return (
                          <li key={s.id}>
                            <div
                              className={[
                                "group flex items-start gap-1 rounded-[11px] border px-2 py-2 transition",
                                active
                                  ? "border-white/60 bg-white/34 dark:border-white/12 dark:bg-white/[0.075]"
                                  : "border-transparent hover:border-white/36 hover:bg-white/20 dark:hover:border-white/[0.08] dark:hover:bg-white/[0.055]",
                              ].join(" ")}
                            >
                              <button
                                type="button"
                                title={s.title}
                                onClick={() => openSession(s.id)}
                                className="min-w-0 flex-1 text-left focus-visible:outline-none"
                              >
                                <span className={["line-clamp-2 text-xs font-semibold leading-snug", active ? "text-[#20337f] dark:text-onDark" : "text-ink/78 dark:text-onDark/74"].join(" ")}>
                                  {s.title}
                                </span>
                                <span className="mt-0.5 block text-[10px] text-caption dark:text-onDark/45">
                                  {formatTime(s.updatedAt)}
                                </span>
                              </button>
                              <button
                                type="button"
                                title="Delete this chat"
                                onClick={(e) => { e.stopPropagation(); removeSession(s.id); }}
                                className="shrink-0 rounded-md px-1 text-xs text-caption opacity-0 transition hover:bg-danger/10 hover:text-danger group-hover:opacity-100 dark:text-onDark/45"
                              >
                                x
                              </button>
                            </div>
                          </li>
                        );
                      })}
                    </ul>
                  )
                ) : null}
              </div>
            ) : null}
          </div>
        ))}
      </nav>

      <div className="mt-auto shrink-0 space-y-3 pt-4">
        <div className="rounded-[18px] border border-white/45 bg-white/25 p-3 shadow-[inset_0_1px_0_rgba(255,255,255,0.60)] backdrop-blur-xl dark:border-white/10 dark:bg-white/[0.055] dark:shadow-[inset_0_1px_0_rgba(255,255,255,0.07)]">
          <p className="text-center text-[13px] font-medium text-ink dark:text-onDark">Storage Health</p>
          <p className="mt-0.5 text-center text-[11px] text-caption dark:text-onDark/55">Disk usage · click for details</p>
          <div className="mt-3 flex justify-center">
            <StorageRing pct={storagePct} />
          </div>
        </div>

        <button
          type="button"
          onClick={cycleTheme}
          className="flex h-[52px] w-full items-center gap-3 rounded-[15px] border border-white/44 bg-white/20 px-4 text-left text-[15px] font-medium text-ink transition hover:bg-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#24368f]/30 dark:border-white/10 dark:bg-white/[0.045] dark:text-onDark dark:hover:bg-white/[0.07]"
        >
          <ProtoIconSliders className="h-6 w-6" />
          <span>Customize Appearance</span>
        </button>

        <button
          type="button"
          onClick={() => onNotify(apiConnected ? "API connected" : "API not detected: please run `uniflo serve`", apiConnected ? "ok" : "info")}
          className="flex w-full items-center gap-2 px-2 text-left text-[11px] text-caption transition hover:text-ink dark:text-onDark/52 dark:hover:text-onDark"
        >
          <ProtoIconBell className="h-4 w-4" />
          <span className={`h-1.5 w-1.5 rounded-full ${apiConnected ? "bg-success" : "bg-warn"}`} />
          <span>{apiConnected ? "Running" : "Waiting for service"}</span>
        </button>
      </div>
    </aside>
  );
}
