import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import {
  chatCompletionNonStream,
  chatCompletionStream,
  fetchModelId,
  renderMarkdownToHtml,
} from "@/lib/api";
import { useChatHistory } from "@/hooks/useChatHistory";
import { useVoiceInput } from "@/hooks/useVoiceInput";
import { useAppState } from "@/context/AppState";
import { useChatSession } from "@/context/ChatSessionContext";
import {
  ensureVoiceCorrectionsLoaded,
  formatVoiceCorrectionRecordedToast,
  recordVoiceCorrectionPair,
  runVoiceComposerPipeline,
} from "@/lib/voiceCorrectionMemory";
import { getTaskWorkspaceBinding } from "@/lib/sessionTaskWorkspace";
import { isImeComposingKeyEvent } from "@/lib/keyboardIme";
import {
  githubIssueAssistantLine,
  subscribeGithubIssueWatchEvents,
} from "@/lib/githubIssueAlerts";
import { BrandLogoAnimated, BrandLogoStatic } from "@/components/BrandLogo";
import { UniFloIconClose, UniFloIconTrash } from "@/components/UniFloIcons";

const STREAM_CONNECT_PLACEHOLDER = "Connecting to server...";
const SCROLL_STICKY_BOTTOM_PX = 96;

function isExecutionPlanProgress(text: string): boolean {
  const t = text.trim();
  if (!t) return false;
  if (/^(Request accepted|Validating session|Ready|Session busy|Queued|Tool finished|Calling tool|Failed|Queue timeout)/i.test(t)) {
    return false;
  }
  return true;
}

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
  background: rgba(36,54,143,0.08);
  color: #24368f;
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
  border-left: 3px solid #24368f;
  background: rgba(36,54,143,0.04);
  border-radius: 0 6px 6px 0;
  color: #555;
}
.ws-md blockquote p { margin: 0.25em 0; }
.ws-md table { width:100%; border-collapse:collapse; margin:0.5em 0; font-size:0.85em; }
.ws-md th,.ws-md td { border:1px solid rgba(0,0,0,0.09); padding:4px 8px; text-align:left; }
.ws-md th { background:rgba(0,0,0,0.03); font-weight:600; }
.ws-md hr { border:none; border-top:1px solid rgba(0,0,0,0.08); margin:0.7em 0; }
.ws-md a { color:#24368f; text-decoration:none; }
.ws-md a:hover { text-decoration:underline; }
.dark .ws-md code { background:rgba(141,103,217,0.14); color:#ead7ad; }
.dark .ws-md pre { background:#1a1918; }
.dark .ws-md blockquote { background:rgba(141,103,217,0.08); color:#bbb; border-left-color:#8d67d9; }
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
  const { voiceInput, memorySwitches } = useAppState();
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
  /** Latest turn only: `null` = default expand while streaming. */
  const [rawStreamOpenOverride, setRawStreamOpenOverride] = useState<boolean | null>(null);

  const voicePrefixRef = useRef("");
  voicePrefixRef.current = input;
  const voiceAsrBaselineRef = useRef<string | null>(null);
  const pipelineFinalRef = useRef<string | null>(null);

  useEffect(() => {
    if (!open) return;
    void ensureVoiceCorrectionsLoaded();
  }, [open]);

  const { listening, startListening } = useVoiceInput({
    onTranscript: (text) => setInput(text),
    prefixSourceRef: voicePrefixRef,
    enabled: voiceInput,
    toast,
    onRecognitionComplete: ({ combinedText, hadTranscript }) => {
      if (!hadTranscript || !combinedText.trim()) {
        voiceAsrBaselineRef.current = null;
        pipelineFinalRef.current = null;
        return;
      }
      const trimmed = combinedText.trim();
      voiceAsrBaselineRef.current = trimmed;
      pipelineFinalRef.current = trimmed;
      if (!memorySwitches.voiceCorrections || !model) return;
      void runVoiceComposerPipeline({
        asrCombined: trimmed,
        model,
        memoryEnabled: memorySwitches.voiceCorrections,
        setInput,
      }).then(({ pipelineFinal }) => {
        pipelineFinalRef.current = pipelineFinal;
      });
    },
  });

  const { messages, reset, patchMessagesForScope } = useChatHistory(chatHistoryScope, [
    {
      role: "assistant",
      content: `I am your workspace assistant.\n\nI can read files, edit code, run commands, or answer questions about this workspace.`,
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
      const asr = voiceAsrBaselineRef.current?.trim() ?? "";
      if (asr && memorySwitches.voiceCorrections) {
        const pf = (pipelineFinalRef.current?.trim() || asr).trim();
        if (t !== pf) {
          try {
            await recordVoiceCorrectionPair(asr, t);
            toast(formatVoiceCorrectionRecordedToast(asr, t), "ok");
          } catch (e) {
            const msg = e instanceof Error ? e.message : String(e);
            toast(`Failed to persist voice-correction memory: ${msg}`, "err");
          }
        }
      }
      voiceAsrBaselineRef.current = null;
      pipelineFinalRef.current = null;
      const scopeId = chatHistoryScope;
      const wid = workspaceId;
      stickToBottomRef.current = true;
      setProgressOpenOverride(null);
      setRawStreamOpenOverride(null);
      setBusy(true);
      setStreamOwnerScopeId(scopeId);
      setInput("");
      try {
        const searchOpts = { workspaceId: wid, recordRunsInWorkspace: true };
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
            { role: "user", content: t },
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
        );
        for await (const piece of chatCompletionStream(model, t, undefined, searchOpts)) {
          if (piece.content) acc += piece.content;
          if (piece.progress) {
            if (isExecutionPlanProgress(piece.progress)) {
              accPlan = accPlan ? `${accPlan}\n${piece.progress}` : piece.progress;
            } else {
              accProgress =
                accProgress === STREAM_CONNECT_PLACEHOLDER ? piece.progress : `${accProgress}\n${piece.progress}`;
            }
          }
          if (piece.thinking) accThinking += piece.thinking;
          if (piece.rawPayload) {
            accRaw = accRaw ? `${accRaw}\n\n----\n\n${piece.rawPayload}` : piece.rawPayload;
            if (accRaw.length > RAW_CAP) accRaw = accRaw.slice(-RAW_CAP);
          }
          if (piece.finishReason != null && piece.finishReason !== "") {
            const fr = `\n[finish_reason: ${piece.finishReason}]`;
            accRaw = accRaw ? accRaw + fr : fr.trim();
            if (accRaw.length > RAW_CAP) accRaw = accRaw.slice(-RAW_CAP);
          }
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
          const { content: reply, html } = await chatCompletionNonStream(model, t, undefined, {
            fancyHtml: true,
            ...searchOpts,
          });
          const replyText = reply?.trim() ? reply : "(empty response)";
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
            copy[copy.length - 1] = { role: "assistant", content: `Request failed: ${msg}` };
            return copy;
          }
          return [...copy, { role: "assistant", content: `Request failed: ${msg}` }];
        });
      } finally {
        setStreamOwnerScopeId(null);
        setBusy(false);
      }
    },
    [model, workspaceId, chatHistoryScope, memorySwitches.voiceCorrections, patchMessagesForScope, toast],
  );

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key !== "Enter" || e.shiftKey) return;
    if (isImeComposingKeyEvent(e)) return;
    e.preventDefault();
    void sendText(input);
  };

  if (!open) return null;

  return (
    <>
      <style>{MD_STYLES}</style>
      <div
        className="fixed right-4 bottom-20 z-50 flex w-[440px] max-w-[calc(100vw-2rem)] flex-col overflow-hidden rounded-2xl border border-brand/40 bg-cream shadow-2xl dark:border-goldNight-muted/50 dark:bg-night-elevated"
        style={{ height: "min(640px, calc(100vh - 8rem))" }}
      >
        <header className="flex shrink-0 items-center justify-between border-b border-surface-border bg-gradient-to-r from-brand/5 to-transparent px-4 py-2.5 dark:from-brand/10">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center overflow-hidden rounded-lg bg-brand/10">
              <BrandLogoStatic size={26} className="h-[26px] w-[26px]" />
            </div>
            <div>
              <span className="block text-[13px] font-semibold leading-tight text-ink dark:text-onDark">Workspace Assistant</span>
              {!model ? (
                <span className="text-[11px] leading-tight text-danger">Disconnected</span>
              ) : (
                <span className="text-[11px] leading-tight text-ink-muted">Bound · Can read/write files and run commands</span>
              )}
            </div>
          </div>
          <div className="flex items-center gap-0.5">
            <button type="button" className="rounded-md p-1.5 text-ink-muted transition hover:bg-surface-card hover:text-ink dark:text-onDark/60 dark:hover:bg-night-soft dark:hover:text-onDark" onClick={() => reset()} title="Clear chat">
              <UniFloIconTrash className="h-3.5 w-3.5" />
            </button>
            <button type="button" className="rounded-md p-1.5 text-ink-muted transition hover:bg-surface-card hover:text-ink dark:text-onDark/60 dark:hover:bg-night-soft dark:hover:text-onDark" onClick={onClose} title="Close">
              <UniFloIconClose className="h-3.5 w-3.5" />
            </button>
          </div>
        </header>

        <div ref={chatScrollRef} className="min-h-0 flex-1 overflow-y-auto px-4 py-3">
          <div className="flex flex-col gap-3.5">
            {messages.map((msg, i) => (
              <div key={i} className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}>
                <div className={`max-w-[90%] ${msg.role === "user"
                  ? "rounded-2xl rounded-br-md bg-brand px-3.5 py-2.5"
                  : "rounded-2xl rounded-bl-md border border-brand/25 bg-cream px-3.5 py-2.5 shadow-sm dark:border-goldNight-muted/40 dark:bg-night-soft"
                }`}>
                  {msg.role === "assistant" && (msg.progressText || msg.executionPlanText || msg.thinkingText || msg.streamRawText) && (
                    <div className="mb-2.5 space-y-2 border-b border-surface-border/60 pb-2.5 dark:border-night-border/50">
                      {msg.executionPlanText ? (
                        <details open={i === messages.length - 1}>
                          <summary className="cursor-pointer select-none text-[11px] font-medium text-ink-muted hover:text-ink dark:text-onDark/60 dark:hover:text-onDark">Execution plan</summary>
                          <pre className="mt-1.5 max-h-28 overflow-auto whitespace-pre-wrap break-all rounded-lg bg-surface-card px-2.5 py-2 font-mono text-[11px] leading-relaxed text-ink-muted dark:bg-night-soft dark:text-onDark/65">{msg.executionPlanText}</pre>
                        </details>
                      ) : null}
                      {msg.progressText ? (
                        <details
                          open={
                            i === messages.length - 1
                              ? progressOpenOverride !== null
                                ? progressOpenOverride
                                : true
                              : false
                          }
                          onToggle={(e) => {
                            if (i === messages.length - 1) setProgressOpenOverride(e.currentTarget.open);
                          }}
                        >
                          <summary className="cursor-pointer select-none text-[11px] font-medium text-ink-muted hover:text-ink dark:text-onDark/60 dark:hover:text-onDark">Execution progress</summary>
                          <pre className="mt-1.5 max-h-28 overflow-auto whitespace-pre-wrap break-all rounded-lg bg-surface-card px-2.5 py-2 font-mono text-[11px] leading-relaxed text-ink-muted dark:bg-night-soft dark:text-onDark/65">
                            {msg.progressText}
                            {streamUiHere && i === messages.length - 1 && <span key={`p-${msg.streamPulse ?? 0}`} className="ml-0.5 inline-block h-3 w-0.5 animate-pulse bg-brand align-middle" />}
                          </pre>
                        </details>
                      ) : null}
                      {msg.thinkingText ? (
                        <details open={i === messages.length - 1}>
                          <summary className="cursor-pointer select-none text-[11px] font-medium text-ink-muted hover:text-ink dark:text-onDark/60 dark:hover:text-onDark">Reasoning</summary>
                          <pre className="mt-1.5 max-h-36 overflow-auto whitespace-pre-wrap break-all rounded-lg bg-surface-card px-2.5 py-2 font-mono text-[11px] leading-relaxed text-ink-muted dark:bg-night-soft dark:text-onDark/65">{msg.thinkingText}</pre>
                        </details>
                      ) : null}
                      {msg.streamRawText ? (
                        <details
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
                          <summary className="cursor-pointer select-none text-[11px] font-medium text-ink-muted hover:text-ink dark:text-onDark/60 dark:hover:text-onDark">Call logs</summary>
                          <pre className="mt-1.5 max-h-48 overflow-auto whitespace-pre-wrap break-all rounded-lg bg-surface-card px-2.5 py-2 font-mono text-[10px] leading-snug text-ink-muted dark:bg-night-soft dark:text-onDark/60">{msg.streamRawText}</pre>
                        </details>
                      ) : null}
                    </div>
                  )}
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

                </div>
              </div>
            ))}
            <div ref={bottomRef} />
          </div>
        </div>

        <footer className="shrink-0 border-t border-brand/25 bg-cream p-3 dark:border-goldNight-muted/40 dark:bg-night-elevated">
          <div className="flex items-end gap-2 rounded-xl border border-surface-border bg-surface-card px-3.5 py-2.5 transition focus-within:border-brand/50 focus-within:bg-cream dark:border-night-border dark:bg-night-soft dark:focus-within:bg-night dark:focus-within:border-brand/40">
            <textarea value={input} onChange={(e) => setInput(e.target.value)} onKeyDown={handleKeyDown}
              placeholder={busy ? "Processing..." : listening ? "Listening..." : "Type instructions..."}
              disabled={busy} rows={1}
              className="min-h-[34px] max-h-20 min-w-0 flex-1 resize-none bg-transparent text-[13px] text-ink outline-none placeholder:text-ink-muted/60 dark:text-onDark dark:placeholder:text-onDark/35"
              style={{ caretColor: "#24368f" }}
            />
            <button type="button"
              className={`shrink-0 rounded-xl p-1.5 transition ${
                listening
                  ? "bg-brand text-white shadow-sm shadow-brand/25"
                  : "text-ink-muted hover:bg-surface-card hover:text-ink dark:text-onDark/60 dark:hover:bg-night-soft dark:hover:text-onDark"
              }`}
              disabled={busy}
              onClick={() => startListening()}
              title={listening ? "Listening..." : "Voice input"}
            >
              {listening ? (
                <BrandLogoAnimated tone="onBrand" size={22} className="h-5 w-5 shrink-0" />
              ) : (
                <BrandLogoStatic size={22} className="h-5 w-5 shrink-0 opacity-[0.92]" />
              )}
            </button>
            <button type="button"
              className="shrink-0 rounded-lg bg-brand px-3.5 py-2 text-[13px] font-semibold text-white transition hover:bg-brand/90 active:scale-95 disabled:opacity-35"
              disabled={busy || !input.trim()}
              onClick={() => void sendText(input)}
            >Send</button>
          </div>
        </footer>
      </div>
    </>
  );
}
