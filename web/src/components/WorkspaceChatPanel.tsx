import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import {
  chatCompletionNonStream,
  chatCompletionStream,
  fetchModelId,
  renderMarkdownToHtml,
} from "@/lib/api";
import { useChatHistory } from "@/hooks/useChatHistory";
import { useVoiceInput } from "@/hooks/useVoiceInput";
import { useChatSession } from "@/context/ChatSessionContext";
import { getTaskWorkspaceBinding } from "@/lib/sessionTaskWorkspace";
import {
  githubIssueAssistantLine,
  subscribeGithubIssueWatchEvents,
} from "@/lib/githubIssueAlerts";

const STREAM_CONNECT_PLACEHOLDER = "正在连接服务器…";
const SCROLL_STICKY_BOTTOM_PX = 96;

const MD_STYLES = `
.ws-md { line-height: 1.7; font-size: 0.875rem; word-wrap: break-word; overflow-wrap: break-word; }
.ws-md p { margin: 0.4em 0; }
.ws-md p:first-child { margin-top: 0; }
.ws-md p:last-child { margin-bottom: 0; }
.ws-md ul, .ws-md ol { margin: 0.5em 0; padding-left: 1.4em; }
.ws-md li { margin: 0.2em 0; }
.ws-md li > p { margin: 0.2em 0; }
.ws-md ul { list-style-type: disc; }
.ws-md ol { list-style-type: decimal; }
.ws-md h1,.ws-md h2,.ws-md h3,.ws-md h4 { font-weight: 700; margin: 0.7em 0 0.35em; line-height: 1.3; }
.ws-md h1 { font-size: 1.15em; }
.ws-md h2 { font-size: 1.05em; border-bottom: 1px solid rgba(0,0,0,0.07); padding-bottom: 0.25em; }
.ws-md h3 { font-size: 0.98em; }
.ws-md strong { font-weight: 700; }
.ws-md em { font-style: italic; }
.ws-md code {
  font-family: ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,monospace;
  font-size: 0.8em;
  background: rgba(204,120,92,0.08);
  color: #b05a38;
  padding: 0.15em 0.35em;
  border-radius: 4px;
}
.ws-md pre {
  margin: 0.5em 0;
  padding: 0.7em 0.9em;
  background: #f5f0ea;
  border-radius: 8px;
  overflow-x: auto;
  font-size: 0.8rem;
  line-height: 1.55;
}
.ws-md pre code {
  background: none;
  color: inherit;
  padding: 0;
  font-size: inherit;
  border-radius: 0;
}
.ws-md blockquote {
  margin: 0.5em 0;
  padding: 0.4em 0.9em;
  border-left: 3px solid #cc785c;
  background: rgba(204,120,92,0.04);
  border-radius: 0 6px 6px 0;
  color: #555;
}
.ws-md blockquote p { margin: 0.25em 0; }
.ws-md table { width:100%; border-collapse:collapse; margin:0.5em 0; font-size:0.85em; }
.ws-md th,.ws-md td { border:1px solid rgba(0,0,0,0.09); padding:4px 8px; text-align:left; }
.ws-md th { background:rgba(0,0,0,0.03); font-weight:600; }
.ws-md hr { border:none; border-top:1px solid rgba(0,0,0,0.08); margin:0.7em 0; }
.ws-md a { color:#cc785c; text-decoration:none; }
.ws-md a:hover { text-decoration:underline; }
.dark .ws-md code { background:rgba(204,120,92,0.14); color:#e8a88a; }
.dark .ws-md pre { background:#1a1918; }
.dark .ws-md blockquote { background:rgba(204,120,92,0.06); color:#bbb; border-left-color:#cc785c; }
.dark .ws-md th,.dark .ws-md td { border-color:rgba(255,255,255,0.08); }
.dark .ws-md th { background:rgba(255,255,255,0.04); }
.dark .ws-md h2 { border-bottom-color:rgba(255,255,255,0.1); }
.dark .ws-md hr { border-top-color:rgba(255,255,255,0.1); }
`;

type Props = {
  workspaceId: string;
  open: boolean;
  onClose: () => void;
  toast: (m: string, t?: "ok" | "err" | "info") => void;
};

