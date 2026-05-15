import { useEffect, useMemo, useState } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { useAppState } from "@/context/AppState";
import { useChatSession } from "@/context/ChatSessionContext";
import { fetchHealth, fetchWorkspaceStats } from "@/lib/api";
import { BrandMark } from "./BrandMark";
import { BrandWordmark } from "./BrandWordmark";
import { StorageRing } from "./StorageRing";
import {
  ProtoIconArrowRight,
  ProtoIconBell,
  ProtoIconChat,
  ProtoIconClock,
  ProtoIconFlow,
  ProtoIconFocus,
  ProtoIconHome,
  ProtoIconInsights,
  ProtoIconMemory,
  ProtoIconPaperclip,
  ProtoIconSearch,
  ProtoIconSettings,
  ProtoIconSliders,
  ProtoIconStar,
} from "./PrototypeIcons";

/** develop 主导航 + workspace-v2-merge 的检索 / 市场 / 资料库 / 技能 / 存储 / 整理 */
const NAV = [
  { to: "/", label: "首页", title: "Home", Icon: ProtoIconHome, end: true },
  { to: "/chat", label: "对话", title: "对话", Icon: ProtoIconChat, end: true },
  { to: "/workspace", label: "Flow", title: "任务工作台", Icon: ProtoIconFlow, end: true },
  { to: "/search", label: "检索", title: "智能检索", Icon: ProtoIconSearch, end: true },
  { to: "/settings/memory", label: "Memories", title: "记忆", Icon: ProtoIconMemory, end: true },
  { to: "/summarize", label: "Insights", title: "洞察", Icon: ProtoIconInsights, end: true },
  { to: "/market", label: "市场", title: "应用市场", Icon: ProtoIconStar, end: true },
  { to: "/settings/library", label: "资料库", title: "资料库", Icon: ProtoIconPaperclip, end: false },
  { to: "/settings/skills", label: "技能", title: "技能管理", Icon: ProtoIconFocus, end: false },
  { to: "/storage", label: "存储", title: "存储", Icon: ProtoIconClock, end: true },
  { to: "/settings/organize", label: "整理", title: "桌面整理", Icon: ProtoIconArrowRight, end: true },
  { to: "/settings", label: "Settings", title: "设置", Icon: ProtoIconSettings, end: true },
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

export function Sidebar({ onNotify }: { onNotify: (msg: string, tone?: "ok" | "err" | "info") => void }) {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const { theme, setTheme, apiConnected, setApiConnected } = useAppState();
  const { sessionId, sessions, newConversation, switchSession, removeSession } = useChatSession();
  const [storagePct, setStoragePct] = useState(0);
  const isChatTab = pathname === "/chat";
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
    return () => {
      alive = false;
      window.clearInterval(id);
    };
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
    return () => {
      alive = false;
      window.clearInterval(id);
    };
  }, []);

  const cycleTheme = () => {
    const order: Array<"system" | "light" | "dark"> = ["system", "light", "dark"];
    const i = order.indexOf(theme === "system" || theme === "light" || theme === "dark" ? theme : "system");
    const next = order[(i + 1) % order.length];
    setTheme(next);
    onNotify(`主题：${next === "system" ? "跟随系统" : next === "dark" ? "夜间" : "日间"}`, "info");
  };

  const openNewChat = () => {
    newConversation();
    navigate("/chat");
  };

  const openSession = (id: string) => {
    switchSession(id);
    navigate("/chat");
  };

  return (
    <aside className="z-20 hidden h-[calc(100%-1.5rem)] w-[232px] shrink-0 flex-col overflow-hidden border border-white/55 bg-white/30 px-4 py-5 shadow-[0_24px_70px_rgba(70,54,95,0.14),inset_0_1px_0_rgba(255,255,255,0.70)] backdrop-blur-2xl md:m-3 md:flex md:rounded-[24px] dark:border-white/[0.07] dark:bg-[rgba(10,12,28,0.78)] dark:shadow-[0_24px_70px_rgba(0,0,0,0.44),inset_0_1px_0_rgba(255,255,255,0.06)] dark:backdrop-blur-2xl">
      <Link
        to="/welcome"
        title="欢迎页"
        aria-label="UniFlo 欢迎页"
        className="flex items-center gap-3 rounded-[18px] px-3 py-2.5 text-left transition hover:bg-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#24368f]/30 dark:hover:bg-white/[0.07]"
      >
        <BrandMark className="h-9 w-9 shrink-0" />
        <BrandWordmark className="min-w-0 truncate text-[20px] font-semibold" />
      </Link>

      <nav className="mt-9 flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto pr-1">
        {NAV.map((item) => (
          <div key={item.to}>
            <NavLink
              to={item.to}
              end={item.end}
              title={item.title}
              className={({ isActive }) =>
                [
                  "group flex h-[58px] items-center gap-3 rounded-[15px] border px-5 text-[15px] font-medium transition",
                  isActive
                    ? "border-white/70 bg-white/34 text-ink shadow-[inset_0_1px_0_rgba(255,255,255,0.74),0_12px_30px_rgba(120,83,62,0.12)] dark:border-[rgba(120,100,255,0.22)] dark:bg-[rgba(80,60,200,0.18)] dark:text-onDark dark:shadow-[0_8px_20px_rgba(80,50,200,0.22)]"
                    : "border-transparent text-ink/75 hover:border-white/48 hover:bg-white/22 hover:text-ink dark:text-onDark/65 dark:hover:border-white/[0.08] dark:hover:bg-white/[0.05]",
                ].join(" ")
              }
            >
              {({ isActive }) => (
                <>
                  <span
                    className={[
                      "flex h-6 w-6 shrink-0 items-center justify-center",
                      isActive ? "opacity-100" : "opacity-75 group-hover:opacity-95",
                    ].join(" ")}
                  >
                    <item.Icon className="h-full w-full" />
                  </span>
                  <span>{item.label}</span>
                </>
              )}
            </NavLink>

            {item.to === "/chat" && isChatTab ? (
              <div className="mt-2 rounded-[15px] border border-white/38 bg-white/18 p-2 shadow-[inset_0_1px_0_rgba(255,255,255,0.54)] dark:border-white/10 dark:bg-white/[0.04]">
                <button
                  type="button"
                  onClick={openNewChat}
                  className="mb-2 flex h-10 w-full items-center justify-center rounded-[12px] bg-[#20337f] px-3 text-sm font-semibold text-white shadow-[0_10px_22px_rgba(32,51,127,0.20)] transition hover:bg-[#172761] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#24368f]/30 dark:bg-white/[0.12] dark:text-onDark dark:hover:bg-white/[0.18]"
                >
                  + 新建对话
                </button>
                <p className="px-1 pb-1 text-[10px] font-medium uppercase tracking-[0.10em] text-caption dark:text-onDark/50">
                  最近
                </p>
                {ordered.length === 0 ? (
                  <p className="px-1 py-2 text-xs text-caption dark:text-onDark/55">暂无记录</p>
                ) : (
                  <ul className="max-h-[min(34dvh,18rem)] space-y-1 overflow-y-auto pr-1">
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
                              <span
                                className={[
                                  "line-clamp-2 text-xs font-semibold leading-snug",
                                  active ? "text-[#20337f] dark:text-onDark" : "text-ink/78 dark:text-onDark/74",
                                ].join(" ")}
                              >
                                {s.title}
                              </span>
                              <span className="mt-0.5 block text-[10px] text-caption dark:text-onDark/45">
                                {formatTime(s.updatedAt)}
                              </span>
                            </button>
                            <button
                              type="button"
                              title="删除此会话"
                              onClick={(e) => {
                                e.stopPropagation();
                                removeSession(s.id);
                              }}
                              className="shrink-0 rounded-md px-1 text-xs text-caption opacity-0 transition hover:bg-danger/10 hover:text-danger group-hover:opacity-100 dark:text-onDark/45"
                            >
                              x
                            </button>
                          </div>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </div>
            ) : null}
          </div>
        ))}
      </nav>

      <div className="mt-auto shrink-0 space-y-4 pt-6">
        <div className="rounded-[18px] border border-white/45 bg-white/25 p-4 shadow-[inset_0_1px_0_rgba(255,255,255,0.60)] backdrop-blur-xl dark:border-white/10 dark:bg-white/[0.055] dark:shadow-[inset_0_1px_0_rgba(255,255,255,0.07)]">
          <p className="text-center text-[13px] font-medium text-ink dark:text-onDark">存储健康度</p>
          <p className="mt-0.5 text-center text-[11px] text-caption dark:text-onDark/55">磁盘已用 · 点击详情</p>
          <div className="mt-3 flex justify-center">
            <StorageRing pct={storagePct} />
          </div>
        </div>

        <button
          type="button"
          onClick={cycleTheme}
          className="flex h-[58px] w-full items-center gap-3 rounded-[15px] border border-white/44 bg-white/20 px-5 text-left text-[15px] font-medium text-ink transition hover:bg-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#24368f]/30 dark:border-white/10 dark:bg-white/[0.045] dark:text-onDark dark:hover:bg-white/[0.07]"
        >
          <ProtoIconSliders className="h-6 w-6" />
          <span>定制外观</span>
        </button>

        <button
          type="button"
          onClick={() => onNotify(apiConnected ? "API 已连接" : "未检测到 API：请运行 uniflo serve", apiConnected ? "ok" : "info")}
          className="flex w-full items-center gap-2 px-2 text-left text-[11px] text-caption transition hover:text-ink dark:text-onDark/52 dark:hover:text-onDark"
        >
          <ProtoIconBell className="h-4 w-4" />
          <span className={`h-1.5 w-1.5 rounded-full ${apiConnected ? "bg-success" : "bg-warn"}`} />
          <span>{apiConnected ? "运行中" : "等待服务"}</span>
        </button>
      </div>
    </aside>
  );
}
