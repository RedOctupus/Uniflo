import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { BrandLogoAnimated, BrandLogoStatic } from "@/components/BrandLogo";
import {
  UniFloIconEdit,
  UniFloIconPaperclip,
} from "@/components/UniFloIcons";
import { ChatWorkspaceLedgerMirror } from "@/components/ChatWorkspaceLedgerMirror";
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

const HERO_SLIDES = [
  { key: "克制", headline: "一个入口，所有工作归轨",   subline: "文件、提问、文档——丢进来就归位，自动编排，一直在跑" },
  { key: "温语", headline: "你只管丢进来，剩下的我来", subline: "上传文件、直接提问、或把文档拖进来——它们会自然就位，按同一套节奏持续流动" },
  { key: "节律", headline: "入轨 · 编排 · 运转",       subline: "文件、提问、文档——进来就跑，不用你管" },
  { key: "意象", headline: "你是核心，工作自然围绕",   subline: "文件和问题进入轨道后，由统一中枢承载流转——不散开，不碰撞" },
  { key: "宣言", headline: "统一核心，持续流转",        subline: "把文件、问题或文档丢进来——它们会自动入轨，由统一运行时编排推进" },
] as const;

const SLIDE_INTERVAL_MS = 7000;
const SLIDE_FADE_MS = 300;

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

