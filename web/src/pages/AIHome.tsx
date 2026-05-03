import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { UnifloMascot } from "@/components/UnifloMascot";
import { ChatWorkspaceLedgerMirror } from "@/components/ChatWorkspaceLedgerMirror";
import {
  chatCompletionNonStream,
  chatCompletionStream,
  chatMultipart,
  fetchModelId,
  fetchTaskWorkspaces,
  generateSessionTitle,
  renderMarkdownToHtml,
} from "@/lib/api";
import { useChatSession } from "@/context/ChatSessionContext";
import { useAppState } from "@/context/AppState";
import { useChatHistory } from "@/hooks/useChatHistory";
import {
  getTaskWorkspaceBinding,
  setTaskWorkspaceBinding,
  clearTaskWorkspaceBinding,
} from "@/lib/sessionTaskWorkspace";
import {
  githubIssueAssistantLine,
  subscribeGithubIssueWatchEvents,
} from "@/lib/githubIssueAlerts";
import {
  getSpeechRecognitionConstructor,
  speechRecognitionErrorMessage,
  VOICE_SILENCE_MS,
  type SpeechRecognitionErrorEventLike,
  type SpeechRecognitionEventLike,
} from "@/lib/speechRecognition";

const SUGGESTIONS = [
  "列出工作区里的文件",
  "总结一份文档",
  "按类型整理文件",
];

const SUGGESTION_PILL =
  "rounded-full border border-warmBorder bg-surfaceSoft px-3 py-1.5 text-xs font-normal text-charcoal transition hover:bg-surfaceCard focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/35 dark:border-night-border dark:bg-night-soft dark:text-onDark hover-panel-night";

/** 首包未到前占位，避免在「处理进度」空白时长期只显示「等待服务器响应」 */
const STREAM_CONNECT_PLACEHOLDER = "正在连接服务器…";

/** Pixels from bottom of scroll container — if farther than this, new chunks won't auto-scroll. */
const SCROLL_STICKY_BOTTOM_PX = 96;

function compactWorkspaceId(id: string): string {
  const t = id.trim();
  if (t.length <= 14) return t;
  return `${t.slice(0, 8)}…${t.slice(-4)}`;
}

