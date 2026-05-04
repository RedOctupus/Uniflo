import { useEffect, useState } from "react";
import { UniFloIconSummarize } from "@/components/UniFloIcons";
import { chatMultipart, fetchModelId } from "@/lib/api";
import { useSessionId } from "@/hooks/useSessionId";

const FORMATS = ["PDF", "Word", "Markdown", "TXT"] as const;
type OutputFmt = (typeof FORMATS)[number];

export function Summarize({ toast }: { toast: (m: string, t?: "ok" | "err" | "info") => void }) {
  const sessionId = useSessionId();
  const [fmt, setFmt] = useState<OutputFmt>("PDF");
  const [busy, setBusy] = useState(false);
  const [lastSummary, setLastSummary] = useState<string | null>(null);
  const [modelOk, setModelOk] = useState<boolean | null>(null);

  useEffect(() => {
    fetchModelId()
      .then(() => setModelOk(true))
      .catch(() => setModelOk(false));
  }, []);

  const onFiles = async (files: FileList | null) => {
    if (!files?.length) return;
    setBusy(true);
    try {
      const msg = `请总结附件，期望输出格式：${fmt}（以后端模型与工具能力为准）`;
      const { content: text } = await chatMultipart(msg, [...files], sessionId);
      setLastSummary(text?.trim() ? text : "（空回复）");
      toast("处理完成", "ok");
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-ink dark:text-onDark">音视频摘要</h1>
          <p className="mt-1 text-sm text-ink-muted">
            通过{" "}
            <code className="rounded-xs bg-surfaceSoft px-1 font-mono text-[0.8125rem] text-ink dark:bg-night-soft dark:text-onDark">
              POST /v1/chat/completions
            </code>{" "}
            （multipart）上传文件，由后端 Agent 处理。
          </p>
        </div>
      </div>

      {modelOk === false && (
        <p className="rounded-xl border border-danger/30 bg-danger/5 px-4 py-2 text-sm text-danger">
          未连接 API。请先运行 uniflo serve。
        </p>
      )}

      <label className="flex min-h-[200px] cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-surface-border bg-surface-card px-6 py-12 text-center hover:border-brand/50 dark:border-night-border dark:bg-night-soft dark:hover:border-brand/45">
        <input
          type="file"
          accept="audio/*,video/*,.mp3,.wav,.mp4,.mov,.m4a"
          multiple
          className="hidden"
          disabled={busy}
          onChange={(e) => void onFiles(e.target.files)}
        />
        <UniFloIconSummarize className="mx-auto h-14 w-14" />
        <p className="mt-3 font-semibold text-ink dark:text-onDark">拖放音视频到此处，或点击上传</p>
        <p className="mt-1 text-xs text-ink-muted">支持 MP3、WAV、MP4、MOV、M4A</p>
      </label>

      <section>
        <h2 className="mb-2 text-sm font-semibold text-ink dark:text-onDark">期望输出格式</h2>
        <div className="flex flex-wrap gap-2">
          {FORMATS.map((f) => (
            <button
              key={f}
              type="button"
              onClick={() => setFmt(f)}
              className={
                fmt === f
                  ? "rounded-full bg-brand px-4 py-2 text-xs font-semibold text-white"
                  : "rounded-full border border-surface-border bg-white px-4 py-2 text-xs font-medium text-ink-muted hover:border-brand/40 dark:border-night-border dark:bg-night-soft"
              }
            >
              {f}
            </button>
          ))}
        </div>
      </section>

      <section>
        <h2 className="mb-3 text-lg font-semibold text-ink dark:text-onDark">最近一次摘要</h2>
        {lastSummary ? (
          <div className="max-h-[360px] overflow-y-auto rounded-xl border border-surface-border bg-white p-4 text-left text-sm text-ink shadow-sm panel-night dark:text-onDark">
            <div className="whitespace-pre-wrap">{lastSummary}</div>
          </div>
        ) : (
          <p className="rounded-xl border border-dashed border-surface-border bg-surface-card px-4 py-8 text-center text-sm text-ink-muted dark:border-night-border dark:bg-night-soft">
            上传并成功调用后端后，摘要将显示在此处。
          </p>
        )}
      </section>
    </div>
  );
}
