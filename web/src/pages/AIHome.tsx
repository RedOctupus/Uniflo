import { memo, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { BrandLogoAnimated, BrandLogoStatic } from "@/components/BrandLogo";
import {
  WorkspaceFolderScopePicker,
  type WorkspaceFolderScope,
} from "@/components/WorkspaceFolderScopePicker";
import {
  UniFloIconEdit,
} from "@/components/UniFloIcons";
import {
  ProtoIconArrowRight,
  ProtoIconBell,
  ProtoIconCalendar,
  ProtoIconClock,
  ProtoIconFocus,
  ProtoIconInsights,
  ProtoIconMemory,
  ProtoIconPaperclip,
  ProtoIconSearch,
  ProtoIconSliders,
  ProtoIconStar,
  ProtoIconSun,
} from "@/components/PrototypeIcons";
import {
  cancelChatSession,
  chatCompletionNonStream,
  chatCompletionStream,
  chatMultipart,
  fetchModelId,
  fetchTaskWorkspaces,
  generateSessionTitle,
  renderMarkdownToHtml,
  type TaskWorkspaceRecord,
} from "@/lib/api";
import { useChatSession } from "@/context/ChatSessionContext";
import { useAppState } from "@/context/AppState";
import { copyWorkspaceChatToSession, useChatHistory } from "@/hooks/useChatHistory";
import {
  getTaskWorkspaceBinding,
  resolveChatHistoryScopeForSession,
  setTaskWorkspaceBinding,
  clearTaskWorkspaceBinding,
} from "@/lib/sessionTaskWorkspace";
import {
  githubIssueAssistantLine,
  subscribeGithubIssueWatchEvents,
} from "@/lib/githubIssueAlerts";
import { isImeComposingKeyEvent } from "@/lib/keyboardIme";
import {
  ensureVoiceCorrectionsLoaded,
  formatVoiceCorrectionRecordedToast,
  recordVoiceCorrectionPair,
  runVoiceComposerPipeline,
} from "@/lib/voiceCorrectionMemory";
import {
  getSpeechRecognitionConstructor,
  speechRecognitionErrorMessage,
  VOICE_SILENCE_MS,
  type SpeechRecognitionErrorEventLike,
  type SpeechRecognitionEventLike,
} from "@/lib/speechRecognition";

const DASHBOARD_PRIORITIES = [
  { title: "确认 workspace-v3 视觉", time: "09:00" },
  { title: "整理任务上下文", time: "11:30" },
  { title: "验证对话入口", time: "14:00" },
] as const;

const DASHBOARD_SCHEDULE = [
  { title: "Team sync", time: "13:00 - 13:45" },
  { title: "Client call", time: "15:30 - 16:15" },
  { title: "Design review", time: "16:30 - 17:15" },
] as const;

const DASHBOARD_MEMORIES = [
  { title: "项目脑暴", time: "Today 10:32" },
  { title: "客户反馈笔记", time: "Today 11:15" },
  { title: "设计灵感", time: "May 11, 11:08" },
] as const;

const DASHBOARD_TIMELINE = [
  { time: "13:00", title: "Team sync" },
  { time: "14:00", title: "Deep work block" },
  { time: "15:30", title: "Client call" },
  { time: "16:30", title: "Design review" },
  { time: "17:30", title: "Wrap up" },
] as const;

/** Daily-rotating product taglines for the workspace hero (zh / en). */
const HOME_THEME_TAGLINES = [
  {
    zh: "Agent 运行时在此落地：Skill、记忆与集成，各归其位。",
    en: "Your agent runtime, grounded—skills, memory, and integrations in one place.",
  },
  {
    zh: "一次编排，处处复用；把经验写成可执行的流。",
    en: "Orchestrate once, reuse everywhere—turn craft into runnable flow.",
  },
  {
    zh: "对话不是终点，可观测的流水线才是。",
    en: "Chat is a start; observable pipelines are the point.",
  },
  {
    zh: "把上下文交给 Workspace，把确定性交给运行时。",
    en: "Give context to the workspace; give determinism to the runtime.",
  },
  {
    zh: "开源、可扩展、贴近你已有的工具栈与习惯。",
    en: "Open, extensible, and close to the tools you already use.",
  },
  {
    zh: "从「试一下」到「跑在产线」，只差沉淀与绑定。",
    en: "From “try it” to “runs in prod”—bind it, then ship it.",
  },
] as const;

const HOME_THEME_EVENING_TAGLINES = [
  {
    zh: "今日若有留白，就把下一步写进明天第一站。",
    en: "If today had slack, anchor tomorrow’s first move while it’s fresh.",
  },
  {
    zh: "慢收束也是流动：整理清单，给流水线一个好收尾。",
    en: "A gentle close is still flow—tidy the list, land the runs cleanly.",
  },
  {
    zh: "回顾今天的会话，哪一条值得沉淀成 Skill？",
    en: "Which conversation from today deserves to become a skill?",
  },
] as const;

function ChatSessionTitleBanner({
  title,
  onRename,
}: {
  title: string;
  onRename: (raw: string) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(title);
  const inputRef = useRef<HTMLInputElement>(null);
  const escapeRef = useRef(false);
  const committingRef = useRef(false);

  useEffect(() => {
    if (!editing) setDraft(title);
  }, [title, editing]);

  useEffect(() => {
    if (!editing) return;
    queueMicrotask(() => {
      inputRef.current?.focus();
      inputRef.current?.select();
    });
  }, [editing]);

  const finish = useCallback(() => {
    onRename(draft);
    setEditing(false);
  }, [draft, onRename]);

  if (editing) {
    return (
      <input
        ref={inputRef}
        value={draft}
        onChange={(e) => setDraft(e.target.value)}
        onBlur={() => {
          if (escapeRef.current) {
            escapeRef.current = false;
            return;
          }
          if (committingRef.current) {
            committingRef.current = false;
            return;
          }
          finish();
        }}
        onKeyDown={(e) => {
          if (e.key === "Escape") {
            e.preventDefault();
            escapeRef.current = true;
            setDraft(title);
            setEditing(false);
            return;
          }
          if (e.key === "Enter") {
            if (isImeComposingKeyEvent(e)) return;
            e.preventDefault();
            committingRef.current = true;
            finish();
          }
        }}
        className="min-w-0 flex-1 rounded-lg border border-brand/40 bg-surfaceSoft px-2.5 py-1 text-sm font-medium text-charcoal shadow-sm focus:outline-none focus:ring-2 focus:ring-brand/35 dark:bg-night-soft dark:text-onDark"
        maxLength={80}
        aria-label="对话标题"
      />
    );
  }

  return (
    <button
      type="button"
      onClick={() => setEditing(true)}
      className="group flex min-w-0 flex-1 items-center gap-2 rounded-lg py-0.5 pl-0.5 pr-1 text-left transition hover:bg-charcoal/[0.05] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/30 dark:hover:bg-onDark/[0.06]"
      title="点击编辑标题"
    >
      <span className="min-w-0 truncate text-sm font-medium text-charcoal dark:text-onDark">{title}</span>
      <span
        className="inline-flex shrink-0 opacity-55 transition group-hover:opacity-100"
        aria-hidden
      >
        <UniFloIconEdit className="h-[13px] w-[13px]" />
      </span>
    </button>
  );
}

const SUGGESTIONS = [
  "列出工作区里的文件",
  "总结一份文档",
  "按类型整理文件",
];

const SUGGESTION_PILL =
  "rounded-full border border-warmBorder bg-surfaceSoft px-3 py-1.5 text-xs font-normal text-charcoal transition hover:bg-surfaceCard focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/35 dark:border-night-border dark:bg-night-soft dark:text-onDark hover-panel-night";

/** 首包未到前占位，避免在「处理进度」空白时长期只显示「等待服务器响应」 */
const STREAM_CONNECT_PLACEHOLDER = "正在连接服务器…";
const STORAGE_ROOT_ID_KEY = "uniflo.storageRootId";
const AI_WORKSPACE_SEARCH_ROOT_ID_KEY = "uniflo.aiWorkspaceSearchRootId";
const AI_WORKSPACE_SEARCH_SUBPATH_KEY = "uniflo.aiWorkspaceSearchSubpath";
const AI_WORKSPACE_SEARCH_SCOPE_KEY = "uniflo.aiWorkspaceSearchScope";

/** Pixels from bottom of scroll container — if farther than this, new chunks won't auto-scroll. */
const SCROLL_STICKY_BOTTOM_PX = 96;

function isExecutionPlanProgress(text: string): boolean {
  const t = text.trim();
  if (!t) return false;
  if (/^(请求已接入|校验会话|已就绪|当前会话|排队|工具结束|调用工具|处理失败|排队等待超时)/.test(t)) {
    return false;
  }
  return true;
}

function selectedStorageRootId(): string {
  try {
    const value = window.localStorage.getItem(STORAGE_ROOT_ID_KEY);
    return value && value.trim() ? value.trim() : "workspace";
  } catch {
    return "workspace";
  }
}

function normalizeWorkspaceScopeSubpath(value: string | null | undefined): string {
  return (value || "").replace(/\\/g, "/").split("/").filter(Boolean).join("/");
}

function loadDefaultWorkspaceSearchScope(): WorkspaceFolderScope {
  try {
    const rootId = window.localStorage.getItem(AI_WORKSPACE_SEARCH_ROOT_ID_KEY)?.trim();
    const subpath = normalizeWorkspaceScopeSubpath(
      window.localStorage.getItem(AI_WORKSPACE_SEARCH_SUBPATH_KEY),
    );
    const mode = window.localStorage.getItem(AI_WORKSPACE_SEARCH_SCOPE_KEY);
    return {
      rootId: rootId || selectedStorageRootId(),
      subpath,
      mode: mode === "default" ? "default" : "session",
    };
  } catch {
    return { rootId: "workspace", subpath: "", mode: "session" };
  }
}

function persistDefaultWorkspaceSearchScope(scope: WorkspaceFolderScope) {
  try {
    window.localStorage.setItem(AI_WORKSPACE_SEARCH_ROOT_ID_KEY, scope.rootId || "workspace");
    window.localStorage.setItem(
      AI_WORKSPACE_SEARCH_SUBPATH_KEY,
      normalizeWorkspaceScopeSubpath(scope.subpath),
    );
    window.localStorage.setItem(AI_WORKSPACE_SEARCH_SCOPE_KEY, "default");
  } catch {
    // localStorage can be unavailable in hardened browser contexts.
  }
}

function workspaceScopeDisplay(scope: WorkspaceFolderScope): string {
  const root = scope.rootId || "workspace";
  const subpath = normalizeWorkspaceScopeSubpath(scope.subpath);
  return subpath ? `${root} / ${subpath}` : root;
}

function compactWorkspaceId(id: string): string {
  const t = id.trim();
  if (t.length <= 14) return t;
  return `${t.slice(0, 8)}…${t.slice(-4)}`;
}

function isFetchAbortError(e: unknown): boolean {
  if (typeof DOMException !== "undefined" && e instanceof DOMException && e.name === "AbortError") {
    return true;
  }
  return e instanceof Error && e.name === "AbortError";
}

function formatSendError(e: unknown): string {
  const raw = e instanceof Error ? e.message : String(e);
  if (
    typeof DOMException !== "undefined" &&
    e instanceof DOMException &&
    e.name === "TimeoutError"
  ) {
    return "请求超时。若对话较长或模型较慢，可稍后重试；并确认 uniflo serve 在运行。";
  }
  if (isFetchAbortError(e)) {
    return `${raw}（若未手动中断，请确认 uniflo serve 与前端代理已启动）`;
  }
  if (/abort/i.test(raw)) {
    return `${raw}（若未手动中断，请确认 uniflo serve 与前端代理已启动）`;
  }
  return raw;
}

function buildTitleTranscript(msgs: { role: "user" | "assistant"; content: string }[]): string {
  const start = msgs.findIndex((m) => m.role === "user");
  const slice = start >= 0 ? msgs.slice(start) : msgs;
  return slice
    .filter((m) => {
      if (m.role !== "assistant") return true;
      const c = m.content.trim();
      return c.length > 0 && c !== "…";
    })
    .slice(-14)
    .map((m) => (m.role === "user" ? "用户" : "助手") + "：" + m.content.trim())
    .join("\n")
    .slice(0, 8000);
}

type UniFloIconComponent = (props: { className?: string }) => JSX.Element;

const GlassCard = memo(function GlassCard({
  className = "",
  children,
}: {
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <section
      className={[
        "rounded-[18px] border border-white/54 bg-white/28 shadow-[0_18px_48px_rgba(80,62,104,0.10),inset_0_1px_0_rgba(255,255,255,0.68)] backdrop-blur-2xl",
        "dark:border-white/[0.08] dark:bg-[rgba(18,20,42,0.68)] dark:shadow-[0_18px_48px_rgba(0,0,0,0.44),inset_0_1px_0_rgba(255,255,255,0.05)] dark:backdrop-blur-2xl",
        className,
      ].join(" ")}
    >
      {children}
    </section>
  );
});

const DashboardGlyph = memo(function DashboardGlyph({ Icon, tone = "blue" }: { Icon: UniFloIconComponent; tone?: "blue" | "amber" | "violet" }) {
  const toneClass =
    tone === "amber"
      ? "bg-[#fff0d6]/58 shadow-[0_10px_24px_rgba(204,141,68,0.16)] dark:bg-[rgba(120,78,20,0.32)] dark:shadow-[0_10px_22px_rgba(180,120,30,0.22)]"
      : tone === "violet"
        ? "bg-[#eee5ff]/60 shadow-[0_10px_24px_rgba(112,79,178,0.16)] dark:bg-[rgba(88,52,172,0.36)] dark:shadow-[0_10px_22px_rgba(120,80,220,0.26)]"
        : "bg-[#eef4ff]/62 shadow-[0_10px_24px_rgba(69,94,150,0.13)] dark:bg-[rgba(30,52,140,0.36)] dark:shadow-[0_10px_22px_rgba(60,90,200,0.22)]";
  return (
    <span className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-[14px] ${toneClass}`}>
      <Icon className="h-7 w-7 dark:text-onDark" />
    </span>
  );
});

const WorkspaceV3Dashboard = memo(function WorkspaceV3Dashboard({
  model,
  currentWorkspaceName,
  onDraft,
  onSendPrompt,
  onBindTask,
}: {
  model: string | null;
  currentWorkspaceName: string;
  onDraft: (value: string) => void;
  onSendPrompt: (value: string) => void;
  onBindTask: () => void;
}) {
  const workspaceLabel = currentWorkspaceName.trim() || "Workspace";

  const now = new Date();
  const hour = now.getHours();
  const timeOfDay =
    hour < 5 ? "夜深了" : hour < 12 ? "早上好" : hour < 18 ? "下午好" : hour < 22 ? "晚上好" : "夜深了";
  const timeOfDayEn =
    hour < 5 ? "Good night" : hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : hour < 22 ? "Good evening" : "Good night";
  const isEvening = hour >= 18 || hour < 5;
  const daySeed = now.getMonth() * 31 + now.getDate();
  const themeLines = isEvening ? HOME_THEME_EVENING_TAGLINES : HOME_THEME_TAGLINES;
  const themePick = themeLines[daySeed % themeLines.length]!;
  const timeSubtitle = themePick.zh;
  const timeSubtitleEn = themePick.en;
  const weatherLabel = isEvening ? (model ? "Winding down" : "Standby") : (model ? "Focused" : "Standby");
  const weatherSub = isEvening ? "Evening mode" : (model ? "Energized" : "API pending");

  return (
    <div className="flex w-full flex-1 flex-col">
      <header className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <button
          type="button"
          onClick={() => onDraft("搜索：")}
          className="flex h-12 w-full max-w-[420px] items-center gap-3 rounded-[15px] border border-white/50 bg-white/22 px-4 text-left text-sm text-caption shadow-[inset_0_1px_0_rgba(255,255,255,0.58)] backdrop-blur-xl transition hover:bg-white/30 dark:border-white/10 dark:bg-white/[0.045] dark:text-onDark/80 dark:hover:bg-white/[0.07]"
        >
          <ProtoIconSearch className="h-5 w-5" />
          <span className="flex-1">Search anything...</span>
          <span className="text-xs text-charcoal/60 dark:text-onDark/68">⌘ K</span>
        </button>

        <div className="flex items-center justify-end gap-3 text-charcoal dark:text-onDark">
          <button
            type="button"
            title="通知"
            className="relative flex h-10 w-10 items-center justify-center rounded-full bg-white/24 transition hover:bg-white/34 dark:bg-white/[0.06] dark:hover:bg-white/[0.10]"
          >
            <ProtoIconBell className="h-5 w-5" />
            <span className="absolute right-2 top-1.5 h-2 w-2 rounded-full bg-brand dark:bg-goldNight-bright" />
          </button>
          <span className="flex h-10 w-10 items-center justify-center rounded-full border border-white/50 bg-white/36 text-sm font-semibold text-[#20337f] shadow-[inset_0_1px_0_rgba(255,255,255,0.66)] dark:border-white/10 dark:bg-white/[0.08] dark:text-onDark">
            M
          </span>
          <span className="text-sm font-semibold">Mira</span>
        </div>
      </header>

      <div className="mt-9 grid gap-5 xl:grid-cols-[minmax(0,1fr)_320px]">
        <main className="min-w-0">
          <GlassCard className="mb-6 flex items-center gap-4 p-4 sm:p-5">
            <BrandLogoStatic size={52} className="h-[52px] w-[52px] shrink-0" />
            <div className="min-w-0">
              <p className="text-lg font-semibold text-[#14134c] dark:text-onDark">UniFlo</p>
              <p className="mt-0.5 text-sm leading-snug text-[#14134c]/65 dark:text-onDark/80">
                Agent 运行时 · Skill、记忆与集成
              </p>
            </div>
          </GlassCard>
          <div className="max-w-[760px]">
            <h1 className="font-serif text-[42px] font-semibold leading-[1.05] text-[#12124a] md:text-[52px] dark:text-onDark">
              {timeOfDay}，Mira
            </h1>
            <p className="mt-3 text-[16px] leading-relaxed text-[#17184b]/82 dark:text-onDark/70">
              {timeSubtitle}
            </p>
            <div className="mt-6 grid max-w-[560px] grid-cols-3 overflow-hidden rounded-[15px] border border-white/50 bg-white/26 shadow-[inset_0_1px_0_rgba(255,255,255,0.58)] backdrop-blur-xl dark:border-white/[0.08] dark:bg-[rgba(18,20,42,0.55)]">
              {[
                { label: "21°C", sub: "Clear", Icon: ProtoIconSun },
                { label: new Date().toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit", hour12: false }), sub: "Local time", Icon: ProtoIconClock },
                { label: weatherLabel, sub: weatherSub, Icon: ProtoIconFocus },
              ].map((item, index) => (
                <div
                  key={item.label}
                  className={`flex items-center gap-3 px-4 py-4 ${index > 0 ? "border-l border-white/42 dark:border-white/[0.08]" : ""}`}
                >
                  <item.Icon className="h-7 w-7 dark:text-onDark/80" />
                  <div>
                    <p className="text-sm font-semibold text-[#14134c] dark:text-onDark">{item.label}</p>
                    <p className="mt-0.5 text-xs text-[#14134c]/64 dark:text-onDark/76">{item.sub}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="mt-5 grid gap-4 lg:grid-cols-3">
            <GlassCard className="p-4 lg:col-span-1">
              <div className="flex items-start gap-4">
                <DashboardGlyph Icon={ProtoIconStar} tone="violet" />
                <div>
                  <h2 className="text-lg font-semibold text-[#14134c] dark:text-onDark">
                    {isEvening ? "今夜优先级" : "今日优先级"}
                  </h2>
                  <p className="mt-1 text-xs text-[#14134c]/60 dark:text-onDark/72">
                    {isEvening ? "Focus on what matters now." : "Focus on what matters most."}
                  </p>
                </div>
              </div>
              <div className="mt-5 divide-y divide-[#14134c]/10 dark:divide-white/[0.07]">
                {DASHBOARD_PRIORITIES.map((item) => (
                  <button
                    key={item.title}
                    type="button"
                    onClick={() => onDraft(item.title)}
                    className="flex w-full items-center gap-3 py-3 text-left text-sm text-[#14134c] dark:text-onDark"
                  >
                    <span className="h-4 w-4 shrink-0 rounded-full border-2 border-brand/60 dark:border-[rgba(130,100,255,0.55)]" />
                    <span className="min-w-0 flex-1 truncate">{item.title}</span>
                    <span className="shrink-0 text-xs text-[#14134c]/55 dark:text-onDark/66">{item.time}</span>
                  </button>
                ))}
              </div>
              <button
                type="button"
                onClick={() => onDraft("新增优先级：")}
                className="mt-3 flex items-center gap-1.5 text-sm font-medium text-brand dark:text-[rgba(150,128,255,0.88)]"
              >
                <span>+ Add a priority</span>
              </button>
            </GlassCard>

            <GlassCard className="p-4 lg:col-span-1">
              <div className="flex items-start gap-4">
                <DashboardGlyph Icon={ProtoIconSun} tone="amber" />
                <div>
                  <h2 className="text-lg font-semibold text-[#14134c] dark:text-onDark">
                    {isEvening ? "晚间简报" : "午间简报"}
                  </h2>
                  <p className="mt-1 text-xs leading-relaxed text-[#14134c]/60 dark:text-onDark/72">
                    {isEvening ? "A gentle look at your day." : "天气、事件和专注展望。"}
                  </p>
                </div>
              </div>
              <div className="mt-5 grid grid-cols-2 gap-3">
                <div className="rounded-[12px] border border-white/40 bg-white/18 p-3 dark:border-white/[0.07] dark:bg-[rgba(255,255,255,0.04)]">
                  <p className="text-xs text-[#14134c]/55 dark:text-onDark/68">已完成</p>
                  <p className="mt-1 text-xl font-semibold text-[#14134c] dark:text-onDark">6 tasks</p>
                  <p className="mt-0.5 text-[11px] text-[#14134c]/45 dark:text-onDark/62">Completed</p>
                </div>
                <div className="rounded-[12px] border border-white/40 bg-white/18 p-3 dark:border-white/[0.07] dark:bg-[rgba(255,255,255,0.04)]">
                  <p className="text-xs text-[#14134c]/55 dark:text-onDark/68">深度专注</p>
                  <p className="mt-1 text-xl font-semibold text-[#14134c] dark:text-onDark">6h 45m</p>
                  <p className="mt-0.5 text-[11px] text-[#14134c]/45 dark:text-onDark/62">Deep work</p>
                </div>
              </div>
              <p className="mt-4 text-sm leading-relaxed text-[#14134c]/62 dark:text-onDark/72">
                小步推进，保持流动。
              </p>
              <button
                type="button"
                onClick={() => onSendPrompt(isEvening ? "请生成今日晚间回顾简报。" : "请根据当前工作上下文生成一份午间简报。")}
                className="mt-4 flex w-full items-center justify-between rounded-[12px] border border-white/40 bg-white/16 px-4 py-3 text-left text-sm text-[#14134c] transition hover:bg-white/24 dark:border-white/[0.07] dark:bg-[rgba(255,255,255,0.04)] dark:text-onDark dark:hover:bg-[rgba(255,255,255,0.07)]"
              >
                <span>查看完整简报</span>
                <ProtoIconArrowRight className="h-4 w-4" />
              </button>
            </GlassCard>

            <GlassCard className="p-4 lg:col-span-1">
              <div className="flex items-start gap-4">
                <DashboardGlyph Icon={ProtoIconFocus} tone="violet" />
                <div>
                  <h2 className="text-lg font-semibold text-[#14134c] dark:text-onDark">
                    {isEvening ? "今夜专注" : "专注时间"}
                  </h2>
                  <p className="mt-1 text-xs leading-relaxed text-[#14134c]/60 dark:text-onDark/72">
                    {isEvening ? "Set your intention for a restful night." : "Protect your focus, achieve more."}
                  </p>
                </div>
              </div>
              <p className="mt-6 text-[34px] font-semibold leading-none text-[#14134c] dark:text-onDark">30m</p>
              <p className="mt-1 text-sm text-[#14134c]/55 dark:text-onDark/70">
                {isEvening ? "Digital wind-down" : "Focus block remaining"}
              </p>
              <div className="mt-5 h-1.5 overflow-hidden rounded-full bg-[#14134c]/10 dark:bg-white/[0.08]">
                <div className="h-full w-[50%] rounded-full bg-gradient-to-r from-[#3728b8] to-[#9752d9] dark:from-[#5540d0] dark:to-[#b06cf5]" />
              </div>
              <p className="mt-2 text-xs text-[#14134c]/48 dark:text-onDark/64">15m remaining</p>
              <button
                type="button"
                onClick={() => onSendPrompt(isEvening ? "帮我制定一个 30 分钟放松收尾计划。" : "帮我开启一个 25 分钟专注 session，并给出开始前的 3 个步骤。")}
                className="mt-5 flex h-11 w-full items-center justify-center gap-2 rounded-[10px] bg-gradient-to-r from-[#1d2ca7] to-[#8d67d9] text-sm font-medium text-white shadow-[0_12px_26px_rgba(56,53,170,0.22)] transition hover:brightness-110 active:scale-[0.99] dark:from-[#4832c4] dark:to-[#9c52df] dark:shadow-[0_12px_26px_rgba(88,58,200,0.42)]"
              >
                <span className="h-0 w-0 border-y-[5px] border-l-[8px] border-y-transparent border-l-current" />
                Start focus session
              </button>
            </GlassCard>

            <GlassCard className="p-4">
              <div className="flex items-start gap-4">
                <DashboardGlyph Icon={ProtoIconCalendar} tone="blue" />
                <div>
                  <h2 className="text-lg font-semibold text-[#14134c] dark:text-onDark">日程 / 跟进</h2>
                  <p className="mt-1 text-xs text-[#14134c]/60 dark:text-onDark/70">{isEvening ? "What's left for today." : "What is next on your plate."}</p>
                </div>
              </div>
              <div className="mt-5 divide-y divide-[#14134c]/10 dark:divide-white/[0.07]">
                {DASHBOARD_SCHEDULE.map((item) => (
                  <div key={item.title} className="flex items-center gap-3 py-3 text-sm">
                    <ProtoIconCalendar className="h-3.5 w-3.5 shrink-0 text-[#14134c]/34 dark:text-onDark/78" />
                    <span className="min-w-0 flex-1 truncate text-[#14134c] dark:text-onDark">{item.title}</span>
                    <span className="shrink-0 text-xs text-[#14134c]/52 dark:text-onDark/64">{item.time}</span>
                  </div>
                ))}
              </div>
              <button
                type="button"
                onClick={() => onSendPrompt("请整理今天剩余的日程和跟进事项。")}
                className="mt-4 flex w-full items-center justify-between text-sm font-medium text-brand dark:text-[rgba(140,118,255,0.85)]"
              >
                <span>View full schedule</span>
                <ProtoIconArrowRight className="h-4 w-4" />
              </button>
            </GlassCard>

            <GlassCard className="p-4">
              <div className="flex items-start gap-4">
                <DashboardGlyph Icon={ProtoIconInsights} tone="blue" />
                <div>
                  <h2 className="text-lg font-semibold text-[#14134c] dark:text-onDark">每日回顾</h2>
                  <p className="mt-1 text-xs leading-relaxed text-[#14134c]/60 dark:text-onDark/70">
                    {isEvening ? "See how your day unfolded." : "See how yesterday unfolded."}
                  </p>
                </div>
              </div>
              <dl className="mt-5 divide-y divide-[#14134c]/10 text-sm dark:divide-white/[0.07]">
                {[
                  { label: "Completed", value: "6 tasks", vc: "dark:text-[rgba(80,210,150,0.82)]" },
                  { label: "Focus time", value: "6h 45m", vc: "dark:text-onDark/76" },
                  { label: "Top win", value: "Design system update", vc: "dark:text-[rgba(252,192,60,0.82)]" },
                ].map(({ label, value, vc }) => (
                  <div key={label} className="flex items-center justify-between gap-3 py-3 text-[#14134c] dark:text-onDark">
                    <dt>{label}</dt>
                    <dd className={`text-right text-xs text-[#14134c]/65 ${vc}`}>{value}</dd>
                  </div>
                ))}
              </dl>
              <button
                type="button"
                onClick={() => onSendPrompt("请生成今日完整回顾报告。")}
                className="mt-4 flex w-full items-center justify-between text-sm font-medium text-brand dark:text-[rgba(140,118,255,0.85)]"
              >
                <span>View full recap</span>
                <ProtoIconArrowRight className="h-4 w-4" />
              </button>
            </GlassCard>

            <GlassCard className="p-4">
              <div className="flex items-start gap-4">
                <DashboardGlyph Icon={ProtoIconMemory} tone="amber" />
                <div>
                  <h2 className="text-lg font-semibold text-[#14134c] dark:text-onDark">最近记忆</h2>
                  <p className="mt-1 text-xs text-[#14134c]/60 dark:text-onDark/70">Your captured moments.</p>
                </div>
              </div>
              <div className="mt-5 space-y-2">
                {DASHBOARD_MEMORIES.map((item, index) => (
                  <button
                    key={item.title}
                    type="button"
                    onClick={() => onDraft(`回顾记忆：${item.title}`)}
                    className="flex w-full items-center gap-3 rounded-[11px] px-1 py-1.5 text-left transition hover:bg-[#14134c]/[0.04] dark:hover:bg-white/[0.04]"
                  >
                    <span
                      className={[
                        "h-10 w-10 shrink-0 rounded-[10px]",
                        index === 0 ? "bg-gradient-to-br from-[#7090c8] to-[#d49068]" : "",
                        index === 1 ? "bg-gradient-to-br from-[#c07868] to-[#7080c8]" : "",
                        index === 2 ? "bg-gradient-to-br from-[#6898c0] to-[#c09868]" : "",
                      ].join(" ")}
                    />
                    <span className="min-w-0">
                      <span className="block truncate text-sm font-medium text-[#14134c] dark:text-onDark">{item.title}</span>
                      <span className="block text-xs text-[#14134c]/50 dark:text-onDark/64">{item.time}</span>
                    </span>
                  </button>
                ))}
              </div>
              <button
                type="button"
                onClick={() => onSendPrompt("请展示所有最近记忆。")}
                className="mt-4 flex w-full items-center justify-between text-sm font-medium text-brand dark:text-[rgba(140,118,255,0.85)]"
              >
                <span>View all memories</span>
                <ProtoIconArrowRight className="h-4 w-4" />
              </button>
            </GlassCard>
          </div>

          <GlassCard className="mt-4 flex items-center justify-between gap-4 px-5 py-4 text-sm text-[#14134c]/82 dark:text-onDark/66">
            <div className="flex items-center gap-3">
              <span className="text-3xl leading-none text-brand/70 dark:text-goldNight-bright/70">“</span>
              <span>小步推进，也是在保持流动。</span>
            </div>
            <div className="hidden items-center gap-2 md:flex">
              <span>{workspaceLabel}</span>
              <ProtoIconSliders className="h-6 w-6" />
            </div>
          </GlassCard>
        </main>

        <aside className="grid gap-4 xl:block xl:space-y-4">
          {/* Hero greeting card with aurora glow */}
          <GlassCard className="relative min-h-[200px] overflow-hidden p-7">
            <div className="pointer-events-none absolute inset-0 overflow-hidden rounded-[18px]">
              <div className="absolute -bottom-8 -right-8 h-48 w-48 rounded-full bg-[radial-gradient(circle,rgba(80,105,210,0.34),transparent_66%)] blur-2xl dark:bg-[radial-gradient(circle,rgba(106,52,220,0.52),transparent_66%)]" />
              <div className="absolute bottom-2 right-10 h-32 w-52 rounded-full bg-[radial-gradient(circle,rgba(195,115,148,0.22),transparent_66%)] blur-2xl dark:bg-[radial-gradient(circle,rgba(210,65,115,0.36),transparent_66%)]" />
            </div>
            <div className="relative">
              <h2 className="font-serif text-2xl font-semibold leading-tight text-[#14134c] dark:text-onDark">
                {timeOfDayEn}, Mira
              </h2>
              <p className="mt-4 max-w-[200px] text-sm leading-relaxed text-[#14134c]/64 dark:text-onDark/78">
                {timeSubtitleEn}
              </p>
            </div>
          </GlassCard>

          {/* Quick actions */}
          <GlassCard className="p-5">
            <h2 className="text-lg font-semibold text-[#14134c] dark:text-onDark">快捷操作</h2>
            <div className="mt-4 overflow-hidden rounded-[14px] border border-white/40 bg-white/14 dark:border-white/[0.07] dark:bg-[rgba(255,255,255,0.03)]">
              {[
                ["记录一个想法", "帮我记录一个想法："],
                ["添加任务", "帮我添加一个任务："],
                ["写入记忆", "请把这件事整理成一条可复用记忆："],
                ["绑定任务", ""],
              ].map(([label, prompt], index) => (
                <button
                  key={label}
                  type="button"
                  onClick={() => (label === "绑定任务" ? onBindTask() : onDraft(prompt))}
                  className={[
                    "flex w-full items-center justify-between px-4 py-3 text-left text-sm text-[#14134c] transition hover:bg-white/20 dark:text-onDark dark:hover:bg-white/[0.05]",
                    index > 0 ? "border-t border-[#14134c]/[0.07] dark:border-white/[0.07]" : "",
                  ].join(" ")}
                >
                  <span>{label}</span>
                  <span className="text-lg leading-none text-brand dark:text-[rgba(140,118,255,0.85)]">+</span>
                </button>
              ))}
            </div>
          </GlassCard>

          {/* Tomorrow preview / afternoon timeline */}
          <GlassCard className="p-5">
            <h2 className="text-lg font-semibold text-[#14134c] dark:text-onDark">
              {isEvening ? "明日预览" : "下午计划"}
            </h2>
            <div className="mt-5 space-y-0">
              {DASHBOARD_TIMELINE.map((item, index) => (
                <div key={`${item.time}-${item.title}`} className="grid grid-cols-[20px_68px_minmax(0,1fr)] text-sm">
                  <div className="relative flex justify-center">
                    <span
                      className={[
                        "relative z-10 mt-1.5 h-2.5 w-2.5 rounded-full border",
                        index === 0
                          ? "border-brand bg-brand dark:border-[rgba(128,100,255,0.9)] dark:bg-[rgba(128,100,255,0.9)]"
                          : "border-brand/55 bg-transparent dark:border-[rgba(128,100,255,0.38)]",
                      ].join(" ")}
                    />
                    {index < DASHBOARD_TIMELINE.length - 1 ? (
                      <span className="absolute top-4 h-full w-px bg-brand/22 dark:bg-[rgba(128,100,255,0.17)]" />
                    ) : null}
                  </div>
                  <span className="pb-5 text-xs text-[#14134c]/58 dark:text-onDark/64">{item.time}</span>
                  <span className="min-w-0 truncate pb-5 text-xs text-[#14134c] dark:text-onDark/74">{item.title}</span>
                </div>
              ))}
            </div>
            <button
              type="button"
              onClick={() => onSendPrompt(isEvening ? "请把明日计划整理成可执行时间线。" : "请把下午计划整理成可执行时间线。")}
              className="mt-1 flex w-full items-center justify-between text-sm font-medium text-brand dark:text-[rgba(140,118,255,0.85)]"
            >
              <span>View full timeline</span>
              <ProtoIconArrowRight className="h-5 w-5" />
            </button>
          </GlassCard>
        </aside>
      </div>
    </div>
  );
});

