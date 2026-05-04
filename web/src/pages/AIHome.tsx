import { useCallback, useEffect, useRef, useState } from "react";
import {
  chatMultipart,
  fetchChatSession,
  fetchModelId,
  generateSessionTitle,
} from "@/lib/api";
import { useChatSession } from "@/context/ChatSessionContext";
import { useChatStream } from "@/context/ChatStreamContext";
import { useAppState } from "@/context/AppState";
import { type ChatBubble, useChatHistory } from "@/hooks/useChatHistory";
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

/** 首包未到前占位，避免在「处理进度」空白时长期只显示「等待服务器响应」 */
const STREAM_CONNECT_PLACEHOLDER = "正在连接服务器…";
const STORAGE_ROOT_ID_KEY = "uniflo.storageRootId";

function selectedStorageRootId(): string {
  try {
    const value = window.localStorage.getItem(STORAGE_ROOT_ID_KEY);
    return value && value.trim() ? value.trim() : "workspace";
  } catch {
    return "workspace";
  }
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

function bubblesFromServerMessages(messages: { role: "user" | "assistant"; content: string; html?: string }[]): ChatBubble[] {
  const out: ChatBubble[] = [];
  for (const msg of messages) {
    if ((msg.role === "user" || msg.role === "assistant") && typeof msg.content === "string") {
      if (msg.role === "assistant" && !msg.content.trim()) continue;
      out.push({
        role: msg.role,
        content: msg.content,
        ...(msg.html ? { html: msg.html } : {}),
        status: msg.role === "assistant" ? "completed" : undefined,
        source: "server",
      });
    }
  }
  return out;
}

function mergeAssistantDraft(base: ChatBubble[], draft: string, status: ChatBubble["status"]): ChatBubble[] {
  const next = [...base];
  const draftBubble: ChatBubble = {
    role: "assistant",
    content: draft,
    status,
    source: "server",
  };
  const last = next[next.length - 1];
  if (last?.role === "assistant") {
    next[next.length - 1] = { ...last, ...draftBubble };
    return next;
  }
  next.push(draftBubble);
  return next;
}

export function AIHome({ toast }: { toast: (m: string, t?: "ok" | "err" | "info") => void }) {
  const { sessionId, touchSession } = useChatSession();
  const { getStream, startStream, cancelStream } = useChatStream();
  const {
    proactiveSuggestions,
    voiceInput,
    aiWebSearch,
    setAiWebSearch,
    aiWorkspaceSearch,
    setAiWorkspaceSearch,
  } = useAppState();
  const [model, setModel] = useState<string | null>(null);
  const { messages, setMessages } = useChatHistory(sessionId, [
    {
      role: "assistant",
      content:
        "你好，我是 Uniflo。点击输入框旁的回形针上传文件，或直接输入消息；也可以把文件拖进对话区域。我会协助检索与整理。",
    },
  ]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [serverResumeStatus, setServerResumeStatus] = useState<"idle" | "streaming" | "interrupted" | "cancelled">(
    "idle",
  );
  const [dragOver, setDragOver] = useState(false);
  /** 处理拖入子元素时 dragleave 误触发 */
  const dragDepthRef = useRef(0);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const messagesRef = useRef(messages);
  messagesRef.current = messages;
  const prevBusyRef = useRef(false);
  /** Avoid `InvalidStateError: recognition has already started` on double tap. */
  const speechListeningRef = useRef(false);

  useEffect(() => {
    fetchModelId()
      .then(setModel)
      .catch(() => setModel(null));
  }, []);

  const activeStream = getStream(sessionId);
  const streamBusy = activeStream?.status === "streaming";
  const effectiveBusy = busy || streamBusy || serverResumeStatus === "streaming";

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, effectiveBusy]);

  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | null = null;

    const loadSnapshot = async () => {
      if (activeStream?.status === "streaming") return;
      try {
        const snapshot = await fetchChatSession(sessionId);
        if (cancelled) return;
        setServerResumeStatus(snapshot.status);
        let next = bubblesFromServerMessages(snapshot.messages);
        const draft = snapshot.metadata.runtime_checkpoint?.assistant_message?.content;
        if (draft && snapshot.status !== "idle") {
          next = mergeAssistantDraft(next, draft, snapshot.status === "cancelled" ? "cancelled" : "streaming");
        } else if (snapshot.metadata.pending_user_turn && snapshot.status !== "idle") {
          next = mergeAssistantDraft(next, "", snapshot.status === "cancelled" ? "cancelled" : "interrupted");
        }
        if (next.length > 0) {
          setMessages(next);
          const firstUser = next.find((m) => m.role === "user")?.content?.trim();
          if (firstUser) touchSession(sessionId, firstUser);
        }
        if (snapshot.status === "streaming") {
          timer = setTimeout(loadSnapshot, 1500);
        }
      } catch {
        setServerResumeStatus("idle");
      }
    };

    void loadSnapshot();
    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
  }, [activeStream?.status, sessionId, setMessages, touchSession]);

  useEffect(() => {
    if (!activeStream) return;
    setServerResumeStatus(activeStream.status === "streaming" ? "streaming" : "idle");
    setMessages((m) => {
      const copy = [...m];
      const last = copy[copy.length - 1];
      const status =
        activeStream.status === "streaming"
          ? "streaming"
          : activeStream.status === "completed"
            ? "completed"
            : activeStream.status;
      const bubble: ChatBubble = {
        role: "assistant",
        content:
          activeStream.status === "failed" && !activeStream.content
            ? `请求失败：${activeStream.error || "未知错误"}`
            : activeStream.content,
        ...(activeStream.html ? { html: activeStream.html } : {}),
        progressText: activeStream.progressText,
        thinkingText: activeStream.thinkingText,
        streamRawText: activeStream.streamRawText,
        streamPulse: activeStream.streamPulse,
        status,
        source: "local",
      };
      if (last?.role === "assistant") {
        copy[copy.length - 1] = bubble;
        return copy;
      }
      return [...copy, bubble];
    });
  }, [activeStream, setMessages]);

  /** 无可用模型时：用首条用户消息作临时标题 */
  useEffect(() => {
    if (model) return;
    if (!messages.some((m) => m.role === "user")) {
      return;
    }
    const first = messages.find((m) => m.role === "user")?.content?.trim() ?? "";
    touchSession(sessionId, first || "新对话");
  }, [model, messages, sessionId, touchSession]);

  /** 每轮助手回复结束后，用模型根据摘录生成列表标题 */
  useEffect(() => {
    const finishedTurn = prevBusyRef.current && !effectiveBusy;
    prevBusyRef.current = effectiveBusy;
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
  }, [effectiveBusy, model, sessionId, touchSession]);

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
      setMessages((m) => [...m, { role: "user", content: userLine, source: "local" }]);
      touchSession(sessionId, userLine);
      setBusy(true);
      setInput("");
      try {
        const searchOpts = {
          enableWebSearch: aiWebSearch,
          enableWorkspaceSearch: aiWorkspaceSearch,
          workspaceRootId: selectedStorageRootId(),
        };
        if (files.length > 0) {
          const { content: reply, html } = await chatMultipart(userLine, files, sessionId, searchOpts);
          setMessages((m) => [
            ...m,
            {
              role: "assistant",
              content: reply,
              ...(html ? { html } : {}),
              status: "completed",
              source: "local",
            },
          ]);
        } else {
          setMessages((m) => [
            ...m,
            {
              role: "assistant",
              content: "",
              progressText: STREAM_CONNECT_PLACEHOLDER,
              thinkingText: "",
              streamPulse: 0,
              streamRawText: "",
              status: "streaming",
              source: "local",
            },
          ]);
          startStream({ model, userText: userLine, sessionId, search: searchOpts });
        }
      } catch (e) {
        const msg = formatSendError(e);
        toast(msg, "err");
        // If we already created an assistant bubble for this turn, reuse it.
        setMessages((m) => {
          const copy = [...m];
          const last = copy[copy.length - 1];
          if (last?.role === "assistant") {
            copy[copy.length - 1] = { role: "assistant", content: `请求失败：${msg}`, status: "failed", source: "local" };
            return copy;
          }
          return [...copy, { role: "assistant", content: `请求失败：${msg}`, status: "failed", source: "local" }];
        });
      } finally {
        setBusy(false);
      }
    },
    [model, sessionId, toast, aiWebSearch, aiWorkspaceSearch, setMessages, startStream, touchSession],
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
      if (!endedWithError && lastDisplay.trim()) {
        toast("语音识别完成", "ok");
      }
    };

    try {
      speechListeningRef.current = true;
      rec.start();
      toast(`请开始说话…（${VOICE_SILENCE_MS / 1000} 秒无声音将自动结束）`, "info");
    } catch {
      speechListeningRef.current = false;
      clearSilenceTimer();
      toast("无法启动语音识别，请稍后重试。", "err");
    }
  };

  return (
    <div
      className="relative mx-auto flex min-h-[min(70vh,calc(100vh-10rem))] w-full max-w-3xl flex-col"
      onDragEnter={handleDragEnter}
      onDragLeave={handleDragLeave}
      onDragOver={handleDragOver}
      onDrop={onDrop}
    >
      {dragOver && (
        <div
          className="pointer-events-none absolute inset-0 z-20 flex flex-col items-center justify-end rounded-2xl border-2 border-dashed border-brand bg-brand/10 pb-[5.5rem] pt-8 backdrop-blur-[1px] dark:bg-brand/15"
          aria-hidden
        >
          <div className="mb-3 text-4xl text-brand">↑</div>
          <p className="text-center text-lg font-semibold text-ink dark:text-white">将文件拖放到此处</p>
          <p className="mt-1 text-center text-sm text-ink-muted">或在下方输入消息开始对话</p>
        </div>
      )}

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
                    ? "max-w-[85%] rounded-2xl rounded-br-md bg-brand px-4 py-3 text-sm text-white shadow-md"
                    : "max-w-[85%] rounded-2xl rounded-bl-md border border-brand/20 bg-white px-4 py-3 text-sm text-ink shadow-sm dark:bg-ink dark:text-slate-100"
                }
              >
                {msg.role === "assistant" && (
                  <div className="mb-2 flex items-center gap-1 text-xs font-semibold text-brand">
                    ◆ Uniflo
                  </div>
                )}
                {msg.role === "assistant" && msg.html ? (
                  <div
                    className="uniflo-md-root mb-3 max-w-full overflow-x-auto text-left [&_a]:break-all"
                    dangerouslySetInnerHTML={{ __html: msg.html }}
                  />
                ) : (
                  <div className="mb-3 min-h-[1.35rem] whitespace-pre-wrap text-ink dark:text-slate-100">
                    {msg.content}
                    {msg.role === "assistant" &&
                      !msg.content?.trim() &&
                      effectiveBusy &&
                      i === messages.length - 1 && (
                        <span className="text-ink-muted">{STREAM_CONNECT_PLACEHOLDER}</span>
                      )}
                    {msg.role === "assistant" &&
                      effectiveBusy &&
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
                  <div className="space-y-2 border-t border-brand/15 pt-3">
                    {msg.progressText ? (
                      <div>
                        <div className="mb-1 text-[11px] font-medium uppercase tracking-wide text-ink-muted">
                          处理进度
                        </div>
                        <div className="max-h-36 overflow-y-auto whitespace-pre-wrap rounded-lg bg-brand/5 px-2 py-1.5 font-mono text-[12px] text-ink dark:text-slate-200">
                          {msg.progressText}
                          {effectiveBusy && i === messages.length - 1 && (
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
                        <div className="mb-1 text-[11px] font-medium uppercase tracking-wide text-ink-muted">
                          思考过程
                        </div>
                        <div className="max-h-48 overflow-y-auto whitespace-pre-wrap rounded-lg bg-slate-50 px-2 py-1.5 font-mono text-[12px] leading-relaxed text-slate-700 dark:bg-slate-900/60 dark:text-slate-200">
                          {msg.thinkingText}
                          {effectiveBusy && i === messages.length - 1 && (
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
                        className="group rounded-lg border border-brand/20 bg-surface-card/50 dark:bg-white/5"
                        open={effectiveBusy && i === messages.length - 1}
                      >
                        <summary className="cursor-pointer select-none px-2 py-1.5 text-[11px] font-medium text-ink-muted hover:text-brand">
                          API 原始流（SSE <code className="text-[10px]">data:</code> 帧）
                        </summary>
                        <pre className="max-h-64 overflow-auto whitespace-pre-wrap break-all px-2 pb-2 font-mono text-[10px] leading-snug text-slate-600 dark:text-slate-400">
                          {msg.streamRawText}
                        </pre>
                      </details>
                    ) : null}
                  </div>
                )}
              </div>
            </div>
          ))}
          <div ref={bottomRef} />
        </div>

        {proactiveSuggestions && (
          <div className="flex flex-wrap gap-2">
            <span className="w-full text-xs font-medium text-ink-muted">AI 建议</span>
            {SUGGESTIONS.map((s) => (
              <button
                key={s}
                type="button"
                className="rounded-full border border-brand/30 bg-brand/5 px-3 py-1.5 text-xs font-medium text-brand hover:bg-brand/10"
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

      <div className="sticky bottom-0 z-10 -mx-1 bg-gradient-to-t from-white via-white to-transparent pb-2 pt-4 dark:from-[#0f1115] dark:via-[#0f1115]">
        <div className="mb-2 flex flex-wrap items-center gap-2 px-1">
          <span className="text-xs font-medium text-ink-muted">本对话</span>
          <button
            type="button"
            className={[
              "rounded-full border px-3 py-1 text-xs font-medium transition",
              aiWebSearch
                ? "border-brand/40 bg-brand/10 text-brand"
                : "border-surface-border bg-surface-card/80 text-ink-muted",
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
              "rounded-full border px-3 py-1 text-xs font-medium transition",
              aiWorkspaceSearch
                ? "border-brand/40 bg-brand/10 text-brand"
                : "border-surface-border bg-surface-card/80 text-ink-muted",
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
        </div>
        <div
          className={[
            "flex items-end gap-1 rounded-2xl border bg-white px-2 py-2 shadow-card transition dark:bg-ink",
            dragOver
              ? "border-brand ring-2 ring-brand/30 dark:ring-brand/40"
              : "border-surface-border",
          ].join(" ")}
        >
          <button
            type="button"
            className="shrink-0 rounded-xl p-2.5 text-ink-muted transition hover:bg-surface-card hover:text-brand dark:hover:bg-white/10"
            onClick={() => fileInputRef.current?.click()}
            disabled={effectiveBusy}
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
            className="min-w-0 flex-1 bg-transparent px-1 py-2 text-sm outline-none placeholder:text-ink-muted dark:text-white"
            placeholder="输入消息…"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                void sendText(input);
              }
            }}
            disabled={effectiveBusy}
          />
          <button
            type="button"
            className="shrink-0 rounded-xl p-2.5 text-ink-muted hover:bg-surface-card hover:text-brand dark:hover:bg-white/10"
            onClick={onMic}
            title="语音输入"
          >
            🎤
          </button>
          <button
            type="button"
            className="btn-brand shrink-0 !rounded-xl !py-2.5 !px-5"
            disabled={busy}
            onClick={() => {
              if (streamBusy || serverResumeStatus === "streaming") {
                void cancelStream(sessionId).catch((e) => toast(formatSendError(e), "err"));
                return;
              }
              void sendText(input);
            }}
            title="发送"
          >
            {streamBusy || serverResumeStatus === "streaming" ? "停止" : busy ? "…" : "发送"}
          </button>
        </div>
        {!model && (
          <p className="mt-2 text-center text-xs text-ink-muted">
            未检测到模型：请在本机执行{" "}
            <code className="rounded bg-surface-card px-1">uniflo serve</code> 并确认{" "}
            <code className="rounded bg-surface-card px-1">~/.uniflo/config.json</code>{" "}
            已配置 LLM；开发时另开终端运行{" "}
            <code className="rounded bg-surface-card px-1">npm run dev</code>。
          </p>
        )}
      </div>
    </div>
  );
}
