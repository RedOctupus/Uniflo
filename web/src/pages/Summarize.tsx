import { useEffect, useState } from "react";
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

      <label className="typeless-shell flex min-h-[240px] cursor-pointer flex-col items-center justify-center border-dashed px-6 py-12 text-center transition hover:border-[#24368f]/50">
        <input
          type="file"
          accept="audio/*,video/*,.mp3,.wav,.mp4,.mov,.m4a"
          multiple
          className="hidden"
          disabled={busy}
          onChange={(e) => void onFiles(e.target.files)}
        />
        <span className="flex h-14 w-14 items-center justify-center rounded-full bg-[#2436bd] text-2xl text-white shadow-[0_14px_30px_rgba(36,54,143,0.18)]">▶</span>
        <p className="mt-4 text-base font-semibold text-ink dark:text-onDark">拖放音视频到此处，或点击上传</p>
        <p className="typeless-muted mt-1 text-xs">支持 MP3、WAV、MP4、MOV、M4A</p>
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
