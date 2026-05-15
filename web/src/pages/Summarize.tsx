import { useEffect, useRef, useState } from "react";
import {
  chatMultipart,
  fetchModelId,
  fetchRuntimeStatus,
  type ChatMultipartProgressEvent,
  type RuntimeTranscriptionFlags,
} from "@/lib/api";
import { useSessionId } from "@/hooks/useSessionId";

const FORMATS = ["PDF", "Word", "Markdown", "TXT"] as const;
type OutputFmt = (typeof FORMATS)[number];

const ACCEPT_INPUT = "audio/*,video/*,.mp3,.wav,.mp4,.mov,.m4a,.webm,.flac,.aac,.ogg";

function isAllowedMediaFile(f: File): boolean {
  const t = (f.type || "").toLowerCase();
  if (t.startsWith("audio/") || t.startsWith("video/")) return true;
  return /\.(mp3|wav|m4a|flac|aac|ogg|mp4|mov|webm|mkv)$/i.test(f.name);
}

function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / (1024 * 1024)).toFixed(1)} MB`;
}

type JobPhase = "idle" | "upload" | "processing";

export function Summarize({ toast }: { toast: (m: string, t?: "ok" | "err" | "info") => void }) {
  const sessionId = useSessionId();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const abortRef = useRef<AbortController | null>(null);
  const [fmt, setFmt] = useState<OutputFmt>("PDF");
  const [busy, setBusy] = useState(false);
  const [jobPhase, setJobPhase] = useState<JobPhase>("idle");
  const [uploadLoaded, setUploadLoaded] = useState(0);
  const [uploadTotal, setUploadTotal] = useState(0);
  const [uploadLenKnown, setUploadLenKnown] = useState(false);
  const [jobFileHint, setJobFileHint] = useState("");
  const [dragOver, setDragOver] = useState(false);
  const [lastSummary, setLastSummary] = useState<string | null>(null);
  const [modelOk, setModelOk] = useState<boolean | null>(null);
  const [txFlags, setTxFlags] = useState<RuntimeTranscriptionFlags | null>(null);

  useEffect(() => {
    fetchModelId()
      .then(() => setModelOk(true))
      .catch(() => setModelOk(false));
    void fetchRuntimeStatus().then((s) => {
      setTxFlags(s?.transcription ?? null);
    });
  }, []);

  const processFiles = async (list: FileList | File[] | null) => {
    if (!list || (Array.isArray(list) ? list.length === 0 : list.length === 0)) return;
    const raw = Array.from(list as ArrayLike<File>);
    const files = raw.filter(isAllowedMediaFile);
    if (!files.length) {
      toast("请选择或拖入音视频文件（如 WAV、MP3、MP4）", "info");
      return;
    }
    if (files.length < raw.length) {
      toast(`已忽略 ${raw.length - files.length} 个非音视频文件`, "info");
    }
    abortRef.current?.abort();
    const ac = new AbortController();
    abortRef.current = ac;
    const names = files.map((f) => f.name).join("、");
    setJobFileHint(names.length > 120 ? `${names.slice(0, 120)}…` : names);
    setUploadLoaded(0);
    setUploadTotal(0);
    setUploadLenKnown(false);
    setJobPhase("upload");
    setBusy(true);
    const onMultipartProgress = (ev: ChatMultipartProgressEvent) => {
      if (ev.kind === "upload") {
        setJobPhase("upload");
        setUploadLoaded(ev.loaded);
        setUploadTotal(ev.lengthComputable ? ev.total : 0);
        setUploadLenKnown(ev.lengthComputable);
      } else {
        setJobPhase("processing");
      }
    };
    try {
      const msg = `请总结附件，期望输出格式：${fmt}（以后端模型与工具能力为准）`;
      const { content: text } = await chatMultipart(msg, files, sessionId, {
        signal: ac.signal,
        onMultipartProgress,
        skipClientMarkdownRender: true,
      });
      setLastSummary(text?.trim() ? text : "（空回复）");
      toast("处理完成", "ok");
    } catch (e) {
      if (e instanceof DOMException && e.name === "AbortError") {
        toast("已取消", "info");
      } else {
        toast(e instanceof Error ? e.message : String(e), "err");
      }
    } finally {
      setBusy(false);
      setJobPhase("idle");
      abortRef.current = null;
    }
  };

  const cancelJob = () => {
    abortRef.current?.abort();
  };

  const preventBrowserDefaultDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
  };

  return (
    <div className="typeless-page space-y-5">
      <header className="typeless-shell flex flex-wrap items-end justify-between gap-3 px-5 py-5 md:px-7">
        <div>
          <p className="typeless-kicker">Insights</p>
          <h1 className="typeless-heading mt-2 text-[34px] md:text-[42px]">音视频摘要</h1>
          <p className="typeless-muted mt-2 max-w-2xl text-sm leading-6">
            通过 <code className="text-ink">POST /v1/chat/completions</code>（multipart）上传文件，由后端 Agent
            处理。
          </p>
        </div>
      </header>

      {modelOk === false && (
        <p className="rounded-xl border border-danger/30 bg-danger/5 px-4 py-2 text-sm text-danger">
          未连接 API。请先运行 uniflo serve。
        </p>
      )}

      <section className="typeless-panel p-5 md:p-6">
        <p className="typeless-heading text-lg">上传与转写说明</p>
        <p className="typeless-muted mt-2 text-sm leading-6">
          本页通过 multipart 把文件传到运行 <code className="text-ink">uniflo serve</code> 的机器上，保存在该进程可读的
          <strong className="text-ink dark:text-onDark"> 媒体缓存目录 </strong>
          （一般为 <code className="text-ink">~/.uniflo/media/api/</code>），
          <strong className="text-ink dark:text-onDark">不需要</strong>您再把同名 WAV 复制进「AI 默认工作区」。
        </p>
        <p className="typeless-muted mt-2 text-sm leading-6">
          大模型能否「听到」内容，取决于服务端是否成功做<strong className="text-ink dark:text-onDark">语音转写</strong>。默认使用
          <strong className="text-ink dark:text-onDark"> OpenAI Whisper </strong>（需 <code className="text-ink">OPENAI_API_KEY</code>）；也可设{" "}
          <code className="text-ink">UNIFLO_TRANSCRIPTION_PROVIDER=groq</code> 并配置 <code className="text-ink">GROQ_API_KEY</code>。若转写失败，模型只看到占位说明，容易
          <strong className="text-ink dark:text-onDark">误答</strong>成「请把文件放到工作区」——请以本页下方转写状态为准。
        </p>
      </section>

      {txFlags && !txFlags.any_backend_configured ? (
        <div className="rounded-xl border border-danger/35 bg-danger/5 px-4 py-3 text-sm text-danger">
          <p className="font-semibold">未检测到当前转写模式所需的密钥</p>
          <p className="mt-2 leading-relaxed">
            请在<strong className="font-semibold">运行 uniflo serve 的环境</strong>（根目录{" "}
            <code className="rounded bg-white/80 px-1 dark:bg-ink">.env</code>）中配置后<strong>重启</strong> <code className="rounded bg-white/80 px-1 dark:bg-ink">uniflo serve</code>：
          </p>
          <ul className="mt-2 list-disc space-y-1 pl-5 leading-relaxed">
            {txFlags.effective_provider === "groq" ? (
              <li>
                <code>GROQ_API_KEY</code>（并已设 <code>UNIFLO_TRANSCRIPTION_PROVIDER=groq</code> 或 <code>config.json</code> 中{" "}
                <code>channels.transcriptionProvider</code> 为 <code>groq</code>）
              </li>
            ) : (
              <>
                <li>
                  默认：<code>OPENAI_API_KEY</code>（Whisper；可选在 <code>config.json</code> 将 <code>channels.transcriptionProvider</code> 设为{" "}
                  <code>openai</code>）
                </li>
                <li>
                  或：<code>UNIFLO_TRANSCRIPTION_PROVIDER=groq</code> 且配置 <code>GROQ_API_KEY</code>
                </li>
              </>
            )}
          </ul>
        </div>
      ) : null}

      <div className="typeless-shell flex flex-wrap items-center gap-2 px-5 py-2 md:px-7">
        <button
          type="button"
          disabled={busy}
          onClick={() => fileInputRef.current?.click()}
          className="typeless-tab px-4 py-2 text-xs font-semibold disabled:opacity-50"
          aria-label="选择音视频文件"
        >
          选择文件
        </button>
        <span className="typeless-muted text-xs">支持多选；也可拖放到下方区域</span>
        {busy && (
          <button type="button" onClick={cancelJob} className="typeless-tab text-xs font-medium text-danger">
            取消
          </button>
        )}
      </div>

      {busy && (
        <section className="typeless-panel mx-5 p-5 md:mx-7" aria-live="polite" aria-busy="true">
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="text-sm font-semibold text-ink dark:text-onDark">
                {jobPhase === "upload" ? "正在上传到服务器…" : "上传完成，后端正在分析（可能需数分钟）…"}
              </p>
              <p className="typeless-muted mt-1 text-xs">{jobFileHint}</p>
            </div>
            <div
              className="mt-0.5 h-8 w-8 shrink-0 animate-spin rounded-full border-2 border-[#2436bd] border-t-transparent dark:border-onDark"
              aria-hidden
            />
          </div>
          <div className="mt-3 h-2 w-full overflow-hidden rounded-full bg-white/80 dark:bg-ink/40">
            {jobPhase === "upload" && uploadLenKnown && uploadTotal > 0 ? (
              <div
                className="h-full rounded-full bg-[#2436bd] transition-[width] duration-150"
                style={{ width: `${Math.min(100, Math.round((100 * uploadLoaded) / uploadTotal))}%` }}
              />
            ) : (
              <div className="h-full w-1/3 animate-pulse rounded-full bg-[#2436bd]/70 motion-reduce:animate-none" />
            )}
          </div>
          <p className="typeless-muted mt-2 text-xs">
            {jobPhase === "upload" && uploadLenKnown && uploadTotal > 0
              ? `已上传 ${formatBytes(uploadLoaded)} / ${formatBytes(uploadTotal)}`
              : jobPhase === "upload"
                ? "正在发送数据（部分浏览器不显示具体百分比）…"
                : "模型与工具链运行中，请勿关闭页面。"}
          </p>
        </section>
      )}

      <label
        className={`typeless-shell relative flex min-h-[240px] cursor-pointer flex-col items-center justify-center border-dashed px-6 py-12 text-center transition hover:border-[#24368f]/50 ${
          busy ? "cursor-wait opacity-70" : ""
        } ${dragOver ? "border-[#24368f]/60 bg-[#24368f]/[0.04]" : ""}`}
        onDragEnter={preventBrowserDefaultDrop}
        onDragOver={(e) => {
          preventBrowserDefaultDrop(e);
          if (!busy) setDragOver(true);
        }}
        onDragLeave={(e) => {
          preventBrowserDefaultDrop(e);
          setDragOver(false);
        }}
        onDrop={(e) => {
          preventBrowserDefaultDrop(e);
          setDragOver(false);
          if (busy) return;
          const dt = e.dataTransfer;
          if (!dt?.files?.length) {
            toast("未识别到文件", "info");
            return;
          }
          void processFiles(dt.files);
        }}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept={ACCEPT_INPUT}
          multiple
          className="sr-only"
          tabIndex={-1}
          disabled={busy}
          onChange={(e) => {
            void processFiles(e.target.files);
            e.target.value = "";
          }}
        />
        {busy && (
          <span className="absolute inset-x-6 top-6 rounded-lg bg-white/90 px-2 py-1 text-center text-xs font-medium text-[#2436bd] shadow-sm dark:bg-ink/90 dark:text-onDark">
            处理中，请稍候…
          </span>
        )}
        <span className="flex h-14 w-14 items-center justify-center rounded-full bg-[#2436bd] text-2xl text-white shadow-[0_14px_30px_rgba(36,54,143,0.18)]">
          ▶
        </span>
        <p className="mt-4 text-base font-semibold text-ink dark:text-onDark">拖放音视频到此处，或点击上传</p>
        <p className="typeless-muted mt-1 text-xs">支持 MP3、WAV、MP4、MOV、M4A、WebM 等</p>
      </label>

      <section className="typeless-panel p-5 md:p-6">
        <h2 className="typeless-heading text-[28px]">期望输出格式</h2>
        <div className="mt-3 flex flex-wrap gap-2">
          {FORMATS.map((f) => (
            <button
              key={f}
              type="button"
              onClick={() => setFmt(f)}
              className={
                fmt === f
                  ? "typeless-tab-active px-4 py-2 text-xs font-semibold"
                  : "typeless-tab px-4 py-2 text-xs font-medium"
              }
            >
              {f}
            </button>
          ))}
        </div>
      </section>

      <section className="typeless-panel p-5 md:p-6">
        <h2 className="typeless-heading text-[28px]">最近一次摘要</h2>
        {lastSummary ? (
          <div className="typeless-panel-soft mt-3 max-h-[360px] overflow-y-auto p-4 text-left text-sm text-ink dark:text-onDark">
            <div className="whitespace-pre-wrap">{lastSummary}</div>
          </div>
        ) : (
          <p className="typeless-panel-soft typeless-muted mt-3 border-dashed px-4 py-8 text-center text-sm">
            上传并成功调用后端后，摘要将显示在此处。
          </p>
        )}
      </section>
    </div>
  );
}
