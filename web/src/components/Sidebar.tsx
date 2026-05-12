import { useEffect, useMemo, useRef, useState } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { useAppState } from "@/context/AppState";
import { useChatSession } from "@/context/ChatSessionContext";
import { useWorkspaceDiskPercent } from "@/hooks/useWorkspaceStats";
import { fetchHealth } from "@/lib/api";
import { isImeComposingKeyEvent } from "@/lib/keyboardIme";
import { sessionHasTaskWorkspaceBinding } from "@/lib/sessionTaskWorkspace";
import { BrandMark } from "./BrandMark";
import { BrandWordmark } from "./BrandWordmark";
import { StorageRing } from "./StorageRing";
import {
  UniFloIconBell,
  UniFloIconChevronUp,
  UniFloIconChevronsLeft,
  UniFloIconChevronsRight,
  UniFloIconClose,
  UniFloIconDiamondTiny,
  UniFloIconEdit,
  UniFloIconMenu,
  UniFloIconSearch,
  UniFloIconSettings,
  UniFloIconSummarize,
  UniFloIconTheme,
  UniFloIconUserOrb,
  UniFloIconWorkspace,
} from "./UniFloIcons";

const NAV = [
  { to: "/workspace", label: "工作台", title: "任务工作台", Icon: UniFloIconWorkspace },
  { to: "/search", label: "检索", title: "智能检索", Icon: UniFloIconSearch },
  { to: "/summarize", label: "提炼", title: "内容提炼", Icon: UniFloIconSummarize },
  { to: "/settings", label: "调校", title: "系统调校", Icon: UniFloIconSettings },
] as const;

const SECONDARY_NAV = [
  { to: "/library", label: "资料库", title: "资料库", Icon: UniFloIconSearch },
  { to: "/storage", label: "存储", title: "存储", Icon: UniFloIconWorkspace },
  { to: "/settings/organize", label: "整理", title: "桌面整理", Icon: UniFloIconSettings },
] as const;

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

function sessionInitial(title: string): string {
  const t = title.trim();
  if (!t) return "·";
  const ch = [...t][0];
  return ch ?? "·";
}