export function AIHome({ toast }: { toast: (m: string, t?: "ok" | "err" | "info") => void }) {
  const { pathname } = useLocation();
  const { sessionId, sessions, touchSession, renameSession, applyAutoGeneratedTitle } = useChatSession();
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
  const [workspaceMirrorNonce, setWorkspaceMirrorNonce] = useState(0);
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
  const [slideIndex, setSlideIndex] = useState(0);
  const [slideVisible, setSlideVisible] = useState(true);
  /** 仅占位/光标：仅在「本条会话正在流式输出且当前选中该会话」时显示 */
  const streamUiHere = busy && streamOwnerScopeId !== null && streamOwnerScopeId === historyScope;
  const showHero = !messages.some((m) => m.role === "user");

  useEffect(() => {
    fetchModelId()
      .then(setModel)
      .catch(() => setModel(null));
  }, []);

  useEffect(() => {
    void ensureVoiceCorrectionsLoaded();
  }, []);

  useEffect(() => {
    if (!showHero) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    if (input.trim()) return;
    const timer = setInterval(() => {
      setSlideVisible(false);
      setTimeout(() => {
        setSlideIndex((i) => (i + 1) % HERO_SLIDES.length);
        setSlideVisible(true);
      }, SLIDE_FADE_MS);
    }, SLIDE_INTERVAL_MS);
    return () => clearInterval(timer);
  }, [showHero, input]);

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

  /** Layout 常驻挂载 AIHome：从工作区页返回 `/` 或跨标签更新 localStorage 时重读本对话绑定。 */
  useEffect(() => {
    if (pathname !== "/") return;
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

  useLayoutEffect(() => {
    if (!stickToBottomRef.current) return;
    bottomRef.current?.scrollIntoView({
      behavior: streamUiHere ? "auto" : "smooth",
    });
  }, [messages, historyScope, streamUiHere]);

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
        const searchOpts = {
          enableWebSearch: aiWebSearch,
          enableWorkspaceSearch: aiWorkspaceSearch,
          workspaceRootId: selectedStorageRootId(),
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

  const panelShell =
    "relative flex min-h-[min(72vh,calc(100vh-9rem))] min-w-0 flex-1 flex-col overflow-visible rounded-panel border border-warmBorder bg-[rgba(250,249,245,0.75)] backdrop-blur-md dark:border-night-border dark:bg-[rgba(30,28,26,0.60)] dark:backdrop-blur-md";
  return (
    <div ref={rootRef} className="mx-auto flex w-full max-w-[1400px] flex-col">
      <div
        className={`relative flex min-h-[min(72vh,calc(100vh-9rem))] min-w-0 flex-1 flex-col overflow-visible ${panelShell} p-4 md:p-6`}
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

        <div className="relative z-10 mx-auto flex w-full max-w-2xl flex-1 flex-col md:max-w-[44rem]">
        {showHero ? (
          <div className="mb-8 flex flex-col items-center px-2 pt-2 text-center">
            <div className="mx-auto flex h-44 w-44 items-center justify-center md:h-52 md:w-52">
              <BrandLogoAnimated size={208} className="h-full w-full motion-reduce:hidden [&_svg]:block" />
              <BrandLogoStatic size={208} className="hidden h-full w-full motion-reduce:block [&_svg]:block" />
            </div>
            <div style={{ opacity: slideVisible ? 1 : 0, transition: `opacity ${SLIDE_FADE_MS}ms ease` }}>
              <h1 className="font-display mt-8 text-balance text-4xl font-normal tracking-display text-charcoal dark:text-onDark md:text-6xl md:tracking-hero">
                {HERO_SLIDES[slideIndex].headline}
              </h1>
              <p className="mx-auto mt-4 max-w-lg text-center text-pretty text-lg font-normal leading-relaxed text-caption dark:text-onDark/75">
                {HERO_SLIDES[slideIndex].subline}
              </p>
            </div>
          </div>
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
                  {titleGenBusy ? "…" : "✨"}
                </button>
              </div>
              <p className="text-[11px] font-normal leading-snug text-caption dark:text-onDark/55">
                模型可用时，每轮助手回复后会自动概括标题；也可点 ✨ 立即总结。若手动改过标题，点 ✨ 将覆盖并恢复随后自动更新。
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
                        <div className="max-h-28 overflow-y-auto whitespace-pre-wrap rounded-btn border border-warmBorder bg-cream px-2 py-1.5 font-mono text-[12px] text-charcoal dark:border-night-border panel-night dark:text-onDark">
                          {msg.executionPlanText}
                        </div>
                      </div>
                    ) : null}
                    {msg.progressText ? (
                      <div>
                        <div className="mb-1 text-[11px] font-medium uppercase tracking-wide text-caption dark:text-onDark/65">
                          处理进度
                        </div>
                        <div className="max-h-36 overflow-y-auto whitespace-pre-wrap rounded-btn border border-warmBorder bg-cream px-2 py-1.5 font-mono text-[12px] text-charcoal dark:border-night-border panel-night dark:text-onDark">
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
                        <div className="max-h-48 overflow-y-auto whitespace-pre-wrap rounded-btn border border-warmBorder bg-cream px-2 py-1.5 font-mono text-[12px] leading-relaxed text-charcoal dark:border-night-border panel-night dark:text-onDark">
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
                        <pre className="max-h-64 overflow-auto whitespace-pre-wrap break-all px-2 pb-2 font-mono text-[10px] leading-snug text-caption dark:text-onDark/55">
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

        {currentWorkspaceId.trim().length > 0 ? (
          <ChatWorkspaceLedgerMirror workspaceId={currentWorkspaceId} refreshKey={workspaceMirrorNonce} />
        ) : null}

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

      <input
        ref={fileInputRef}
        type="file"
        multiple
        className="hidden"
        onChange={onPickFiles}
        aria-hidden
      />

      <div className="relative sticky bottom-0 z-20 mt-2 border-t border-warmBorder/70 bg-[rgba(250,249,245,0.82)] pb-2 pt-4 backdrop-blur-md dark:border-night-border dark:bg-[rgba(26,24,22,0.75)] dark:backdrop-blur-md">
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
                ? "已开启：可在工作区/用户文件夹内检索"
                : "已关闭：不在本地文件夹中搜索"
            }
          >
            文件夹搜索
          </button>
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
              <span className="mx-1 hidden text-caption sm:inline dark:text-onDark/45">|</span>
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
            "flex items-end gap-1 rounded-btn border border-warmBorder bg-[rgba(250,249,245,0.90)] px-2 py-2 transition dark:border-night-border dark:bg-[rgba(46,44,40,0.90)]",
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
            <UniFloIconPaperclip className="h-5 w-5" />
          </button>
          <input
            type="text"
            className="caret-brand dark:caret-onDark min-w-0 flex-1 bg-transparent px-1 py-2 text-base font-normal outline-none placeholder:text-caption dark:text-onDark"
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
            <div className="flex flex-1 flex-col gap-3 overflow-y-auto px-4 py-3">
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
                <p className="text-xs text-caption dark:text-onDark/55">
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