function formatSendError(e: unknown): string {
  const raw = e instanceof Error ? e.message : String(e);
  const abort =
    (typeof DOMException !== "undefined" &&
      e instanceof DOMException &&
      e.name === "AbortError") ||
    /abort/i.test(raw);
  if (abort) {
    return `${raw}（长流式：请确认 uniflo serve 已运行，并重启 npm run dev；使用 accel-proxy 时设 VITE_API_PROXY_TARGET=http://127.0.0.1:8001）`;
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
  const { sessionId, touchSession } = useChatSession();
  const {
    proactiveSuggestions,
    voiceInput,
    aiWebSearch,
    setAiWebSearch,
    aiWorkspaceSearch,
    setAiWorkspaceSearch,
    taskWorkspaceMode,
    setTaskWorkspaceMode,
  } = useAppState();
  const [model, setModel] = useState<string | null>(null);
  const { messages, patchMessagesForScope } = useChatHistory(sessionId, []);
  useEffect(() => {
    const unsub = subscribeGithubIssueWatchEvents((events) => {
      if (!events.length) return;
      for (const ev of events) {
        patchMessagesForScope(sessionId, (prev) => [
          ...prev,
          { role: "assistant", content: githubIssueAssistantLine(ev) },
        ]);
      }
    });
    return unsub;
  }, [sessionId, patchMessagesForScope]);
  const [input, setInput] = useState("");
  const [currentWorkspaceId, setCurrentWorkspaceId] = useState(() =>
    getTaskWorkspaceBinding(sessionId),
  );
  const [currentWorkspaceName, setCurrentWorkspaceName] = useState<string>("");
  /** 本条对话刚关联的任务工作区，用于醒目的「跳转工作区」引导 */
  const [workspaceJumpBanner, setWorkspaceJumpBanner] = useState<{ id: string } | null>(null);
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
  const [voiceListening, setVoiceListening] = useState(false);
  /** 仅占位/光标：仅在「本条会话正在流式输出且当前选中该会话」时显示 */
  const streamUiHere = busy && streamOwnerScopeId !== null && streamOwnerScopeId === sessionId;
  const showHero = !messages.some((m) => m.role === "user");

  useEffect(() => {
    fetchModelId()
      .then(setModel)
      .catch(() => setModel(null));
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
  }, [messages, sessionId, streamUiHere]);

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

  const linkAITaskWorkspace = useCallback(
    (id: string | undefined) => {
      const w = typeof id === "string" ? id.trim() : "";
      if (!w) return;
      setTaskWorkspaceBinding(sessionId, w);
      setCurrentWorkspaceId(w);
      setWorkspaceJumpBanner({ id: w });
      bumpWorkspaceMirror();
    },
    [sessionId, bumpWorkspaceMirror],
  );

  const unlinkTaskWorkspaceForSession = useCallback(() => {
    clearTaskWorkspaceBinding(sessionId);
    setCurrentWorkspaceId("");
    setWorkspaceJumpBanner(null);
    toast("已解除本对话与任务工作区的关联（其它对话若绑定同一工作区不受影响）", "ok");
  }, [sessionId, toast]);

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
      const scopeId = sessionId;
      const baseline = messagesRef.current;
      stickToBottomRef.current = true;
      setRawStreamOpenOverride(null);
      setBusy(true);
      setStreamOwnerScopeId(scopeId);
      setInput("");
      setWorkspaceJumpBanner(null);
      try {
        const searchOpts = {
          enableWebSearch: aiWebSearch,
          enableWorkspaceSearch: aiWorkspaceSearch,
          ...(taskWorkspaceMode ? { taskWorkspaceMode: true as const } : {}),
          ...(currentWorkspaceId ? { workspaceId: currentWorkspaceId } : {}),
        };
        if (files.length > 0) {
          patchMessagesForScope(
            scopeId,
            (prev) => [...prev, { role: "user", content: userLine }],
            baseline,
          );
          const { content: reply, html, taskWorkspaceId } = await chatMultipart(userLine, files, scopeId, searchOpts);
          if (taskWorkspaceId) linkAITaskWorkspace(taskWorkspaceId);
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
                thinkingText: "",
                streamPulse: 0,
                streamRawText: "",
              },
            ],
            baseline,
          );
          const apiSid = scopeId;
          for await (const piece of chatCompletionStream(model, userLine, apiSid, searchOpts)) {
            if (piece.content) acc += piece.content;
            if (piece.progress) {
              if (!accProgress || accProgress === STREAM_CONNECT_PLACEHOLDER) {
                accProgress = piece.progress;
              } else {
                accProgress = `${accProgress}\n${piece.progress}`;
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
            if (piece.taskWorkspaceId) linkAITaskWorkspace(piece.taskWorkspaceId);
            if (piece.heartbeat !== undefined) streamPulse += 1;
            patchMessagesForScope(scopeId, (prev) => {
              const copy = [...prev];
              const last = copy[copy.length - 1];
              if (last?.role === "assistant") {
                copy[copy.length - 1] = {
                  role: "assistant",
                  content: acc,
                  progressText: accProgress,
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
            if (taskWorkspaceId) linkAITaskWorkspace(taskWorkspaceId);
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
      } finally {
        bumpWorkspaceMirror();
        setStreamOwnerScopeId(null);
        setBusy(false);
      }
    },
    [
      model,
      sessionId,
      toast,
      aiWebSearch,
      aiWorkspaceSearch,
      taskWorkspaceMode,
      currentWorkspaceId,
      patchMessagesForScope,
      bumpWorkspaceMirror,
      linkAITaskWorkspace,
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
      toast("正在聆听中，请说完或稍候再试", "info");
      return;
    }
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
      setInput(lastDisplay);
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
      setVoiceListening(false);
      if (!endedWithError && lastDisplay.trim()) {
        toast("语音识别完成", "ok");
      }
    };

    try {
      speechListeningRef.current = true;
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
  const cardGlass =
    "rounded-card border border-warmBorder bg-cream dark:border-night-border dark:bg-night";
  return (
    <div ref={rootRef} className="mx-auto flex w-full max-w-[1400px] flex-col gap-6 xl:flex-row xl:items-start">
      <div
        className={`relative flex min-h-[min(72vh,calc(100vh-9rem))] min-w-0 flex-1 flex-col overflow-visible ${panelShell} p-4 md:p-6`}
        onDragEnter={handleDragEnter}
        onDragLeave={handleDragLeave}
        onDragOver={handleDragOver}
        onDrop={onDrop}
      >
        {dragOver && (
          <div
            className="pointer-events-none absolute inset-0 z-20 flex flex-col items-center justify-end rounded-panel border-2 border-dashed border-charcoal/35 bg-charcoal/[0.04] pb-[5.5rem] pt-8 dark:border-onDark/25 dark:bg-onDark/[0.06]"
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
            <UnifloMascot className="mx-auto h-44 w-44 md:h-52 md:w-52" />
            <h1 className="font-display mt-8 text-balance text-4xl font-normal tracking-display text-charcoal dark:text-onDark md:text-6xl md:tracking-hero">
              How can I help you today?
            </h1>
            <p className="mt-4 max-w-lg text-pretty text-lg font-normal leading-relaxed text-caption dark:text-onDark/75">
              上传文件、直接提问，或将文档拖进对话区——我会协助检索与整理。
            </p>
          </div>
        ) : (
          <div className="mb-6 flex items-center gap-3 rounded-card border border-warmBorder bg-cream px-4 py-3 dark:border-night-border dark:bg-night">
            <UnifloMascot animate={false} className="h-12 w-12 shrink-0" />
            <p className="text-sm font-normal text-caption dark:text-onDark/75">继续与 Uniflo 对话</p>
          </div>
        )}

        {!showHero && workspaceJumpBanner ? (
          <div
            className="mb-5 flex flex-col gap-3 rounded-card border border-brand/45 bg-brand/[0.07] px-4 py-3 dark:border-brand/40 dark:bg-brand/[0.11] sm:flex-row sm:items-center sm:justify-between"
            role="status"
          >
            <div className="min-w-0 flex-1">
              <p className="text-sm font-medium text-charcoal dark:text-onDark">
                本对话已关联任务工作区；可在工作台查看运行与上下文（其它对话亦可单独绑定同一工作台）
              </p>
              <p className="mt-1 text-xs text-caption dark:text-onDark/70">
                ID：
                <code className="ml-1 break-all font-mono text-[11px] text-charcoal dark:text-onDark">
                  {workspaceJumpBanner.id}
                </code>
              </p>
            </div>
            <div className="flex shrink-0 flex-wrap items-center gap-2">
              <Link
                to={`/workspace?ws=${encodeURIComponent(workspaceJumpBanner.id)}`}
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
                    <UnifloMascot animate={false} className="h-10 w-10 shrink-0" />
                    <span className="text-[11px] font-semibold uppercase tracking-wide text-caption dark:text-onDark/65">
                      Uniflo
                    </span>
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
                {msg.role === "assistant" && (msg.progressText || msg.thinkingText || msg.streamRawText) && (
                  <div className="space-y-2 border-t border-warmBorder pt-3 dark:border-night-border">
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
                      i === messages.length - 1 ? (
                        <details
                          className="group rounded-btn border border-warmBorder bg-cream dark:border-night-border dark:bg-night"
                          open={
                            rawStreamOpenOverride !== null
                              ? rawStreamOpenOverride
                              : !!(streamUiHere && msg.streamRawText)
                          }
                          onToggle={(e) => setRawStreamOpenOverride(e.currentTarget.open)}
                        >
                          <summary className="cursor-pointer select-none px-2 py-1.5 text-[11px] font-normal text-caption hover:text-charcoal dark:text-onDark/65 dark:hover:text-onDark">
                            API 原始流（SSE <code className="text-[10px]">data:</code> 帧）
                          </summary>
                          <pre className="max-h-64 overflow-auto whitespace-pre-wrap break-all px-2 pb-2 font-mono text-[10px] leading-snug text-caption dark:text-onDark/55">
                            {msg.streamRawText}
                          </pre>
                        </details>
                      ) : (
                        <details className="group rounded-btn border border-warmBorder bg-cream dark:border-night-border dark:bg-night">
                          <summary className="cursor-pointer select-none px-2 py-1.5 text-[11px] font-normal text-caption hover:text-charcoal dark:text-onDark/65 dark:hover:text-onDark">
                            API 原始流（SSE <code className="text-[10px]">data:</code> 帧）
                          </summary>
                          <pre className="max-h-64 overflow-auto whitespace-pre-wrap break-all px-2 pb-2 font-mono text-[10px] leading-snug text-caption dark:text-onDark/55">
                            {msg.streamRawText}
                          </pre>
                        </details>
                      )
                    ) : null}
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
                : "border border-charcoal/35 bg-transparent text-caption hover:bg-surfaceSoft dark:border-onDark/35 dark:text-onDark/70 dark:hover:bg-onDark/[0.06]",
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
                : "border border-charcoal/35 bg-transparent text-caption hover:bg-surfaceSoft dark:border-onDark/35 dark:text-onDark/70 dark:hover:bg-onDark/[0.06]",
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
                : "border border-charcoal/35 bg-transparent text-caption hover:bg-surfaceSoft dark:border-onDark/35 dark:text-onDark/70 dark:hover:bg-onDark/[0.06]",
            ].join(" ")}
            onClick={() => setTaskWorkspaceMode(!taskWorkspaceMode)}
            aria-pressed={taskWorkspaceMode}
            title={
              taskWorkspaceMode
                ? "已开启：本对话每轮将创建或复用独立任务工作区（适合复杂、多步任务）"
                : "已关闭：仅在系统判断为复杂任务时自动建任务工作区"
            }
          >
            任务工作区模式
          </button>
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
            <svg
              xmlns="http://www.w3.org/2000/svg"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth={2}
              strokeLinecap="round"
              strokeLinejoin="round"
              className="h-5 w-5"
              aria-hidden
            >
              <path d="M21.44 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48" />
            </svg>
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
                e.preventDefault();
                void sendText(input);
              }
            }}
            disabled={busy}
          />
          <button
            type="button"
            className={`shrink-0 rounded-xl p-1.5 transition ${
              voiceListening
                ? "bg-brand text-white shadow-sm shadow-brand/25"
                : "rounded-full border border-transparent bg-cream text-caption hover:bg-charcoal/[0.04] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/35 dark:bg-night dark:text-onDark/70 dark:hover:bg-onDark/[0.06]"
            }`}
            onClick={onMic}
            title="语音输入"
          >
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 28 20" fill="none" className="h-5 w-[22px]">
              <rect x="0.5" y="0.5" width="27" height="19" rx="6.5" stroke="currentColor" strokeWidth={1.2} />
              <rect x="7.5" y="5.5" width="4" height="9" rx="2" fill="currentColor" opacity={voiceListening ? 1 : 0.35}>
                {voiceListening && <animate attributeName="height" values="9;4;9" dur="0.8s" repeatCount="indefinite" />}
                {voiceListening && <animate attributeName="y" values="5.5;8;5.5" dur="0.8s" repeatCount="indefinite" />}
              </rect>
              <rect x="12.5" y="3.5" width="4" height="13" rx="2" fill="currentColor" opacity={voiceListening ? 1 : 0.55}>
                {voiceListening && <animate attributeName="height" values="13;6;13" dur="0.8s" repeatCount="indefinite" begin="0.15s" />}
                {voiceListening && <animate attributeName="y" values="3.5;7;3.5" dur="0.8s" repeatCount="indefinite" begin="0.15s" />}
              </rect>
              <rect x="17.5" y="5.5" width="4" height="9" rx="2" fill="currentColor" opacity={voiceListening ? 1 : 0.35}>
                {voiceListening && <animate attributeName="height" values="9;4;9" dur="0.8s" repeatCount="indefinite" begin="0.3s" />}
                {voiceListening && <animate attributeName="y" values="5.5;8;5.5" dur="0.8s" repeatCount="indefinite" begin="0.3s" />}
              </rect>
            </svg>
          </button>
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

      <aside className="flex w-full shrink-0 flex-col gap-3 xl:w-[272px] xl:max-h-[calc(100vh-8rem)] xl:overflow-y-auto">
        <div className={`${cardGlass} p-4`}>
          <p className="mb-3 text-xs font-semibold uppercase tracking-wide text-caption dark:text-onDark/65">
            快捷入口
          </p>
          <div className="flex flex-col gap-2">
            <Link
              to="/workspace"
              className="flex items-center justify-between rounded-card border border-warmBorder bg-cream px-3 py-2.5 text-sm font-normal text-charcoal transition hover:bg-surfaceSoft dark:border-night-border dark:bg-night dark:text-onDark hover-panel-night"
            >
              <span>工作区</span>
              <span aria-hidden className="text-caption dark:text-onDark/55">
                →
              </span>
            </Link>
            <Link
              to="/search"
              className="flex items-center justify-between rounded-card border border-warmBorder bg-cream px-3 py-2.5 text-sm font-normal text-charcoal transition hover:bg-surfaceSoft dark:border-night-border dark:bg-night dark:text-onDark hover-panel-night"
            >
              <span>智能搜索</span>
              <span aria-hidden className="text-caption dark:text-onDark/55">
                →
              </span>
            </Link>
            <Link
              to="/summarize"
              className="flex items-center justify-between rounded-card border border-warmBorder bg-cream px-3 py-2.5 text-sm font-normal text-charcoal transition hover:bg-surfaceSoft dark:border-night-border dark:bg-night dark:text-onDark hover-panel-night"
            >
              <span>摘要</span>
              <span aria-hidden className="text-caption dark:text-onDark/55">
                →
              </span>
            </Link>
            <Link
              to="/settings"
              className="flex items-center justify-between rounded-card border border-warmBorder bg-cream px-3 py-2.5 text-sm font-normal text-charcoal transition hover:bg-surfaceSoft dark:border-night-border dark:bg-night dark:text-onDark hover-panel-night"
            >
              <span>设置</span>
              <span aria-hidden className="text-caption dark:text-onDark/55">
                →
              </span>
            </Link>
          </div>
        </div>


        <div className={`${cardGlass} p-4`}>
          <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-caption dark:text-onDark/65">
            界面语言
          </p>
          <p className="mb-3 text-[11px] leading-relaxed text-caption dark:text-onDark/65">
            多语言切换将在设置与 i18n 就绪后启用。
          </p>
          <Link
            to="/settings"
            className="inline-flex w-full items-center justify-center rounded-btn border border-charcoal/35 bg-transparent px-3 py-2 text-xs font-medium text-charcoal underline-offset-2 transition hover:bg-surfaceSoft hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/35 dark:border-onDark/35 dark:text-onDark"
          >
            前往设置
          </Link>
        </div>

        <div className={`${cardGlass} p-4`}>
          <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-caption dark:text-onDark/65">
            项目与工作区
          </p>
          <p className="mb-3 text-[11px] leading-relaxed text-caption dark:text-onDark/65">
            在工作区管理多个上下文与文件。
          </p>
          <Link
            to="/workspace"
            className="btn-brand flex w-full justify-center py-2.5 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/35"
          >
            打开工作区
          </Link>
        </div>
      </aside>
    </div>
  );
}