export function Sidebar({ onNotify }: { onNotify: (msg: string, tone?: "ok" | "err" | "info") => void }) {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const isAiHome = pathname === "/";
  const {
    theme,
    setTheme,
    sidebarCollapsed,
    setSidebarCollapsed,
    rightSidebarCollapsed,
    setRightSidebarCollapsed,
    apiConnected,
    setApiConnected,
  } = useAppState();
  const { sessionId, sessions, newConversation, switchSession, removeSession, renameSession } =
    useChatSession();
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [renameDraft, setRenameDraft] = useState("");
  const skipRenameBlurRef = useRef(false);
  const diskPct = useWorkspaceDiskPercent();
  const w = sidebarCollapsed ? "md:w-20" : "md:w-[220px]";
  const shell = "border border-warmBorder bg-cream md:m-3 md:rounded-panel md:self-stretch dark:border-night-border panel-night";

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

  const cycleTheme = () => {
    const order: Array<"system" | "light" | "dark"> = ["system", "light", "dark"];
    const i = order.indexOf(theme === "system" || theme === "light" || theme === "dark" ? theme : "system");
    const next = order[(i + 1) % order.length];
    setTheme(next);
    onNotify(`主题：${next === "system" ? "跟随系统" : next === "dark" ? "深色" : "浅色"}`);
  };

  const newChat = () => {
    newConversation();
    if (!isAiHome) navigate("/");
  };

  /** 会话列表仅在 AI Home 渲染正文；其它路由切换会话后需跳转，否则用户看不到所选对话。 */
  const selectSession = (id: string) => {
    switchSession(id);
    if (!isAiHome) navigate("/");
  };

  const chatCollapsed = rightSidebarCollapsed;
  const iconBtnClass =
    "rounded-full p-2 text-caption transition hover:bg-charcoal/[0.06] hover:text-charcoal focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/35 dark:text-onDark/70 dark:hover:bg-onDark/[0.08] dark:hover:text-onDark";
  /** 窄栏：统一 40×40 触控格，避免宽窄不一与文字竖排 */
  const tileBase =
    "flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border text-sm font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/30";
  const tileIdle = `${tileBase} border-warmBorder bg-cream text-charcoal hover:border-charcoal/20 hover:bg-surfaceSoft dark:border-night-border dark:bg-night-soft dark:text-onDark dark:hover:border-onDark/30 dark:hover:bg-night-highlight`;
  const tileActive = `${tileBase} border-brand bg-surfaceSoft text-brand shadow-none ring-1 ring-brand/25 dark:border-night-border dark:!bg-night-elevated dark:text-brand dark:ring-1 dark:ring-goldNight-muted/25`;
  /** 导航选中：深色下须压过 bg-surfaceSoft/bg-cream，否则会出现浅底+浅字 */
  const navTileActive = `${tileBase} border-brand bg-surfaceSoft text-charcoal ring-1 ring-brand/25 dark:border-night-border dark:!bg-night-elevated dark:!text-onDark dark:ring-1 dark:ring-goldNight-muted/20`;

  const edgeToggleTitle = sidebarCollapsed ? "展开侧边栏" : "收起侧边栏";

  const quickIconsRow = (
    <div
      className={
        sidebarCollapsed
          ? "mx-auto flex w-10 flex-col items-stretch gap-2 py-0.5"
          : "rounded-card border border-warmBorder bg-cream py-2.5 dark:border-night-border dark:bg-night-soft flex items-center justify-center gap-1"
      }
    >
      <button
        type="button"
        className={sidebarCollapsed ? tileIdle : iconBtnClass}
        title="通知"
        onClick={() => onNotify("暂无新通知", "info")}
      >
        <UniFloIconBell className="h-5 w-5" />
      </button>
      <button type="button" className={sidebarCollapsed ? tileIdle : iconBtnClass} title="切换主题" onClick={cycleTheme}>
        <UniFloIconTheme className="h-5 w-5" />
      </button>
      <div
        className={
          sidebarCollapsed
            ? `${tileIdle} overflow-hidden p-0`
            : "flex h-9 w-9 shrink-0 items-center justify-center overflow-hidden rounded-full border border-warmBorder bg-surfaceSoft p-0 dark:border-night-border dark:bg-night-soft"
        }
        title="用户"
      >
        <UniFloIconUserOrb className="h-full w-full max-h-[2.25rem] max-w-[2.25rem]" letter="U" />
      </div>
    </div>
  );

  const chatListToggleBtn = (
    <button
      type="button"
      className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-xs leading-none text-caption transition hover:bg-charcoal/[0.06] hover:text-charcoal focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/30 dark:text-onDark/55 dark:hover:bg-onDark/[0.08] dark:hover:text-onDark"
      title={chatCollapsed ? "展开会话列表" : "收起会话列表"}
      aria-expanded={!chatCollapsed}
      onClick={() => setRightSidebarCollapsed(!chatCollapsed)}
    >
      {chatCollapsed ? <UniFloIconChevronsLeft className="h-4 w-4" /> : <UniFloIconChevronsRight className="h-4 w-4" />}
    </button>
  );

  const narrowChatColumn = (
    <div className="flex shrink-0 flex-col overflow-hidden rounded-xl border border-warmBorder bg-surfaceSoft dark:border-night-border dark:bg-night-soft">
      <div className="flex shrink-0 flex-col items-center gap-2 p-1.5">
        <button
          type="button"
          onClick={newChat}
          title="新建对话"
          className={`btn-brand shrink-0 ${tileBase} h-10 w-10 border-0 text-base leading-none shadow-sm`}
        >
          +
        </button>
        <button
          type="button"
          className={`${tileIdle} shrink-0 text-xs font-semibold leading-none`}
          title={chatCollapsed ? "展开会话列表" : "收起会话列表"}
          aria-expanded={!chatCollapsed}
          onClick={() => setRightSidebarCollapsed(!chatCollapsed)}
        >
          {chatCollapsed ? <UniFloIconMenu className="h-4 w-4" /> : <UniFloIconChevronUp className="h-4 w-4" />}
        </button>

        {!chatCollapsed && (
          <div className="flex max-h-[min(45dvh,17.5rem)] w-full flex-col items-center gap-1.5 overflow-y-auto overflow-x-hidden overscroll-contain [scrollbar-width:thin]">
            {ordered.length === 0 ? (
              <span className={`${tileIdle} text-[10px] font-normal text-caption`} title="暂无会话">
                —
              </span>
            ) : (
              <>
                {ordered.slice(0, 6).map((s) => {
                  const active = s.id === sessionId;
                  return (
                    <button
                      key={s.id}
                      type="button"
                      title={`${s.title}\n${formatTime(s.updatedAt)}`}
                      onClick={() => selectSession(s.id)}
                      className={active ? tileActive : `${tileIdle} text-[12px] font-semibold text-caption hover:text-charcoal dark:hover:text-onDark`}
                    >
                      <span className="relative inline-flex items-center gap-0.5">
                        {sessionInitial(s.title)}
                        {sessionHasTaskWorkspaceBinding(s.id) ? (
                          <span className="inline-flex shrink-0" title="已绑定任务工作区">
                            <UniFloIconDiamondTiny className="h-2 w-2" />
                          </span>
                        ) : null}
                      </span>
                    </button>
                  );
                })}
                {ordered.length > 6 ? (
                  <span
                    className="text-[9px] font-medium leading-none tabular-nums text-caption dark:text-onDark/50"
                    title={`另有 ${ordered.length - 6} 条会话`}
                  >
                    +{ordered.length - 6}
                  </span>
                ) : null}
              </>
            )}
          </div>
        )}
      </div>
    </div>
  );

  /** 宽侧栏：品牌与会话区同一卡片；高度随历史条数增长，至 max 后列表内滚动 */
  const expandedBrandAndChat = (
    <div className="flex shrink-0 flex-col overflow-hidden rounded-panel border border-hairline bg-cream shadow-card dark:border-night-border dark:bg-night-soft">
      <div className="flex shrink-0 items-center gap-1 border-b border-warmBorder/60 px-2 py-2 dark:border-night-border/50">
        <Link
          to="/welcome"
          title="欢迎页"
          aria-label="UniFlo 欢迎页"
          className={
            "flex min-w-0 flex-1 items-center gap-2.5 rounded-lg px-1 py-0.5 text-left transition " +
            "hover:bg-charcoal/[0.06] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/30 " +
            "dark:hover:bg-onDark/[0.08]"
          }
        >
          <BrandMark className="h-7 w-7 shrink-0 text-charcoal dark:text-onDark" />
          <BrandWordmark className="min-w-0 truncate text-[14px]" />
        </Link>
        <button
          type="button"
          onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
          title={edgeToggleTitle}
          aria-label={edgeToggleTitle}
          className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-xs leading-none text-caption transition hover:bg-charcoal/[0.06] hover:text-charcoal focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/30 dark:text-onDark/55 dark:hover:bg-onDark/[0.08] dark:hover:text-onDark"
        >
          <UniFloIconChevronsLeft className="h-4 w-4" aria-hidden />
        </button>
        {chatListToggleBtn}
      </div>

      {!chatCollapsed ? (
        <div className="flex flex-col gap-1.5 p-2">
          <div className="shrink-0 flex flex-col gap-1.5">
            <button
              type="button"
              onClick={newChat}
              title="新建对话"
              className="btn-brand w-full rounded-btn py-1.5 text-[11px] font-medium shadow-lift"
            >
              新建对话
            </button>
          </div>

          <div className="flex min-h-0 flex-col">
            <div className="mb-0.5 flex shrink-0 items-center justify-between gap-2 px-0.5">
              <span className="text-[9px] font-semibold uppercase tracking-[0.05em] text-caption/90 dark:text-onDark/50">
                历史
              </span>
              {ordered.length > 0 ? (
                <span className="text-[9px] tabular-nums text-caption/60 dark:text-onDark/40">{ordered.length}</span>
              ) : null}
            </div>
            <div className="max-h-[min(45dvh,17.5rem)] overflow-y-auto overscroll-contain [scrollbar-width:thin]">
              {ordered.length === 0 ? (
                <p className="rounded-md bg-surfaceSoft px-2 py-2 text-center text-[10px] leading-snug text-caption dark:bg-night-soft dark:text-onDark/45">
                  暂无会话
                </p>
              ) : (
                <ul className="space-y-0.5 pb-0.5">
                  {ordered.map((s) => {
                    const active = s.id === sessionId;
                    const isRenaming = renamingId === s.id;
                    return (
                      <li key={s.id}>
                        <div
                          className={[
                            "group flex overflow-hidden rounded-md transition",
                            active
                              ? "bg-brand/10 ring-1 ring-brand/20 dark:bg-night-highlight dark:ring-1 dark:ring-goldNight-muted/20"
                              : "bg-transparent hover:bg-surfaceSoft dark:hover:bg-night-soft",
                          ].join(" ")}
                        >
                          {isRenaming ? (
                            <div className="flex min-w-0 flex-1 items-center px-1.5 py-0.5">
                              <input
                                value={renameDraft}
                                onChange={(e) => setRenameDraft(e.target.value)}
                                onClick={(e) => e.stopPropagation()}
                                onKeyDown={(e) => {
                                  if (e.key === "Enter") {
                                    if (isImeComposingKeyEvent(e)) return;
                                    e.preventDefault();
                                    skipRenameBlurRef.current = true;
                                    renameSession(s.id, renameDraft);
                                    setRenamingId(null);
                                    return;
                                  }
                                  if (e.key === "Escape") {
                                    e.preventDefault();
                                    skipRenameBlurRef.current = true;
                                    setRenamingId(null);
                                  }
                                }}
                                onBlur={() => {
                                  if (skipRenameBlurRef.current) {
                                    skipRenameBlurRef.current = false;
                                    return;
                                  }
                                  renameSession(s.id, renameDraft);
                                  setRenamingId(null);
                                }}
                                className="min-w-0 flex-1 rounded-md border border-brand/35 bg-cream px-1.5 py-0.5 text-[11px] text-charcoal focus:outline-none focus:ring-2 focus:ring-brand/30 dark:bg-night-soft dark:text-onDark"
                                maxLength={80}
                                aria-label="重命名对话"
                                autoFocus
                              />
                            </div>
                          ) : (
                            <button
                              type="button"
                              title={`${s.title} · ${formatTime(s.updatedAt)}`}
                              onClick={() => selectSession(s.id)}
                              className="flex min-w-0 flex-1 items-baseline gap-1.5 px-1.5 py-1 text-left"
                            >
                              <span
                                className={[
                                  "min-w-0 flex-1 truncate text-[11px] leading-tight text-charcoal dark:text-onDark",
                                  active ? "font-semibold" : "font-normal",
                                ].join(" ")}
                              >
                                {s.title}
                              </span>
                              {sessionHasTaskWorkspaceBinding(s.id) ? (
                                <span className="inline-flex shrink-0" title="本对话绑定了任务工作区" aria-hidden>
                                  <UniFloIconDiamondTiny className="h-3 w-3" />
                                </span>
                              ) : null}
                              <span className="shrink-0 tabular-nums text-[9px] text-caption dark:text-onDark/42">
                                {formatTime(s.updatedAt)}
                              </span>
                            </button>
                          )}
                          {!isRenaming ? (
                            <>
                              <button
                                type="button"
                                title="重命名"
                                aria-label="重命名此会话"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  setRenamingId(s.id);
                                  setRenameDraft(s.title);
                                }}
                                className="flex w-6 shrink-0 items-center justify-center self-stretch text-caption/55 opacity-0 transition hover:bg-brand/10 hover:text-brand group-hover:opacity-100 dark:text-onDark/40"
                              >
                                <UniFloIconEdit className="h-3.5 w-3.5" />
                              </button>
                              <button
                                type="button"
                                title="删除此会话"
                                aria-label="删除此会话"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  removeSession(s.id);
                                }}
                                className="flex w-6 shrink-0 items-center justify-center self-stretch text-caption/50 opacity-0 transition hover:bg-danger/10 hover:text-danger group-hover:opacity-100 dark:text-onDark/35"
                              >
                                <UniFloIconClose className="h-3.5 w-3.5" />
                              </button>
                            </>
                          ) : null}
                        </div>
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );

  return (
    <aside className={`z-20 hidden h-full min-h-0 shrink-0 flex-col overflow-hidden py-3 md:flex ${sidebarCollapsed ? "px-1.5" : "pl-2 pr-3"} ${shell} ${w}`}>
      {sidebarCollapsed ? (
        <>
          <div className="flex shrink-0 flex-col items-center gap-1.5 border-b border-warmBorder/60 pb-2 dark:border-night-border/50">
            <Link
              to="/welcome"
              title="欢迎页"
              aria-label="UniFlo 欢迎页"
              className={
                "flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-warmBorder bg-surfaceSoft text-caption shadow-sm transition " +
                "hover:border-charcoal/25 hover:bg-surfaceCard hover:text-charcoal " +
                "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/30 " +
                "dark:border-night-border dark:bg-night-soft dark:text-onDark/85 dark:hover:border-onDark/25 dark:hover:bg-night-highlight dark:hover:text-onDark"
              }
            >
              <BrandMark className="h-7 w-7 shrink-0 text-charcoal dark:text-onDark" />
            </Link>
            <button
              type="button"
              onClick={() => setSidebarCollapsed(false)}
              title={edgeToggleTitle}
              aria-label={edgeToggleTitle}
              className={
                "flex h-9 w-10 shrink-0 items-center justify-center rounded-lg border border-warmBorder bg-surfaceSoft/80 text-caption shadow-sm transition " +
                "hover:border-charcoal/25 hover:bg-surfaceCard hover:text-charcoal " +
                "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/30 " +
                "dark:border-night-border/90 dark:bg-night-soft/80 dark:text-onDark/85 dark:hover:border-onDark/30 dark:hover:bg-night-highlight dark:hover:text-onDark"
              }
            >
              <UniFloIconChevronsRight className="h-3.5 w-3.5" aria-hidden />
            </button>
          </div>
          <div className="mt-2 flex shrink-0 flex-col overflow-hidden">
            {narrowChatColumn}
          </div>
          <nav className="shrink-0 space-y-1 pt-2">
            {NAV.map((item, index) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/settings" ? false : true}
                title={item.title}
                className={({ isActive }) =>
                  [
                    "flex items-center gap-3 text-sm transition",
                    index === 0 ? "font-medium tracking-tight" : "font-normal",
                    isActive ? `${navTileActive} mx-auto` : `${tileIdle} mx-auto`,
                  ].join(" ")
                }
              >
                {({ isActive }) => (
                  <>
                    <span
                      className={[
                        "flex h-5 w-5 shrink-0 items-center justify-center",
                        !isActive ? "opacity-[0.72]" : "",
                      ].join(" ")}
                    >
                      <item.Icon className="h-full w-full" />
                    </span>
                  </>
                )}
              </NavLink>
            ))}
            <div className="my-2 border-t border-warmBorder/60 dark:border-night-border/50" />
            {SECONDARY_NAV.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                title={item.title}
                className={({ isActive }) =>
                  [
                    "flex items-center gap-3 text-sm transition",
                    isActive ? `${navTileActive} mx-auto` : `${tileIdle} mx-auto`,
                  ].join(" ")
                }
              >
                {({ isActive }) => (
                  <span
                    className={[
                      "flex h-5 w-5 shrink-0 items-center justify-center",
                      !isActive ? "opacity-[0.62]" : "",
                    ].join(" ")}
                  >
                    <item.Icon className="h-full w-full" />
                  </span>
                )}
              </NavLink>
            ))}
          </nav>
        </>
      ) : (
        <>
          {expandedBrandAndChat}
          <nav className="shrink-0 space-y-1 pt-2">
            {NAV.map((item, index) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/settings" ? false : true}
                title={item.title}
                className={({ isActive }) =>
                  [
                    "flex items-center gap-3 text-sm transition",
                    index === 0 ? "font-medium tracking-tight" : "font-normal",
                    "rounded-btn px-3 py-2.5",
                    isActive
                      ? "border border-hairline bg-surfaceCard text-charcoal dark:border-night-border dark:!bg-night-elevated dark:!text-onDark"
                      : "border border-transparent text-charcoal hover:bg-surfaceSoft dark:text-onDark dark:hover:bg-goldNight-muted/[0.12]",
                  ].join(" ")
                }
              >
                {({ isActive }) => (
                  <>
                    <span
                      className={[
                        "flex h-5 w-5 shrink-0 items-center justify-center",
                        !isActive ? "opacity-[0.72]" : "",
                      ].join(" ")}
                    >
                      <item.Icon className="h-full w-full" />
                    </span>
                    <span>{item.label}</span>
                  </>
                )}
              </NavLink>
            ))}
            <div className="px-3 pt-3 text-[9px] font-semibold uppercase tracking-[0.05em] text-caption/75 dark:text-onDark/45">
              旧模块
            </div>
            {SECONDARY_NAV.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                title={item.title}
                className={({ isActive }) =>
                  [
                    "flex items-center gap-3 rounded-btn px-3 py-2 text-sm transition",
                    isActive
                      ? "border border-hairline bg-surfaceCard text-charcoal dark:border-night-border dark:!bg-night-elevated dark:!text-onDark"
                      : "border border-transparent text-caption hover:bg-surfaceSoft hover:text-charcoal dark:text-onDark/70 dark:hover:bg-goldNight-muted/[0.12] dark:hover:text-onDark",
                  ].join(" ")
                }
              >
                {({ isActive }) => (
                  <>
                    <span
                      className={[
                        "flex h-4 w-4 shrink-0 items-center justify-center",
                        !isActive ? "opacity-[0.68]" : "",
                      ].join(" ")}
                    >
                      <item.Icon className="h-full w-full" />
                    </span>
                    <span>{item.label}</span>
                  </>
                )}
              </NavLink>
            ))}
          </nav>
        </>
      )}

      <div className="mt-auto shrink-0 space-y-2 pt-2">
        <StorageRing pct={diskPct ?? 0} collapsed={sidebarCollapsed} />
        {quickIconsRow}

        {/* API：窄栏用圆点 + 完整说明在 title */}
        {apiConnected !== null &&
          (sidebarCollapsed ? (
            <button
              type="button"
              className={`mx-auto flex h-10 w-10 flex-col items-center justify-center gap-0.5 rounded-xl border px-0 py-0 text-[8px] font-bold uppercase leading-none tracking-wide transition hover:opacity-90 ${
                apiConnected
                  ? "border-success/35 bg-success/12 text-success dark:border-success/30 dark:bg-success/10"
                  : "border-warn/40 bg-warn/15 text-warn dark:border-warn/35 dark:bg-warn/12"
              }`}
              title={
                apiConnected
                  ? "API 已连接：AI Home 可使用流式对话（uniflo serve）。"
                  : "未检测到 API：请安装 API 依赖后运行 uniflo serve（默认端口 8900）。"
              }
            >
              <span
                className={`h-2 w-2 shrink-0 rounded-full ${apiConnected ? "bg-success" : "bg-warn"}`}
                aria-hidden
              />
              api
            </button>
          ) : (
            <div
              className={`rounded-btn border px-2 py-2 text-[10px] font-medium leading-snug ${
                apiConnected
                  ? "border-success/30 bg-success/10 text-success"
                  : "border-warn/40 bg-warn/15 text-charcoal dark:text-onDark"
              }`}
            >
              {apiConnected
                ? "API 已连接：AI Home 可使用流式对话（uniflo serve）。"
                : "未检测到 API：请安装 API 依赖后运行 uniflo serve（默认端口 8900）。"}
            </div>
          ))}
      </div>
    </aside>
  );
}
