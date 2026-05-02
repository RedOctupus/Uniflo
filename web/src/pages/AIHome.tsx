import { useCallback, useEffect, useRef, useState } from "react";
import {
  chatCompletionNonStream,
  chatCompletionStream,
  chatMultipart,
  fetchModelId,
  generateSessionTitle,
} from "@/lib/api";
import { useChatSession } from "@/context/ChatSessionContext";
import { useAppState } from "@/context/AppState";
import { useChatHistory } from "@/hooks/useChatHistory";

const SUGGESTIONS = [
  "列出工作区里的文件",
  "总结一份文档",
  "按类型整理文件",
];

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
  const { sessionId, touchSession } = useChatSession();
  const { proactiveSuggestions, voiceInput } = useAppState();
  const [model, setModel] = useState<string | null>(null);
  const { messages, setMessages } = useChatHistory(sessionId, [
    {
      role: "assistant",
      content:
        "你好，我是 Uniflo。把文件拖到中间区域，或在下方输入自然语言，我会尽力协助检索与整理。",
    },
  ]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const messagesRef = useRef(messages);
  messagesRef.current = messages;
  const prevBusyRef = useRef(false);

  useEffect(() => {
    fetchModelId()
      .then(setModel)
      .catch(() => setModel(null));
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, busy]);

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
      setMessages((m) => [...m, { role: "user", content: userLine }]);
      setBusy(true);
      setInput("");
      try {
        if (files.length > 0) {
          const reply = await chatMultipart(userLine, files, sessionId);
          setMessages((m) => [...m, { role: "assistant", content: reply }]);
        } else {
          let acc = "";
          // Avoid persisting a truly blank bubble (confusing if user navigates away mid-stream).
          setMessages((m) => [...m, { role: "assistant", content: "…" }]);
          for await (const piece of chatCompletionStream(model, userLine, sessionId)) {
            acc += piece;
            setMessages((m) => {
              const copy = [...m];
              const last = copy[copy.length - 1];
              if (last?.role === "assistant") {
                copy[copy.length - 1] = { role: "assistant", content: acc };
              }
              return copy;
            });
          }
          if (!acc.trim()) {
            // Streaming can yield no visible delta.content (e.g. tool-only responses).
            // Fall back to a non-stream request to avoid showing a blank assistant bubble.
            const reply = await chatCompletionNonStream(model, userLine, sessionId);
            setMessages((m) => {
              const copy = [...m];
              copy[copy.length - 1] = {
                role: "assistant",
                content: reply?.trim() ? reply : "（空回复，请检查模型与密钥配置）",
              };
              return copy;
            });
          }
        }
      } catch (e) {
        const msg = e instanceof Error ? e.message : String(e);
        toast(msg, "err");
        // If we already created an assistant bubble for this turn, reuse it.
        setMessages((m) => {
          const copy = [...m];
          const last = copy[copy.length - 1];
          if (last?.role === "assistant") {
            copy[copy.length - 1] = { role: "assistant", content: `请求失败：${msg}` };
            return copy;
          }
          return [...copy, { role: "assistant", content: `请求失败：${msg}` }];
        });
      } finally {
        setBusy(false);
      }
    },
    [model, sessionId, toast],
  );

  const onDrop = async (e: React.DragEvent) => {
    e.preventDefault();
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

  const onMic = () => {
    if (!voiceInput) {
      toast("已在设置中关闭语音输入", "info");
      return;
    }
    const SR = (window as unknown as { webkitSpeechRecognition?: new () => unknown })
      .webkitSpeechRecognition;
    if (!SR) {
      toast("当前浏览器不支持语音识别", "err");
      return;
    }
    const rec = new SR() as unknown as {
      lang: string;
      onresult: ((ev: { results: { 0: { 0: { transcript: string } } } }) => void) | null;
      onerror: (() => void) | null;
      start: () => void;
    };
    rec.lang = "zh-CN";
    rec.onresult = (ev) => {
      const text = ev.results[0]?.[0]?.transcript ?? "";
      setInput(text);
      toast("语音识别完成", "ok");
    };
    rec.onerror = () => toast("语音识别失败", "err");
    rec.start();
    toast("请开始说话…", "info");
  };

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={onDrop}
        className={[
          "flex min-h-[220px] cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed px-6 py-10 text-center transition",
          dragOver ? "border-brand bg-brand/5 shadow-lift" : "border-surface-border bg-surface-card/60",
        ].join(" ")}
      >
        <div className="mb-2 text-3xl text-brand">↑</div>
        <p className="text-lg font-semibold text-ink dark:text-white">将文件拖放到此处</p>
        <p className="mt-1 text-sm text-ink-muted">或在下方输入消息开始对话</p>
        <label className="mt-4">
          <input type="file" multiple className="hidden" onChange={onPickFiles} />
          <span className="cursor-pointer text-sm font-medium text-brand underline">
            或点击选择文件
          </span>
        </label>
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
              <div className="whitespace-pre-wrap">{msg.content}</div>
            </div>
          </div>
        ))}
        <div ref={bottomRef} />
      </div>

      <div className="sticky bottom-0 -mx-1 bg-gradient-to-t from-white via-white to-transparent pb-2 pt-4 dark:from-[#0f1115] dark:via-[#0f1115]">
        <div className="flex items-center gap-2 rounded-full border border-surface-border bg-white px-3 py-2 shadow-card dark:bg-ink">
          <input
            className="min-w-0 flex-1 bg-transparent px-2 text-sm outline-none placeholder:text-ink-muted dark:text-white"
            placeholder="输入消息…"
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
            className="rounded-full p-2 text-ink-muted hover:bg-surface-card hover:text-brand"
            onClick={onMic}
            title="语音输入"
          >
            🎤
          </button>
          <button
            type="button"
            className="btn-brand !py-2 !px-4"
            disabled={busy}
            onClick={() => void sendText(input)}
            title="发送"
          >
            {busy ? "…" : "➤"}
          </button>
        </div>
        {!model && (
          <p className="mt-2 text-center text-xs text-ink-muted">
            未检测到模型：请执行{" "}
            <code className="rounded bg-surface-card px-1">uniflo serve</code> 并确认{" "}
            <code className="rounded bg-surface-card px-1">~/.uniflo/config.json</code>{" "}
            中已配置 LLM。
          </p>
        )}
      </div>
    </div>
  );
}