export function AIHome({
  toast,
  forceConversation = false,
}: {
  toast: (m: string, t?: "ok" | "err" | "info") => void;
  forceConversation?: boolean;
}) {
  const { pathname } = useLocation();
  const { sessionId, sessions, newConversation, touchSession, renameSession, applyAutoGeneratedTitle } = useChatSession();
  const sessionTitle = useMemo(
    () => sessions.find((s) => s.id === sessionId)?.title ?? "新对话",
    [sessions, sessionId],
  );
  const {
    proactiveSuggestions,
    voiceInput,
    memorySwitches,
    aiWebSearch,
    setAiWebSearch,
    aiWorkspaceSearch,
    setAiWorkspaceSearch,
    taskWorkspaceMode,
    setTaskWorkspaceMode,
  } = useAppState();
  const [workspaceSearchScope, setWorkspaceSearchScope] = useState<WorkspaceFolderScope>(
    loadDefaultWorkspaceSearchScope,
  );
  const [turnWorkspaceSearchScope, setTurnWorkspaceSearchScope] =
    useState<WorkspaceFolderScope | null>(null);
  const [workspaceScopePickerOpen, setWorkspaceScopePickerOpen] = useState(false);
  const [input, setInput] = useState("");
  const [currentWorkspaceId, setCurrentWorkspaceId] = useState(() =>
    getTaskWorkspaceBinding(sessionId),
  );
  /**
   * 绑定任务工作区时与「工作区助手」共用同一条持久化历史。
   * scope 必须用 `sessionId` 同步解析（见 `resolveChatHistoryScopeForSession`）；`currentWorkspaceId` 仅作依赖，
   * 以便本标签内绑定变更时重算；切勿改为「只靠 currentWorkspaceId」，否则切换历史首帧会沿用旧绑定而串台。
   */
  const historyScope = useMemo(() => resolveChatHistoryScopeForSession(sessionId), [
    sessionId,
    currentWorkspaceId,
  ]);
  const chatHistoryMirrorIds = useMemo(
    () => (historyScope.startsWith("ws-chat:") ? [sessionId] : []),
    [historyScope, sessionId],
  );
  const [bindTaskModalOpen, setBindTaskModalOpen] = useState(false);
  /** true = 已绑定下改绑（会先备份当前任务下的 transcript） */
  const [bindTaskIsSwitch, setBindTaskIsSwitch] = useState(false);
  const [bindTaskPickId, setBindTaskPickId] = useState("");
  const [model, setModel] = useState<string | null>(null);
  const { messages, patchMessagesForScope } = useChatHistory(historyScope, [], {
    mirrorScopeIds: chatHistoryMirrorIds,
  });
  useEffect(() => {
    const unsub = subscribeGithubIssueWatchEvents((events) => {
      if (!events.length) return;
      for (const ev of events) {
        patchMessagesForScope(historyScope, (prev) => [
          ...prev,
          { role: "assistant", content: githubIssueAssistantLine(ev) },
        ]);
      }
    });
    return unsub;
  }, [historyScope, patchMessagesForScope]);
  const [currentWorkspaceName, setCurrentWorkspaceName] = useState<string>("");
  /** 绑定任务对话框内展示的列表（与工作区页同源） */
  const [workspacePickerList, setWorkspacePickerList] = useState<TaskWorkspaceRecord[]>([]);
  const refreshWorkspacePicker = useCallback(async () => {
    try {
      const list = await fetchTaskWorkspaces();
      setWorkspacePickerList(list);
    } catch {
      setWorkspacePickerList([]);
    }
  }, []);
  /** 本条对话刚关联的任务工作区，用于醒目的「跳转工作区」引导 */
  const [workspaceJumpBanner, setWorkspaceJumpBanner] = useState<{
    id: string;
    titleHint?: string;
  } | null>(null);
  /** 每轮对话结束后递增，驱动「与工作台一致」卡片重新拉 ledger */
  const [, setWorkspaceMirrorNonce] = useState(0);
  const bumpWorkspaceMirror = useCallback(() => setWorkspaceMirrorNonce((n) => n + 1), []);
  const [busy, setBusy] = useState(false);
  /** 正在跑流式的会话（可与当前列表选中项一致；用于占位符与光标，不因切换历史误判） */
  const [streamOwnerScopeId, setStreamOwnerScopeId] = useState<string | null>(null);
  const [dragOver, setDragOver] = useState(false);
  /** 处理拖入子元素时 dragleave 误触发 */
  const dragDepthRef = useRef(0);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const rootRef = useRef<HTMLDivElement>(null);
  const scrollParentRef = useRef<HTMLElement | null>(null);
  const stickToBottomRef = useRef(true);
  const bottomRef = useRef<HTMLDivElement>(null);
  const messagesRef = useRef(messages);
  messagesRef.current = messages;
  const prevBusyRef = useRef(false);
  /** `null` = follow default (expand raw stream while the latest turn is streaming). */
  const [rawStreamOpenOverride, setRawStreamOpenOverride] = useState<boolean | null>(null);
  /** Avoid `InvalidStateError: recognition has already started` on double tap. */
  const speechListeningRef = useRef(false);
  const recRef = useRef<{ stop: () => void } | null>(null);
  const [voiceListening, setVoiceListening] = useState(false);
  const voiceAsrBaselineRef = useRef<string | null>(null);
  const pipelineFinalRef = useRef<string | null>(null);
  /** 顶栏「根据对话总结标题」进行中 */
  const [titleGenBusy, setTitleGenBusy] = useState(false);
  const titleGenBusyRef = useRef(false);
  /** 中止当前轮对话请求（流式 / multipart / 非流式回退） */
  const sendAbortRef = useRef<AbortController | null>(null);
  /** 仅占位/光标：仅在「本条会话正在流式输出且当前选中该会话」时显示 */
  const streamUiHere = busy && streamOwnerScopeId !== null && streamOwnerScopeId === historyScope;
  const showHero = !forceConversation && !messages.some((m) => m.role === "user");
  const effectiveWorkspaceSearchScope = turnWorkspaceSearchScope ?? workspaceSearchScope;

  useEffect(() => {
    fetchModelId()
      .then(setModel)
      .catch(() => setModel(null));
  }, []);

  const applyWorkspaceFolderScope = useCallback((scope: WorkspaceFolderScope) => {
    const next: WorkspaceFolderScope = {
      rootId: scope.rootId || "workspace",
      subpath: normalizeWorkspaceScopeSubpath(scope.subpath),
      mode: scope.mode || "session",
    };
    if (next.mode === "turn") {
      setTurnWorkspaceSearchScope(next);
      return;
    }
    setTurnWorkspaceSearchScope(null);
    setWorkspaceSearchScope(next);
    if (next.mode === "default") {
      persistDefaultWorkspaceSearchScope(next);
    }
  }, []);

  useEffect(() => {
    void ensureVoiceCorrectionsLoaded();
  }, []);

  useEffect(() => {
    setCurrentWorkspaceId(getTaskWorkspaceBinding(sessionId));
  }, [sessionId]);

  useEffect(() => {
    const sync = () => setCurrentWorkspaceId(getTaskWorkspaceBinding(sessionId));
    window.addEventListener("focus", sync);
    window.addEventListener("storage", sync);
    return () => {
      window.removeEventListener("focus", sync);
      window.removeEventListener("storage", sync);
    };
  }, [sessionId]);

  /** Layout 常驻挂载 AIHome：从其它页返回 `/chat` 或跨标签更新 localStorage 时重读本对话绑定。 */
  useEffect(() => {
    if (pathname !== "/chat") return;
    setCurrentWorkspaceId(getTaskWorkspaceBinding(sessionId));
  }, [pathname, sessionId]);

  useLayoutEffect(() => {
    const root = rootRef.current;
    if (!root) return;
    let el: HTMLElement | null = root.parentElement;
    let sc: HTMLElement | null = null;
    while (el) {
      const { overflowY } = getComputedStyle(el);
      if (overflowY === "auto" || overflowY === "scroll" || overflowY === "overlay") {
        sc = el;
        break;
      }
      el = el.parentElement;
    }
    if (!sc) sc = document.documentElement;
    scrollParentRef.current = sc;

    const onScroll = () => {
      const gap = sc.scrollHeight - sc.scrollTop - sc.clientHeight;
      stickToBottomRef.current = gap <= SCROLL_STICKY_BOTTOM_PX;
    };
    onScroll();
    sc.addEventListener("scroll", onScroll, { passive: true });
    return () => sc.removeEventListener("scroll", onScroll);
  }, []);

  // 自动滚动已禁用 - 用户完全控制滚动位置
  // useLayoutEffect(() => {
  //   const sc = scrollParentRef.current;
  //   if (!sc) return;
  //   const gap = sc.scrollHeight - sc.scrollTop - sc.clientHeight;
  //   const shouldScroll = gap <= SCROLL_STICKY_BOTTOM_PX;
  //   if (!shouldScroll) return;
  //   bottomRef.current?.scrollIntoView({
  //     behavior: streamUiHere ? "auto" : "smooth",
  //   });
  // }, [messages, historyScope, streamUiHere]);

  /** 无可用模型时：用首条用户消息作临时标题 */
  useEffect(() => {
    if (model) return;
    if (!messages.some((m) => m.role === "user")) {
      touchSession(sessionId, "新对话");
      return;
    }
    const first = messages.find((m) => m.role === "user")?.content?.trim() ?? "";
    touchSession(sessionId, first || "新对话");
  }, [model, messages, sessionId, touchSession]);

  /** 每轮助手回复结束后，用模型根据摘录生成列表标题 */
  useEffect(() => {
    const finishedTurn = prevBusyRef.current && !busy;
    prevBusyRef.current = busy;
    if (!finishedTurn || !model) return;

    const msgs = messagesRef.current;
    if (!msgs.some((m) => m.role === "user")) return;

    const transcript = buildTitleTranscript(msgs);
    if (transcript.length < 8) {
      const first = msgs.find((m) => m.role === "user")?.content?.trim() ?? "新对话";
      touchSession(sessionId, first);
      return;
    }

    let cancelled = false;
    (async () => {
      try {
        const title = await generateSessionTitle(model, transcript);
        if (cancelled) return;
        if (title) {
          touchSession(sessionId, title);
          return;
        }
      } catch {
        /* fall through */
      }
      if (cancelled) return;
      const fallback = msgs.find((m) => m.role === "user")?.content?.trim() ?? "新对话";
      touchSession(sessionId, fallback);
    })();

    return () => {
      cancelled = true;
    };
  }, [busy, model, sessionId, touchSession]);

  const runAutoTitle = useCallback(async () => {
    const msgs = messagesRef.current;
    if (!msgs.some((m) => m.role === "user")) {
      toast("请先发送至少一条消息", "info");
      return;
    }
    if (titleGenBusyRef.current) return;
    titleGenBusyRef.current = true;
    setTitleGenBusy(true);
    try {
      const transcript = buildTitleTranscript(msgs);
      const first = msgs.find((m) => m.role === "user")?.content?.trim() ?? "";

      if (!model) {
        applyAutoGeneratedTitle(sessionId, first || "新对话");
        toast("当前无可用模型，已用首条消息作为标题", "info");
        return;
      }

      if (transcript.length < 8) {
        applyAutoGeneratedTitle(sessionId, first || "新对话");
        toast("对话较短，已用首条消息作为标题", "ok");
        return;
      }

      try {
        const title = await generateSessionTitle(model, transcript);
        if (title) {
          applyAutoGeneratedTitle(sessionId, title);
          toast("已根据对话总结标题", "ok");
          return;
        }
      } catch {
        /* fall through */
      }

      applyAutoGeneratedTitle(sessionId, first || "新对话");
      toast("概括未完成，已用首条消息作为标题", "info");
    } finally {
      titleGenBusyRef.current = false;
      setTitleGenBusy(false);
    }
  }, [model, sessionId, applyAutoGeneratedTitle, toast]);

  useEffect(() => {
    if (!currentWorkspaceId) {
      setCurrentWorkspaceName("");
      return;
    }
    let cancelled = false;
    fetchTaskWorkspaces()
      .then((list) => {
        if (cancelled) return;
        const ws = list.find((w) => w.id === currentWorkspaceId);
        setCurrentWorkspaceName(ws?.title ?? "");
      })
      .catch(() => {
        if (!cancelled) setCurrentWorkspaceName("");
      });
    return () => {
      cancelled = true;
    };
  }, [currentWorkspaceId]);

  useEffect(() => {
    void refreshWorkspacePicker();
  }, [refreshWorkspacePicker]);

  const linkAITaskWorkspace = useCallback(
    (id: string | undefined, titleHint?: string) => {
      const w = typeof id === "string" ? id.trim() : "";
      if (!w) return;
      const hint = typeof titleHint === "string" ? titleHint.trim() : "";
      setTaskWorkspaceBinding(sessionId, w);
      setCurrentWorkspaceId(w);
      setWorkspaceJumpBanner({ id: w, titleHint: hint ? hint.slice(0, 80) : undefined });
      bumpWorkspaceMirror();
      void refreshWorkspacePicker();
    },
    [sessionId, bumpWorkspaceMirror, refreshWorkspacePicker],
  );

  const unlinkTaskWorkspaceForSession = useCallback(() => {
    const wid = getTaskWorkspaceBinding(sessionId).trim();
    if (wid) copyWorkspaceChatToSession(sessionId, wid);
    clearTaskWorkspaceBinding(sessionId);
    setCurrentWorkspaceId("");
    setWorkspaceJumpBanner(null);
    toast("已解除本对话与任务工作区的关联（其它对话若绑定同一工作区不受影响）", "ok");
  }, [sessionId, toast]);

  const openBindTaskModal = useCallback(
    (isSwitch: boolean) => {
      setBindTaskIsSwitch(isSwitch);
      const cur = getTaskWorkspaceBinding(sessionId).trim();
      setBindTaskPickId(isSwitch ? cur : "");
      void refreshWorkspacePicker();
      setBindTaskModalOpen(true);
    },
    [sessionId, refreshWorkspacePicker],
  );

  const confirmBindTask = useCallback(() => {
    const id = bindTaskPickId.trim();
    if (!id) {
      toast("请先选择一个任务", "info");
      return;
    }
    const cur = getTaskWorkspaceBinding(sessionId).trim();
    if (bindTaskIsSwitch && cur === id) {
      setBindTaskModalOpen(false);
      toast("当前已绑定该任务", "info");
      return;
    }
    if (bindTaskIsSwitch && cur && cur !== id) {
      copyWorkspaceChatToSession(sessionId, cur);
    }
    const w = workspacePickerList.find((x) => x.id === id);
    setTaskWorkspaceBinding(sessionId, id);
    setCurrentWorkspaceId(id);
    setWorkspaceJumpBanner({
      id,
      titleHint: (w?.title ?? "").trim().slice(0, 80) || undefined,
    });
    bumpWorkspaceMirror();
    void refreshWorkspacePicker();
    setBindTaskModalOpen(false);
    toast(
      bindTaskIsSwitch && cur && cur !== id
        ? "已切换绑定的任务：当前正文已备份到本会话；新任务显示其共用工作区记录"
        : "已绑定本对话到所选任务工作区",
      "ok",
    );
  }, [
    bindTaskIsSwitch,
    bindTaskPickId,
    workspacePickerList,
    sessionId,
    bumpWorkspaceMirror,
    refreshWorkspacePicker,
    toast,
  ]);

  useEffect(() => {
    if (!bindTaskModalOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setBindTaskModalOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [bindTaskModalOpen]);

  const interruptSend = useCallback(() => {
    if (!busy) return;
    if (sessionId) void cancelChatSession(sessionId).catch(() => {});
    sendAbortRef.current?.abort();
  }, [busy, sessionId]);

  const sendText = useCallback(
    async (text: string, files: File[] = []) => {
      const t = text.trim();
      if (!t && files.length === 0) {
        toast("请输入文字或上传文件", "info");
        return;
      }
      if (!model) {
        toast("无法连接 API：请先运行 uniflo serve（默认 8900）", "err");
        return;
      }
      const userLine = t || "请分析上传的文件";
      const asr = voiceAsrBaselineRef.current?.trim() ?? "";
      if (asr && memorySwitches.voiceCorrections) {
        const pf = (pipelineFinalRef.current?.trim() || asr).trim();
        if (userLine.trim() !== pf) {
          try {
            await recordVoiceCorrectionPair(asr, userLine.trim());
            toast(formatVoiceCorrectionRecordedToast(asr, userLine.trim()), "ok");
          } catch (e) {
            const msg = e instanceof Error ? e.message : String(e);
            toast(`语音纠正记忆未写入磁盘：${msg}`, "err");
          }
        }
      }
      voiceAsrBaselineRef.current = null;
      pipelineFinalRef.current = null;
      const scopeId = historyScope;
      const baseline = messagesRef.current;
      stickToBottomRef.current = true;
      setRawStreamOpenOverride(null);
      setBusy(true);
      setStreamOwnerScopeId(scopeId);
      setInput("");
      setWorkspaceJumpBanner(null);
      sendAbortRef.current?.abort();
      const sendAc = new AbortController();
      sendAbortRef.current = sendAc;
      try {
        const activeWorkspaceScope = aiWorkspaceSearch ? (turnWorkspaceSearchScope ?? workspaceSearchScope) : null;
        const searchOpts = {
          enableWebSearch: aiWebSearch,
          enableWorkspaceSearch: aiWorkspaceSearch,
          ...(activeWorkspaceScope
            ? {
                workspaceRootId: activeWorkspaceScope.rootId || "workspace",
                workspaceSubpath: normalizeWorkspaceScopeSubpath(activeWorkspaceScope.subpath),
              }
            : {}),
          ...(taskWorkspaceMode ? { taskWorkspaceMode: true as const } : {}),
          ...(currentWorkspaceId ? { workspaceId: currentWorkspaceId } : {}),
          signal: sendAc.signal,
        };
        if (files.length > 0) {
          patchMessagesForScope(
            scopeId,
            (prev) => [...prev, { role: "user", content: userLine }],
            baseline,
          );
          const { content: reply, html, taskWorkspaceId } = await chatMultipart(
            userLine,
            files,
            sessionId,
            searchOpts,
          );
          if (taskWorkspaceId) linkAITaskWorkspace(taskWorkspaceId, userLine);
          patchMessagesForScope(scopeId, (prev) => [
            ...prev,
            {
              role: "assistant",
              content: reply,
              ...(html ? { html } : {}),
            },
          ]);
        } else {
          let acc = "";
          let accProgress = "";
          let accPlan = "";
          let accThinking = "";
          let accRaw = "";
          let streamPulse = 0;
          const RAW_CAP = 200_000;
          patchMessagesForScope(
            scopeId,
            (prev) => [
              ...prev,
              { role: "user", content: userLine },
              {
                role: "assistant",
                content: "",
                progressText: STREAM_CONNECT_PLACEHOLDER,
                executionPlanText: "",
                thinkingText: "",
                streamPulse: 0,
                streamRawText: "",
              },
            ],
            baseline,
          );
          const apiSid = sessionId;
          for await (const piece of chatCompletionStream(model, userLine, apiSid, searchOpts)) {
            if (piece.content) acc += piece.content;
            if (piece.progress) {
              if (isExecutionPlanProgress(piece.progress)) {
                accPlan = accPlan ? `${accPlan}\n${piece.progress}` : piece.progress;
              } else {
                if (!accProgress || accProgress === STREAM_CONNECT_PLACEHOLDER) {
                  accProgress = piece.progress;
                } else {
                  accProgress = `${accProgress}\n${piece.progress}`;
                }
              }
            }
            if (piece.thinking) accThinking += piece.thinking;
            if (piece.rawPayload) {
              const block = piece.rawPayload;
              accRaw = accRaw ? `${accRaw}\n\n----\n\n${block}` : block;
              if (accRaw.length > RAW_CAP) accRaw = accRaw.slice(-RAW_CAP);
            }
            if (piece.finishReason != null && piece.finishReason !== "") {
              const fr = `\n[finish_reason: ${piece.finishReason}]`;
              accRaw = accRaw ? accRaw + fr : fr.trim();
              if (accRaw.length > RAW_CAP) accRaw = accRaw.slice(-RAW_CAP);
            }
            if (piece.taskWorkspaceId) linkAITaskWorkspace(piece.taskWorkspaceId, userLine);
            if (piece.heartbeat !== undefined) streamPulse += 1;
            patchMessagesForScope(scopeId, (prev) => {
              const copy = [...prev];
              const last = copy[copy.length - 1];
              if (last?.role === "assistant") {
                copy[copy.length - 1] = {
                  role: "assistant",
                  content: acc,
                  progressText: accProgress,
                  executionPlanText: accPlan,
                  thinkingText: accThinking,
                  streamPulse,
                  streamRawText: accRaw,
                };
              }
              return copy;
            });
          }
          if (acc.trim()) {
            const html = await renderMarkdownToHtml(acc);
            patchMessagesForScope(scopeId, (prev) => {
              const copy = [...prev];
              const last = copy[copy.length - 1];
              if (last?.role === "assistant") {
                copy[copy.length - 1] = {
                  role: "assistant",
                  content: acc,
                  ...(html ? { html } : {}),
                  progressText: accProgress,
                  executionPlanText: accPlan,
                  thinkingText: accThinking,
                  streamPulse,
                  streamRawText: accRaw,
                };
              }
              return copy;
            });
          }
          if (!acc.trim()) {
            // Streaming can yield no visible delta.content (e.g. tool-only responses).
            // Fall back to a non-stream request to avoid showing a blank assistant bubble.
            const { content: reply, html, taskWorkspaceId } = await chatCompletionNonStream(model, userLine, apiSid, {
              fancyHtml: true,
              ...searchOpts,
            });
            if (taskWorkspaceId) linkAITaskWorkspace(taskWorkspaceId, userLine);
            const text = reply?.trim() ? reply : "（空回复，请检查模型与密钥配置）";
            patchMessagesForScope(scopeId, (prev) => {
              const copy = [...prev];
              copy[copy.length - 1] = {
                role: "assistant",
                content: text,
                ...(html ? { html } : {}),
              };
              return copy;
            });
          }
        }
      } catch (e) {
        if (isFetchAbortError(e)) {
          toast("已中断", "info");
          patchMessagesForScope(scopeId, (prev) => {
            const copy = [...prev];
            const last = copy[copy.length - 1];
            if (last?.role === "assistant") {
              const base = (last.content ?? "").trim();
              const prog = String(last.progressText ?? "").trim();
              const merged =
                base || (prog && prog !== STREAM_CONNECT_PLACEHOLDER ? prog : "");
              copy[copy.length - 1] = {
                ...last,
                content: merged ? `${merged}\n\n（已中断）` : "（已中断）",
              };
              return copy;
            }
            if (last?.role === "user") {
              return [...copy, { role: "assistant", content: "（已中断）" }];
            }
            return copy;
          });
        } else {
          const msg = formatSendError(e);
          toast(msg, "err");
          patchMessagesForScope(scopeId, (prev) => {
            const copy = [...prev];
            const last = copy[copy.length - 1];
            if (last?.role === "assistant") {
              copy[copy.length - 1] = { role: "assistant", content: `请求失败：${msg}` };
              return copy;
            }
            return [...copy, { role: "assistant", content: `请求失败：${msg}` }];
          });
        }
      } finally {
        if (sendAbortRef.current === sendAc) sendAbortRef.current = null;
        setTurnWorkspaceSearchScope(null);
        bumpWorkspaceMirror();
        setStreamOwnerScopeId(null);
        setBusy(false);
      }
    },
    [
      model,
      sessionId,
      historyScope,
      toast,
      aiWebSearch,
      aiWorkspaceSearch,
      turnWorkspaceSearchScope,
      workspaceSearchScope,
      taskWorkspaceMode,
      currentWorkspaceId,
      patchMessagesForScope,
      bumpWorkspaceMirror,
      linkAITaskWorkspace,
      memorySwitches.voiceCorrections,
    ],
  );

  const onDrop = async (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    dragDepthRef.current = 0;
    setDragOver(false);
    const files = [...e.dataTransfer.files];
    if (!files.length) return;
    await sendText(input || "请分析上传的文件", files);
  };

  const onPickFiles = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files ? [...e.target.files] : [];
    e.target.value = "";
    if (files.length) void sendText(input || "请分析上传的文件", files);
  };

  const handleDragEnter = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (![...e.dataTransfer.types].includes("Files")) return;
    dragDepthRef.current += 1;
    setDragOver(true);
  };

  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    dragDepthRef.current -= 1;
    if (dragDepthRef.current <= 0) {
      dragDepthRef.current = 0;
      setDragOver(false);
    }
  };

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    e.dataTransfer.dropEffect = "copy";
  };

  const onMic = () => {
    if (!voiceInput) {
      toast("已在设置中关闭语音输入", "info");
      return;
    }
    const SR = getSpeechRecognitionConstructor();
    if (!SR) {
      toast("当前浏览器不支持语音识别（请使用 Chrome / Edge 桌面版）", "err");
      return;
    }
    if (speechListeningRef.current) {
      try { recRef.current?.stop(); } catch { /* 已结束 */ }
      return;
    }
    const prefixBeforeVoice = input;
    const rec = new SR();
    rec.lang = "zh-CN";
    rec.interimResults = true;
    rec.continuous = true;
    rec.maxAlternatives = 1;

    /** 连续识别时跨事件累加已定稿文本 */
    let finalBuffer = "";
    /** 最近一次展示串（含未定型临时片段），用于 onend 判断是否提示完成 */
    let lastDisplay = "";
    /** 已在 onerror 中提示过（非 aborted），onend 不再出「完成」避免重复 */
    let endedWithError = false;

    let silenceTimer: ReturnType<typeof setTimeout> | null = null;
    const clearSilenceTimer = () => {
      if (silenceTimer !== null) {
        clearTimeout(silenceTimer);
        silenceTimer = null;
      }
    };
    const scheduleSilenceStop = () => {
      clearSilenceTimer();
      silenceTimer = setTimeout(() => {
        silenceTimer = null;
        try {
          rec.stop();
        } catch {
          /* 已结束 */
        }
      }, VOICE_SILENCE_MS);
    };

    rec.onstart = () => {
      scheduleSilenceStop();
    };

    rec.onresult = (ev: SpeechRecognitionEventLike) => {
      const start = typeof ev.resultIndex === "number" ? ev.resultIndex : 0;
      let interim = "";
      for (let i = start; i < ev.results.length; i++) {
        const seg = ev.results[i];
        if (!seg?.[0]) continue;
        const piece = seg[0].transcript;
        if (seg.isFinal) {
          finalBuffer += piece;
        } else {
          interim += piece;
        }
      }
      lastDisplay = (finalBuffer + interim).trim();
      setInput(prefixBeforeVoice + lastDisplay);
      scheduleSilenceStop();
    };

    rec.onerror = (ev: SpeechRecognitionErrorEventLike) => {
      clearSilenceTimer();
      const code = ev.error || "unknown";
      if (code === "aborted") return;
      endedWithError = true;
      const msg = speechRecognitionErrorMessage(code);
      toast(msg, code === "no-speech" ? "info" : "err");
    };

    rec.onend = () => {
      clearSilenceTimer();
      speechListeningRef.current = false;
      recRef.current = null;
      setVoiceListening(false);
      const combined = `${prefixBeforeVoice}${lastDisplay}`;
      const hadTranscript = lastDisplay.trim().length > 0;
      if (!hadTranscript || !combined.trim()) {
        voiceAsrBaselineRef.current = null;
        pipelineFinalRef.current = null;
      } else {
        const trimmed = combined.trim();
        voiceAsrBaselineRef.current = trimmed;
        pipelineFinalRef.current = trimmed;
        if (memorySwitches.voiceCorrections && model) {
          void runVoiceComposerPipeline({
            asrCombined: trimmed,
            model,
            memoryEnabled: memorySwitches.voiceCorrections,
            setInput,
          }).then(({ pipelineFinal }) => {
            pipelineFinalRef.current = pipelineFinal;
          });
        }
      }
      if (!endedWithError && lastDisplay.trim()) {
        toast("语音识别完成", "ok");
      }
    };

    try {
      speechListeningRef.current = true;
      recRef.current = rec;
      setVoiceListening(true);
      rec.start();
      toast(`请开始说话…（${VOICE_SILENCE_MS / 1000} 秒无声音将自动结束）`, "info");
    } catch {
      speechListeningRef.current = false;
      setVoiceListening(false);
      clearSilenceTimer();
      toast("无法启动语音识别，请稍后重试。", "err");
    }
  };

  const panelShell = showHero
    ? "relative flex min-h-[calc(100dvh-2rem)] min-w-0 flex-1 flex-col overflow-y-auto rounded-[24px] border border-white/36 bg-white/[0.12] p-4 shadow-[0_28px_90px_rgba(72,58,104,0.12),inset_0_1px_0_rgba(255,255,255,0.46)] backdrop-blur-xl md:p-7 dark:border-white/10 dark:bg-white/[0.035] dark:shadow-[0_28px_90px_rgba(0,0,0,0.30),inset_0_1px_0_rgba(255,255,255,0.06)] scrollbar-transparent"
    : "relative flex h-full min-w-0 flex-1 flex-col overflow-y-auto rounded-panel border border-white/44 bg-[rgba(250,249,245,0.72)] p-4 shadow-[0_18px_56px_rgba(80,62,104,0.10),inset_0_1px_0_rgba(255,255,255,0.62)] backdrop-blur-xl md:p-6 dark:border-white/10 dark:bg-white/[0.055] dark:shadow-[0_18px_56px_rgba(0,0,0,0.24),inset_0_1px_0_rgba(255,255,255,0.06)] scrollbar-transparent";
  return (
    <div ref={rootRef} className={showHero ? "mx-auto flex h-full w-full max-w-[1560px] flex-col" : "mx-auto flex h-full w-full max-w-[1400px] flex-col"}>
      <div
        className={panelShell}
        onDragEnter={handleDragEnter}
        onDragLeave={handleDragLeave}
        onDragOver={handleDragOver}
        onDrop={onDrop}
      >
        {dragOver && (
          <div
            className="pointer-events-none absolute inset-0 z-20 flex flex-col items-center justify-end rounded-panel border-2 border-dashed border-charcoal/35 bg-charcoal/[0.04] pb-[5.5rem] pt-8 dark:border-warmBorder/45 dark:bg-onDark/[0.06]"
            aria-hidden
          >
            <div className="mb-3 text-4xl text-charcoal dark:text-onDark">↑</div>
            <p className="text-center text-lg font-medium text-charcoal dark:text-onDark">将文件拖放到此处</p>
            <p className="mt-1 text-center text-sm text-caption dark:text-onDark/70">或在下方输入消息开始对话</p>
          </div>
        )}

        <div className={showHero ? "relative z-10 flex w-full flex-1 flex-col" : "relative z-10 mx-auto flex w-full max-w-2xl flex-1 flex-col md:max-w-[44rem]"}>
        {showHero ? (
          <WorkspaceV3Dashboard
            model={model}
            currentWorkspaceName={currentWorkspaceName}
            onDraft={(value) => setInput(value)}
            onSendPrompt={(value) => void sendText(value)}
            onBindTask={() => openBindTaskModal(false)}
          />
        ) : (
          <div className="mb-6 flex min-w-0 items-center gap-3 rounded-card border border-warmBorder bg-cream px-4 py-3 dark:border-night-border dark:bg-night">
            <BrandLogoStatic size={48} className="h-12 w-12 shrink-0" />
            <div className="flex min-w-0 flex-1 flex-col gap-0.5">
              <div className="flex min-w-0 items-center gap-1.5">
                <ChatSessionTitleBanner title={sessionTitle} onRename={(t) => renameSession(sessionId, t)} />
                <button
                  type="button"
                  className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-warmBorder bg-surfaceSoft text-[15px] leading-none transition hover:border-brand/40 hover:bg-surfaceCard focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/30 disabled:cursor-not-allowed disabled:opacity-45 dark:border-night-border dark:bg-night-soft dark:hover:bg-night-highlight"
                  title="根据当前对话自动总结标题"
                  aria-label="根据当前对话自动总结标题"
                  disabled={titleGenBusy || !messages.some((m) => m.role === "user")}
                  onClick={() => void runAutoTitle()}
                >
                  {titleGenBusy ? "…" : "AI"}
                </button>
                <button
                  type="button"
                  className="shrink-0 rounded-lg border border-warmBorder bg-surfaceSoft px-3 py-2 text-xs font-medium text-caption transition hover:border-brand/40 hover:bg-surfaceCard hover:text-charcoal focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/30 dark:border-night-border dark:bg-night-soft dark:text-onDark/70 dark:hover:bg-night-highlight dark:hover:text-onDark"
                  title="开启一条新对话"
                  onClick={() => {
                    newConversation();
                    setInput("");
                  }}
                >
                  新对话
                </button>
              </div>
              <p className="text-[11px] font-normal leading-snug text-caption dark:text-onDark/78">
                模型可用时，每轮助手回复后会自动概括标题；也可点 AI 立即总结。若手动改过标题，点 AI 将覆盖并恢复随后自动更新。
              </p>
            </div>
          </div>
        )}

        {!showHero && workspaceJumpBanner ? (
          <div
            className="mb-5 flex flex-col gap-3 rounded-card border border-brand/45 bg-brand/[0.07] px-4 py-3 dark:border-brand/40 dark:bg-brand/[0.11] sm:flex-row sm:items-center sm:justify-between"
            role="status"
          >
            <div className="min-w-0 flex-1">
              <p className="text-sm font-medium text-charcoal dark:text-onDark">
                本对话已关联任务工作区「
                {(
                  workspaceJumpBanner.titleHint?.trim() ||
                  (currentWorkspaceId === workspaceJumpBanner.id ? currentWorkspaceName.trim() : "") ||
                  "本轮对话"
                ).slice(0, 48)}
                」；可在工作台查看运行与上下文（其它对话亦可单独绑定同一工作台）
              </p>
            </div>
            <div className="flex shrink-0 flex-wrap items-center gap-2">
              <Link
                to={`/workspace?ws=${encodeURIComponent(workspaceJumpBanner.id)}`}
                title={workspaceJumpBanner.id}
                className="btn-brand px-4 py-2 text-xs focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/35"
              >
                进入任务工作区
              </Link>
              <button
                type="button"
                className="rounded-btn border border-warmBorder px-3 py-2 text-xs font-normal text-caption transition hover:bg-surfaceSoft dark:border-night-border dark:text-onDark/70 dark:hover:bg-onDark/[0.06]"
                onClick={() => setWorkspaceJumpBanner(null)}
              >
                收起
              </button>
            </div>
          </div>
        ) : null}

      {!showHero ? (
      <div className="flex min-h-0 flex-1 flex-col gap-4 pb-2">
        <div className="flex flex-col gap-3">
          {messages.map((msg, i) => (
            <div
              key={i}
              className={msg.role === "user" ? "flex justify-end" : "flex justify-start"}
            >
              <div
                className={
                  msg.role === "user"
                    ? "max-w-[85%] rounded-card rounded-br-btn bg-night px-4 py-3 text-sm font-normal text-onDark dark:bg-night dark:text-onDark"
                    : "max-w-[85%] rounded-card rounded-bl-btn border border-warmBorder bg-surfaceCard px-4 py-3 text-sm font-normal text-charcoal dark:border-night-border dark:bg-night-soft dark:text-onDark"
                }
              >
                {msg.role === "assistant" && (
                  <div className="mb-3 flex items-center gap-2">
                    <BrandLogoStatic size={40} className="h-10 w-10 shrink-0" />
                    <span className="text-[11px] font-semibold uppercase tracking-wide text-caption dark:text-onDark/65">
                      Uniflo
                    </span>
                  </div>
                )}
                {msg.role === "assistant" && (msg.progressText || msg.executionPlanText || msg.thinkingText || msg.streamRawText) && (
                  <div className="mb-3 space-y-2 border-b border-warmBorder pb-3 dark:border-night-border">
                    {msg.executionPlanText ? (
                      <div>
                        <div className="mb-1 text-[11px] font-medium uppercase tracking-wide text-caption dark:text-onDark/65">
                          执行计划
                        </div>
                        <div className="max-h-28 overflow-y-auto whitespace-pre-wrap rounded-btn border border-warmBorder bg-cream px-2 py-1.5 font-mono text-[12px] text-charcoal dark:border-night-border panel-night dark:text-onDark scrollbar-transparent">
                          {msg.executionPlanText}
                        </div>
                      </div>
                    ) : null}
                    {msg.progressText ? (
                      <div>
                        <div className="mb-1 text-[11px] font-medium uppercase tracking-wide text-caption dark:text-onDark/65">
                          处理进度
                        </div>
                        <div className="max-h-36 overflow-y-auto whitespace-pre-wrap rounded-btn border border-warmBorder bg-cream px-2 py-1.5 font-mono text-[12px] text-charcoal dark:border-night-border panel-night dark:text-onDark scrollbar-transparent">
                          {msg.progressText}
                          {streamUiHere && i === messages.length - 1 && (
                            <span
                              key={`p-${msg.streamPulse ?? 0}`}
                              className="ml-0.5 inline-block h-3 w-1 animate-pulse bg-brand/80 align-middle"
                            />
                          )}
                        </div>
                      </div>
                    ) : null}
                    {msg.thinkingText ? (
                      <div>
                        <div className="mb-1 text-[11px] font-medium uppercase tracking-wide text-caption dark:text-onDark/65">
                          思考过程
                        </div>
                        <div className="max-h-48 overflow-y-auto whitespace-pre-wrap rounded-btn border border-warmBorder bg-cream px-2 py-1.5 font-mono text-[12px] leading-relaxed text-charcoal dark:border-night-border panel-night dark:text-onDark scrollbar-transparent">
                          {msg.thinkingText}
                          {streamUiHere && i === messages.length - 1 && (
                            <span
                              key={`t-${msg.streamPulse ?? 0}`}
                              className="ml-0.5 inline-block h-3 w-1 animate-pulse bg-brand/80 align-middle"
                            />
                          )}
                        </div>
                      </div>
                    ) : null}
                    {msg.streamRawText ? (
                      <details
                        className="group rounded-btn border border-warmBorder bg-cream dark:border-night-border dark:bg-night"
                        open={
                          i === messages.length - 1
                            ? rawStreamOpenOverride !== null
                              ? rawStreamOpenOverride
                              : true
                            : false
                        }
                        onToggle={(e) => {
                          if (i === messages.length - 1) setRawStreamOpenOverride(e.currentTarget.open);
                        }}
                      >
                        <summary className="cursor-pointer select-none px-2 py-1.5 text-[11px] font-normal text-caption hover:text-charcoal dark:text-onDark/65 dark:hover:text-onDark">
                          调用记录（SSE <code className="text-[10px]">data:</code> 帧）
                        </summary>
                        <pre className="max-h-64 overflow-auto whitespace-pre-wrap break-all px-2 pb-2 font-mono text-[10px] leading-snug text-caption dark:text-onDark/78 scrollbar-transparent">
                          {msg.streamRawText}
                        </pre>
                      </details>
                    ) : null}
                  </div>
                )}
                {msg.role === "assistant" && msg.html ? (
                  <div
                    className="uniflo-md-root mb-3 max-w-full overflow-x-auto text-left [&_a]:break-all"
                    dangerouslySetInnerHTML={{ __html: msg.html }}
                  />
                ) : (
                  <div
                    className={[
                      "mb-3 min-h-[1.35rem] whitespace-pre-wrap",
                      msg.role === "user" ? "text-onDark" : "text-charcoal dark:text-onDark",
                    ].join(" ")}
                  >
                    {msg.content}
                    {msg.role === "assistant" &&
                      !msg.content?.trim() &&
                      streamUiHere &&
                      i === messages.length - 1 && (
                        <span className="text-caption dark:text-onDark/75">{STREAM_CONNECT_PLACEHOLDER}</span>
                      )}
                    {msg.role === "assistant" &&
                      streamUiHere &&
                      i === messages.length - 1 &&
                      !!msg.content?.trim() && (
                        <span
                          key={`c-${msg.streamPulse ?? 0}`}
                          className="ml-0.5 inline-block h-3 w-1 animate-pulse bg-brand/70 align-middle"
                        />
                      )}
                  </div>
                )}
              </div>
            </div>
          ))}
          <div ref={bottomRef} />
        </div>

        {proactiveSuggestions && (
          <div className="flex flex-wrap gap-2">
            <span className="w-full text-xs font-normal text-caption dark:text-onDark/65">试试这些</span>
            {SUGGESTIONS.map((s) => (
              <button
                key={s}
                type="button"
                className={SUGGESTION_PILL}
                onClick={() => void sendText(s)}
              >
                {s}
              </button>
            ))}
          </div>
        )}
      </div>
      ) : null}

      <input
        ref={fileInputRef}
        type="file"
        multiple
        className="hidden"
        onChange={onPickFiles}
        aria-hidden
      />

      <div
        className={
          showHero
            ? "relative z-20 mt-5 rounded-[18px] border border-white/46 bg-white/24 p-3 shadow-[0_18px_48px_rgba(80,62,104,0.11),inset_0_1px_0_rgba(255,255,255,0.62)] backdrop-blur-2xl dark:border-white/10 dark:bg-white/[0.05] dark:shadow-[0_18px_48px_rgba(0,0,0,0.25),inset_0_1px_0_rgba(255,255,255,0.06)]"
            : "relative z-20 mt-4 rounded-[16px] border border-white/40 bg-[rgba(250,249,245,0.90)] p-3 shadow-[0_8px_24px_rgba(80,62,104,0.08),inset_0_1px_0_rgba(255,255,255,0.60)] backdrop-blur-xl dark:border-white/10 dark:bg-[rgba(30,28,26,0.85)] dark:shadow-[0_8px_24px_rgba(0,0,0,0.28),inset_0_1px_0_rgba(255,255,255,0.06)]"
        }
      >
        <div className="mb-2 flex flex-wrap items-center gap-2 px-1">
          <span className="text-xs font-normal text-caption dark:text-onDark/65">本对话</span>
          <button
            type="button"
            className={[
              "rounded-full border px-3 py-1 text-xs font-normal transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/35",
              aiWebSearch
                ? "border-transparent bg-brand text-white dark:bg-brand dark:text-white"
                : "border border-charcoal/35 bg-transparent text-caption hover:bg-surfaceSoft dark:border-warmBorder/55 dark:text-onDark/70 dark:hover:bg-onDark/[0.06]",
            ].join(" ")}
            onClick={() => setAiWebSearch(!aiWebSearch)}
            aria-pressed={aiWebSearch}
            title={aiWebSearch ? "已开启：助手可使用联网搜索" : "已关闭：不使用网页搜索"}
          >
            联网搜索
          </button>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              className={[
                "rounded-full border px-3 py-1 text-xs font-normal transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/35",
                aiWorkspaceSearch
                  ? "border-transparent bg-brand text-white dark:bg-brand dark:text-white"
                  : "border border-charcoal/35 bg-transparent text-caption hover:bg-surfaceSoft dark:border-warmBorder/55 dark:text-onDark/70 dark:hover:bg-onDark/[0.06]",
              ].join(" ")}
              onClick={() => setAiWorkspaceSearch(!aiWorkspaceSearch)}
              aria-pressed={aiWorkspaceSearch}
              title={
                aiWorkspaceSearch
                  ? "已开启：可在当前选择的本地目录范围内检索"
                  : "已关闭：不在本地文件夹中搜索"
              }
            >
              文件夹搜索
            </button>
            {aiWorkspaceSearch ? (
              <button
                type="button"
                className="max-w-[220px] truncate rounded-full border border-white/46 bg-white/24 px-3 py-1 text-xs font-normal text-caption shadow-[0_10px_24px_rgba(80,62,104,0.08)] backdrop-blur-2xl transition hover:-translate-y-0.5 hover:border-brand/30 hover:bg-white/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/35 dark:border-white/12 dark:bg-white/[0.045] dark:text-onDark/70"
                onClick={() => setWorkspaceScopePickerOpen(true)}
                title={`当前文件夹搜索范围：${workspaceScopeDisplay(effectiveWorkspaceSearchScope)}`}
              >
                范围：{workspaceScopeDisplay(effectiveWorkspaceSearchScope)}
                {turnWorkspaceSearchScope ? " · 本轮" : ""}
              </button>
            ) : null}
          </div>
          <button
            type="button"
            className={[
              "rounded-full border px-3 py-1 text-xs font-normal transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/35",
              taskWorkspaceMode
                ? "border-transparent bg-brand text-white dark:bg-brand dark:text-white"
                : "border border-charcoal/35 bg-transparent text-caption hover:bg-surfaceSoft dark:border-warmBorder/55 dark:text-onDark/70 dark:hover:bg-onDark/[0.06]",
            ].join(" ")}
            onClick={() => setTaskWorkspaceMode(!taskWorkspaceMode)}
            aria-pressed={taskWorkspaceMode}
            title={
              taskWorkspaceMode
                ? "已开启：在满足阈值时为本轮自动创建或复用任务工作区；单轮资讯摘要等轻量请求仍不建区"
                : "已关闭：对话中不会因复杂度和工具调用自动新建任务工作区；请在工作台创建或手动关联"
            }
          >
            任务工作区模式
          </button>
          {!currentWorkspaceId ? (
            <button
              type="button"
              className="rounded-full border border-charcoal/35 bg-transparent px-3 py-1 text-xs font-normal text-caption transition hover:bg-surfaceSoft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/35 dark:border-warmBorder/55 dark:text-onDark/70 dark:hover:bg-onDark/[0.06]"
              onClick={() => openBindTaskModal(false)}
              title="选择工作台任务并确认后，本对话将固定使用该任务的上下文与记录；解除前不会在工具栏里随意改绑"
            >
              绑定任务
            </button>
          ) : null}
          {currentWorkspaceId ? (
            <>
              <span className="mx-1 hidden text-caption sm:inline dark:text-onDark/70">|</span>
              <span className="text-[11px] font-normal text-caption dark:text-onDark/65">
                本对话引用
                <span className="mx-1 max-w-[160px] truncate align-middle font-medium text-charcoal dark:text-onDark" title={currentWorkspaceId}>
                  {currentWorkspaceName || compactWorkspaceId(currentWorkspaceId)}
                </span>
              </span>
              <Link
                to={`/workspace?ws=${encodeURIComponent(currentWorkspaceId)}`}
                className="rounded-full border border-brand/40 px-3 py-1 text-xs font-normal text-brand transition hover:bg-brand/[0.08] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/35 dark:border-brand/35 dark:text-brand"
              >
                工作台
              </Link>
              <button
                type="button"
                className="rounded-full border border-charcoal/35 bg-transparent px-3 py-1 text-xs font-normal text-caption transition hover:bg-surfaceSoft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/35 dark:border-warmBorder/55 dark:text-onDark/70 dark:hover:bg-onDark/[0.06]"
                onClick={() => openBindTaskModal(true)}
                title="改为绑定其他任务：会先备份当前显示到本会话存储，再载入新任务的共用工作区记录（类似重新挂载上下文）"
              >
                切换任务
              </button>
              <button
                type="button"
                className="rounded-full border border-warmBorder px-3 py-1 text-xs font-normal text-caption transition hover:bg-surfaceSoft dark:border-night-border dark:text-onDark/70 dark:hover:bg-onDark/[0.06]"
                onClick={unlinkTaskWorkspaceForSession}
                title="解除后，下一轮请求将不再带上该任务工作区 id（可多会话共用同一工作台，互不强制同步）"
              >
                解除引用
              </button>
            </>
          ) : null}
        </div>
        <div
          className={[
            showHero
              ? "flex items-end gap-1 rounded-[14px] border border-white/42 bg-white/28 px-2 py-2 transition dark:border-white/10 dark:bg-white/[0.045]"
              : "flex items-end gap-2 rounded-[12px] border border-white/50 bg-white/40 px-3 py-3 shadow-[inset_0_1px_0_rgba(255,255,255,0.60)] transition dark:border-white/[0.08] dark:bg-white/[0.06] dark:shadow-[inset_0_1px_0_rgba(255,255,255,0.04)]",
            dragOver ? "border-brand/40 ring-2 ring-brand/20 dark:border-brand/35 dark:ring-brand/25" : "",
          ].join(" ")}
        >
          <button
            type="button"
            className="shrink-0 rounded-full border border-transparent bg-cream p-2.5 text-caption transition hover:bg-charcoal/[0.04] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/35 dark:bg-night dark:text-onDark/70 dark:hover:bg-onDark/[0.06]"
            onClick={() => fileInputRef.current?.click()}
            disabled={busy}
            title="上传文件"
            aria-label="上传文件"
          >
            <ProtoIconPaperclip className="h-5 w-5" />
          </button>
          <input
            type="text"
            className="caret-brand dark:caret-onDark min-w-0 flex-1 bg-transparent px-2 py-1.5 text-base font-normal outline-none placeholder:text-caption dark:text-onDark"
            style={{ caretColor: "var(--uniflo-caret)" }}
            placeholder="Message UniFlo…"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                if (isImeComposingKeyEvent(e)) return;
                e.preventDefault();
                void sendText(input);
              }
            }}
            disabled={busy}
          />
          <button
            type="button"
            className={`relative shrink-0 rounded-xl p-1.5 transition ${
              voiceListening
                ? "bg-brand text-white shadow-sm shadow-brand/25"
                : "rounded-full border border-transparent bg-cream text-caption hover:bg-charcoal/[0.04] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/35 dark:bg-night dark:text-onDark/70 dark:hover:bg-onDark/[0.06]"
            }`}
            onClick={onMic}
            title={voiceListening ? "点击停止识别" : "语音输入"}
          >
            {voiceListening && (
              <span className="pointer-events-none absolute inset-0 rounded-xl animate-ping bg-brand/40" aria-hidden />
            )}
            {voiceListening ? (
              <BrandLogoAnimated tone="onBrand" size={22} className="h-5 w-5 shrink-0" />
            ) : (
              <BrandLogoStatic size={22} className="h-5 w-5 shrink-0 opacity-[0.92]" />
            )}
          </button>
          {busy ? (
            <button
              type="button"
              className="shrink-0 rounded-xl border border-warmBorder bg-transparent px-3 py-2 text-sm font-medium text-caption transition hover:bg-surfaceSoft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/35 dark:border-night-border dark:text-onDark/75 dark:hover:bg-onDark/[0.06]"
              onClick={interruptSend}
              title="停止当前生成，并请求服务端取消本会话中的进行中的回复"
            >
              中断
            </button>
          ) : null}
          <button
            type="button"
            className="btn-brand shrink-0 px-5 py-2.5 text-sm"
            disabled={busy}
            onClick={() => void sendText(input)}
            title="发送"
          >
            {busy ? "…" : "发送"}
          </button>
        </div>
        {!model && (
          <p className="mt-2 text-center text-xs text-caption dark:text-onDark/65">
            未检测到模型：请在本机执行{" "}
            <code className="rounded-xs border border-warmBorder bg-surfaceSoft px-1 font-mono text-[11px] dark:border-night-border dark:bg-night-soft">uniflo serve</code> 并确认{" "}
            <code className="rounded-xs border border-warmBorder bg-surfaceSoft px-1 font-mono text-[11px] dark:border-night-border dark:bg-night-soft">~/.uniflo/config.json</code>{" "}
            已配置 LLM；开发时另开终端运行{" "}
            <code className="rounded-xs border border-warmBorder bg-surfaceSoft px-1 font-mono text-[11px] dark:border-night-border dark:bg-night-soft">npm run dev</code>。
          </p>
        )}
      </div>
        </div>
      </div>

      <WorkspaceFolderScopePicker
        open={workspaceScopePickerOpen}
        value={effectiveWorkspaceSearchScope}
        onApply={applyWorkspaceFolderScope}
        onClose={() => setWorkspaceScopePickerOpen(false)}
      />

      {bindTaskModalOpen ? (
        <div
          className="fixed inset-0 z-50 flex items-end justify-center bg-charcoal/45 p-4 backdrop-blur-[2px] sm:items-center"
          role="presentation"
          onClick={() => setBindTaskModalOpen(false)}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="bind-task-title"
            className="flex max-h-[85vh] w-full max-w-md flex-col overflow-hidden rounded-panel border border-warmBorder bg-cream shadow-xl dark:border-night-border dark:bg-night"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="border-b border-warmBorder px-4 py-3 dark:border-night-border">
              <h2 id="bind-task-title" className="text-sm font-medium text-charcoal dark:text-onDark">
                {bindTaskIsSwitch ? "切换绑定的任务" : "绑定任务工作区"}
              </h2>
              <p className="mt-1.5 text-xs font-normal leading-relaxed text-caption dark:text-onDark/65">
                {bindTaskIsSwitch ? (
                  <>
                    将把<span className="font-medium text-charcoal dark:text-onDark">当前画面中的对话正文</span>
                    备份到本会话存储，然后改读新任务在「工作区」下的共用记录，效果上类似重新挂载一套任务上下文。
                    若新任务此前在别处有过聊天，会显示对应历史。
                  </>
                ) : (
                  <>
                    确认后将把<span className="font-medium text-charcoal dark:text-onDark">本对话</span>
                    固定到所选任务；之后不会在工具栏里随意改绑，如需更换请使用「切换任务」或「解除引用」。
                  </>
                )}
              </p>
            </div>
            <div className="flex flex-1 flex-col gap-3 overflow-y-auto px-4 py-3 scrollbar-transparent">
              <label className="block text-xs font-normal text-caption dark:text-onDark/65" htmlFor="bind-task-select">
                选择工作台任务
              </label>
              <select
                id="bind-task-select"
                className="w-full cursor-pointer rounded-btn border border-warmBorder bg-[rgba(250,249,245,0.9)] px-3 py-2 text-sm font-normal text-charcoal focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/35 dark:border-night-border dark:bg-[rgba(46,44,40,0.92)] dark:text-onDark"
                value={bindTaskPickId}
                onFocus={() => void refreshWorkspacePicker()}
                onChange={(e) => setBindTaskPickId(e.target.value)}
              >
                <option value="">— 请选择 —</option>
                {workspacePickerList
                  .filter((w) => w.status === "active" || w.status === "draft")
                  .map((w) => {
                    const label = (w.title || w.id).trim();
                    return (
                      <option key={w.id} value={w.id}>
                        {label.length > 72 ? `${label.slice(0, 70)}…` : label}
                      </option>
                    );
                  })}
              </select>
              {workspacePickerList.length === 0 ? (
                <p className="text-xs text-caption dark:text-onDark/78">
                  尚未拉取到任务列表，请确认已运行 uniflo serve；或先到工作台创建任务后再试。
                </p>
              ) : null}
            </div>
            <div className="flex flex-wrap items-center justify-end gap-2 border-t border-warmBorder px-4 py-3 dark:border-night-border">
              <button
                type="button"
                className="rounded-full border border-warmBorder px-4 py-1.5 text-xs font-normal text-caption transition hover:bg-surfaceSoft dark:border-night-border dark:text-onDark/75 dark:hover:bg-onDark/[0.06]"
                onClick={() => setBindTaskModalOpen(false)}
              >
                取消
              </button>
              <button
                type="button"
                className="btn-brand px-4 py-1.5 text-xs"
                onClick={() => confirmBindTask()}
              >
                确认绑定
              </button>
            </div>
          </div>
        </div>
      ) : null}

    </div>
  );
}