export function WorkspaceChatPanel({ workspaceId, open, onClose, toast }: Props) {
  const { sessionId } = useChatSession();
  const [model, setModel] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [streamOwnerScopeId, setStreamOwnerScopeId] = useState<string | null>(null);
  const chatScrollRef = useRef<HTMLDivElement | null>(null);
  const stickToBottomRef = useRef(true);
  const bottomRef = useRef<HTMLDivElement>(null);
  const messagesRef = useRef<ReturnType<typeof useChatHistory>["messages"]>([]);
  const prevBusyRef = useRef(false);
  const chatHistoryScope = `ws-chat:${workspaceId}`;
  /** Latest turn only: `null` = default expand while streaming. */
  const [progressOpenOverride, setProgressOpenOverride] = useState<boolean | null>(null);

  const { listening, startListening } = useVoiceInput({
    onTranscript: (text) => setInput(text),
    toast,
  });

  const { messages, reset, patchMessagesForScope } = useChatHistory(chatHistoryScope, [
    {
      role: "assistant",
      content: `我是工作区助手。\n\n你可以让我读取文件、修改代码、执行命令，或对工作区内容提问。`,
    },
  ]);

  useEffect(() => {
    if (!open) return undefined;
    const unsub = subscribeGithubIssueWatchEvents((events) => {
      const bound = getTaskWorkspaceBinding(sessionId);
      if (bound !== workspaceId || events.length === 0) return;
      for (const ev of events) {
        patchMessagesForScope(chatHistoryScope, (prev) => [
          ...prev,
          { role: "assistant", content: githubIssueAssistantLine(ev) },
        ]);
      }
    });
    return unsub;
  }, [open, workspaceId, sessionId, patchMessagesForScope, chatHistoryScope]);

  messagesRef.current = messages;
  const streamUiHere =
    busy && streamOwnerScopeId !== null && streamOwnerScopeId === chatHistoryScope;

  useEffect(() => {
    fetchModelId().then(setModel).catch(() => setModel(null));
  }, []);

  useLayoutEffect(() => {
    const sc = chatScrollRef.current;
    if (!sc) return;
    const onScroll = () => {
      const gap = sc.scrollHeight - sc.scrollTop - sc.clientHeight;
      stickToBottomRef.current = gap <= SCROLL_STICKY_BOTTOM_PX;
    };
    onScroll();
    sc.addEventListener("scroll", onScroll, { passive: true });
    return () => sc.removeEventListener("scroll", onScroll);
  }, [open]);

  useLayoutEffect(() => {
    if (!stickToBottomRef.current) return;
    bottomRef.current?.scrollIntoView({
      behavior: streamUiHere ? "auto" : "smooth",
    });
  }, [messages, streamUiHere]);

  useEffect(() => {
    const finishedTurn = prevBusyRef.current && !busy;
    prevBusyRef.current = busy;
    if (!finishedTurn || !model) return;
    const msgs = messagesRef.current;
    if (!msgs.some((m) => m.role === "user")) return;
    if (msgs.some((m) => m.role === "assistant" && m.content.trim())) return;
  }, [busy, model]);

  const sendText = useCallback(
    async (text: string) => {
      const t = text.trim();
      if (!t || !model) return;
      const scopeId = chatHistoryScope;
      const baseline = messagesRef.current;
      const wid = workspaceId;
      stickToBottomRef.current = true;
      setProgressOpenOverride(null);
      setBusy(true);
      setStreamOwnerScopeId(scopeId);
      setInput("");
      try {
        const searchOpts = { workspaceId: wid, recordRunsInWorkspace: true };
        let acc = "";
        let accProgress = "";
        let accThinking = "";
        let streamPulse = 0;
        patchMessagesForScope(
          scopeId,
          (prev) => [
            ...prev,
            { role: "user", content: t },
            {
              role: "assistant",
              content: "",
              progressText: STREAM_CONNECT_PLACEHOLDER,
              thinkingText: "",
              streamPulse: 0,
            },
          ],
          baseline,
        );
        for await (const piece of chatCompletionStream(model, t, undefined, searchOpts)) {
          if (piece.content) acc += piece.content;
          if (piece.progress) {
            accProgress =
              accProgress === STREAM_CONNECT_PLACEHOLDER ? piece.progress : `${accProgress}\n${piece.progress}`;
          }
          if (piece.thinking) accThinking += piece.thinking;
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
              copy[copy.length - 1] = { role: "assistant", content: acc, ...(html ? { html } : {}) };
            }
            return copy;
          });
        }
        if (!acc.trim()) {
          const { content: reply, html } = await chatCompletionNonStream(model, t, undefined, {
            fancyHtml: true,
            ...searchOpts,
          });
          const replyText = reply?.trim() ? reply : "（空回复）";
          patchMessagesForScope(scopeId, (prev) => {
            const copy = [...prev];
            const last = copy[copy.length - 1];
            if (last?.role === "assistant") {
              copy[copy.length - 1] = {
                role: "assistant",
                content: replyText,
                ...(html ? { html } : {}),
              };
            }
            return copy;
          });
        }
      } catch (e) {
        const msg = e instanceof Error ? e.message : String(e);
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
        setStreamOwnerScopeId(null);
        setBusy(false);
      }
    },
    [model, workspaceId, chatHistoryScope, patchMessagesForScope, toast],
  );

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void sendText(input); }
  };

  if (!open) return null;

  return (
    <>
      <style>{MD_STYLES}</style>
      <div
        className="fixed right-4 bottom-20 z-50 flex w-[440px] max-w-[calc(100vw-2rem)] flex-col overflow-hidden rounded-2xl border border-surface-border bg-white shadow-2xl dark:border-night-border panel-night"
        style={{ height: "min(640px, calc(100vh - 8rem))" }}
      >
        <header className="flex shrink-0 items-center justify-between border-b border-surface-border bg-gradient-to-r from-brand/5 to-transparent px-4 py-2.5 dark:from-brand/10">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand/10">
              <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" className="h-4 w-4 text-brand">
                <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
              </svg>
            </div>
            <div>
              <span className="block text-[13px] font-semibold leading-tight text-ink dark:text-onDark">工作区助手</span>
              {!model ? (
                <span className="text-[11px] leading-tight text-danger">未连接</span>
              ) : (
                <span className="text-[11px] leading-tight text-ink-muted">绑定中 · 可读写文件与执行命令</span>
              )}
            </div>
          </div>
          <div className="flex items-center gap-0.5">
            <button type="button" className="rounded-md p-1.5 text-ink-muted transition hover:bg-surface-card hover:text-ink dark:text-onDark/60 dark:hover:bg-night-soft dark:hover:text-onDark" onClick={() => reset()} title="清空对话">
              <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" className="h-3.5 w-3.5"><path d="M3 6h18M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2" /></svg>
            </button>
            <button type="button" className="rounded-md p-1.5 text-ink-muted transition hover:bg-surface-card hover:text-ink dark:text-onDark/60 dark:hover:bg-night-soft dark:hover:text-onDark" onClick={onClose} title="关闭">
              <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" className="h-3.5 w-3.5"><line x1="18" y1="6" x2="6" y2="18" /><line x1="6" y1="6" x2="18" y2="18" /></svg>
            </button>
          </div>
        </header>

        <div ref={chatScrollRef} className="min-h-0 flex-1 overflow-y-auto px-4 py-3">
          <div className="flex flex-col gap-3.5">
            {messages.map((msg, i) => (
              <div key={i} className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}>
                <div className={`max-w-[90%] ${msg.role === "user"
                  ? "rounded-2xl rounded-br-md bg-brand px-3.5 py-2.5"
                  : "rounded-2xl rounded-bl-md border border-surface-border/70 bg-white px-3.5 py-2.5 shadow-sm dark:border-night-border dark:bg-night-soft"
                }`}>
                  {msg.role === "assistant" && msg.html ? (
                    <div className="ws-md" dangerouslySetInnerHTML={{ __html: msg.html }} />
                  ) : (
                    <div className={`whitespace-pre-wrap leading-relaxed ${msg.role === "user"
                      ? "text-[13px] text-white"
                      : "text-[13px] text-ink/90 dark:text-onDark/90"
                    }`}>
                      {msg.content}
                      {msg.role === "assistant" && !msg.content?.trim() && streamUiHere && i === messages.length - 1 && (
                        <span className="inline-block h-4 w-0.5 animate-pulse bg-brand/60 ml-0.5 align-middle" />
                      )}
                      {msg.role === "assistant" && streamUiHere && i === messages.length - 1 && !!msg.content?.trim() && (
                        <span key={`c-${msg.streamPulse ?? 0}`} className="ml-0.5 inline-block h-4 w-0.5 animate-pulse bg-brand/60 align-middle" />
                      )}
                    </div>
                  )}

                  {msg.role === "assistant" && (msg.progressText || msg.thinkingText) && (
                    <div className="mt-2.5 space-y-2 border-t border-surface-border/60 pt-2.5 dark:border-night-border/50">
                      {msg.progressText ? (
                        <details
                          open={
                            progressOpenOverride !== null
                              ? progressOpenOverride
                              : !!(streamUiHere && i === messages.length - 1)
                          }
                          onToggle={(e) => setProgressOpenOverride(e.currentTarget.open)}
                        >
                          <summary className="cursor-pointer select-none text-[11px] font-medium text-ink-muted hover:text-ink dark:text-onDark/60 dark:hover:text-onDark">执行进度</summary>
                          <pre className="mt-1.5 max-h-28 overflow-auto whitespace-pre-wrap break-all rounded-lg bg-surface-card px-2.5 py-2 font-mono text-[11px] leading-relaxed text-ink-muted dark:bg-night-soft dark:text-onDark/65">
                            {msg.progressText}
                            {streamUiHere && i === messages.length - 1 && <span key={`p-${msg.streamPulse ?? 0}`} className="ml-0.5 inline-block h-3 w-0.5 animate-pulse bg-brand align-middle" />}
                          </pre>
                        </details>
                      ) : null}
                      {msg.thinkingText ? (
                        <details>
                          <summary className="cursor-pointer select-none text-[11px] font-medium text-ink-muted hover:text-ink dark:text-onDark/60 dark:hover:text-onDark">思考过程</summary>
                          <pre className="mt-1.5 max-h-36 overflow-auto whitespace-pre-wrap break-all rounded-lg bg-surface-card px-2.5 py-2 font-mono text-[11px] leading-relaxed text-ink-muted dark:bg-night-soft dark:text-onDark/65">{msg.thinkingText}</pre>
                        </details>
                      ) : null}
                    </div>
                  )}
                </div>
              </div>
            ))}
            <div ref={bottomRef} />
          </div>
        </div>

        <footer className="shrink-0 border-t border-surface-border bg-white p-3 dark:border-night-border panel-night">
          <div className="flex items-end gap-2 rounded-xl border border-surface-border bg-surface-card px-3.5 py-2.5 transition focus-within:border-brand/50 focus-within:bg-cream dark:border-night-border dark:bg-night-soft dark:focus-within:bg-night dark:focus-within:border-brand/40">
            <textarea value={input} onChange={(e) => setInput(e.target.value)} onKeyDown={handleKeyDown}
              placeholder={busy ? "处理中…" : listening ? "正在聆听…" : "输入指令…"}
              disabled={busy} rows={1}
              className="min-h-[34px] max-h-20 min-w-0 flex-1 resize-none bg-transparent text-[13px] text-ink outline-none placeholder:text-ink-muted/60 dark:text-onDark dark:placeholder:text-onDark/35"
              style={{ caretColor: "#cc785c" }}
            />
            <button type="button"
              className={`shrink-0 rounded-xl p-1.5 transition ${
                listening
                  ? "bg-brand text-white shadow-sm shadow-brand/25"
                  : "text-ink-muted hover:bg-surface-card hover:text-ink dark:text-onDark/60 dark:hover:bg-night-soft dark:hover:text-onDark"
              }`}
              disabled={busy}
              onClick={() => startListening()}
              title={listening ? "正在聆听…" : "语音输入"}
            >
              <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 28 20" fill="none" className="h-5 w-[22px]">
                <rect x="0.5" y="0.5" width="27" height="19" rx="6.5" stroke="currentColor" strokeWidth={1.2} />
                <rect x="7.5" y="5.5" width="4" height="9" rx="2" fill="currentColor" opacity={listening ? 1 : 0.35}>
                  {listening && <animate attributeName="height" values="9;4;9" dur="0.8s" repeatCount="indefinite" />}
                  {listening && <animate attributeName="y" values="5.5;8;5.5" dur="0.8s" repeatCount="indefinite" />}
                </rect>
                <rect x="12.5" y="3.5" width="4" height="13" rx="2" fill="currentColor" opacity={listening ? 1 : 0.55}>
                  {listening && <animate attributeName="height" values="13;6;13" dur="0.8s" repeatCount="indefinite" begin="0.15s" />}
                  {listening && <animate attributeName="y" values="3.5;7;3.5" dur="0.8s" repeatCount="indefinite" begin="0.15s" />}
                </rect>
                <rect x="17.5" y="5.5" width="4" height="9" rx="2" fill="currentColor" opacity={listening ? 1 : 0.35}>
                  {listening && <animate attributeName="height" values="9;4;9" dur="0.8s" repeatCount="indefinite" begin="0.3s" />}
                  {listening && <animate attributeName="y" values="5.5;8;5.5" dur="0.8s" repeatCount="indefinite" begin="0.3s" />}
                </rect>
              </svg>
            </button>
            <button type="button"
              className="shrink-0 rounded-lg bg-brand px-3.5 py-2 text-[13px] font-semibold text-white transition hover:bg-brand/90 active:scale-95 disabled:opacity-35"
              disabled={busy || !input.trim()}
              onClick={() => void sendText(input)}
            >发送</button>
          </div>
        </footer>
      </div>
    </>
  );
}
