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

export function Summarize({
  toast,
  embedded = false,
}: {
  toast: (m: string, t?: "ok" | "err" | "info") => void;
  embedded?: boolean;
}) {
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
      toast("Please select or drop audio/video files (e.g. WAV, MP3, MP4).", "info");
      return;
    }
    if (files.length < raw.length) {
      toast(`Ignored ${raw.length - files.length} non-media file(s).`, "info");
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
      const msg = `Please summarize the attachments. Preferred output format: ${fmt} (subject to backend model/tool capabilities).`;
      const { content: text } = await chatMultipart(msg, files, sessionId, {
        signal: ac.signal,
        onMultipartProgress,
        skipClientMarkdownRender: true,
      });
      setLastSummary(text?.trim() ? text : "(empty response)");
      toast("Processing completed", "ok");
    } catch (e) {
      if (e instanceof DOMException && e.name === "AbortError") {
        toast("Cancelled", "info");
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
    <div className={embedded ? "space-y-5" : "typeless-page space-y-5"}>
      {!embedded ? (
        <header className="typeless-shell flex flex-wrap items-end justify-between gap-3 px-5 py-5 md:px-7">
          <div>
            <h1 className="typeless-heading mt-2 text-[34px] md:text-[42px]">UniFlo Insights</h1>
          </div>
        </header>
      ) : (
        <div>
          <p className="text-sm font-semibold text-ink dark:text-white">Summarize</p>
          <p className="mt-1 text-sm text-ink-muted">
            Upload audio or video for transcript-backed summaries. Selected File Hub files can also be summarized from the selection basket.
          </p>
        </div>
      )}

      {modelOk === false && (
        <p className="rounded-xl border border-danger/30 bg-danger/5 px-4 py-2 text-sm text-danger">
          API is not connected. Please run `uniflo serve` first.
        </p>
      )}

      <section className="typeless-panel p-5 md:p-6">
        <p className="typeless-heading text-lg">Upload and Transcription Notes</p>
        <p className="typeless-muted mt-2 text-sm leading-6">
          This page uploads files via multipart to the machine running <code className="text-ink">uniflo serve</code>, storing them in the process-readable
          <strong className="text-ink dark:text-onDark"> media cache directory </strong>
          (typically <code className="text-ink">~/.uniflo/media/api/</code>).
          <strong className="text-ink dark:text-onDark">You do not need</strong> to copy the same WAV file into the "AI Default Workspace".
        </p>
        <p className="typeless-muted mt-2 text-sm leading-6">
          Whether the model can "hear" content depends on successful server-side <strong className="text-ink dark:text-onDark">speech transcription</strong>.
          By default it uses <strong className="text-ink dark:text-onDark">OpenAI Whisper</strong> (requires <code className="text-ink">OPENAI_API_KEY</code>);
          alternatively set <code className="text-ink">UNIFLO_TRANSCRIPTION_PROVIDER=groq</code> with <code className="text-ink">GROQ_API_KEY</code>.
          If transcription fails, the model only sees placeholders and may <strong className="text-ink dark:text-onDark">misanswer</strong> that files should be moved into the workspace.
          Trust the transcription status shown below on this page.
        </p>
      </section>

      {txFlags && !txFlags.any_backend_configured ? (
        <div className="rounded-xl border border-danger/35 bg-danger/5 px-4 py-3 text-sm text-danger">
          <p className="font-semibold">No key detected for the current transcription mode</p>
          <p className="mt-2 leading-relaxed">
            Configure the key in the <strong className="font-semibold">environment where `uniflo serve` runs</strong> (project root{" "}
            <code className="rounded bg-white/80 px-1 dark:bg-ink">.env</code>) and <strong>restart</strong> <code className="rounded bg-white/80 px-1 dark:bg-ink">uniflo serve</code>:
          </p>
          <ul className="mt-2 list-disc space-y-1 pl-5 leading-relaxed">
            {txFlags.effective_provider === "groq" ? (
              <li>
                <code>GROQ_API_KEY</code> (with <code>UNIFLO_TRANSCRIPTION_PROVIDER=groq</code> or <code>config.json</code> setting{" "}
                <code>channels.transcriptionProvider</code> to <code>groq</code>)
              </li>
            ) : (
              <>
                <li>
                  Default: <code>OPENAI_API_KEY</code> (Whisper; optionally set <code>channels.transcriptionProvider</code> in <code>config.json</code> to{" "}
                  <code>openai</code>)
                </li>
                <li>
                  Or: set <code>UNIFLO_TRANSCRIPTION_PROVIDER=groq</code> and configure <code>GROQ_API_KEY</code>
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
          aria-label="Select audio/video files"
        >
          Select Files
        </button>
        <span className="typeless-muted text-xs">Multi-select supported; you can also drag files into the area below.</span>
        {busy && (
          <button type="button" onClick={cancelJob} className="typeless-tab text-xs font-medium text-danger">
            Cancel
          </button>
        )}
      </div>

      {busy && (
        <section className="typeless-panel mx-5 p-5 md:mx-7" aria-live="polite" aria-busy="true">
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="text-sm font-semibold text-ink dark:text-onDark">
                {jobPhase === "upload" ? "Uploading to server..." : "Upload complete, backend is analyzing (may take a few minutes)..."}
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
              ? `Uploaded ${formatBytes(uploadLoaded)} / ${formatBytes(uploadTotal)}`
              : jobPhase === "upload"
                ? "Sending data (some browsers do not report exact percentages)..."
                : "Model and toolchain are running. Please keep this page open."}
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
            toast("No files detected", "info");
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
            Processing, please wait...
          </span>
        )}
        <span className="flex h-14 w-14 items-center justify-center rounded-full bg-[#2436bd] text-2xl text-white shadow-[0_14px_30px_rgba(36,54,143,0.18)]">
          ▶
        </span>
        <p className="mt-4 text-base font-semibold text-ink dark:text-onDark">Drop audio/video files here, or click to upload</p>
        <p className="typeless-muted mt-1 text-xs">Supports MP3, WAV, MP4, MOV, M4A, WebM, and more</p>
      </label>

      <section className="typeless-panel p-5 md:p-6">
        <h2 className="typeless-heading text-[28px]">Preferred Output Format</h2>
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
        <h2 className="typeless-heading text-[28px]">Latest Summary</h2>
        {lastSummary ? (
          <div className="typeless-panel-soft mt-3 max-h-[360px] overflow-y-auto p-4 text-left text-sm text-ink dark:text-onDark">
            <div className="whitespace-pre-wrap">{lastSummary}</div>
          </div>
        ) : (
          <p className="typeless-panel-soft typeless-muted mt-3 border-dashed px-4 py-8 text-center text-sm">
            The summary will appear here after upload and successful backend processing.
          </p>
        )}
      </section>
    </div>
  );
}
