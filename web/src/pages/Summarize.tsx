import { useState } from "react";
import { chatMultipart } from "@/lib/api";
import { useSessionId } from "@/hooks/useSessionId";

const FORMATS = ["PDF", "Word", "Markdown", "TXT"] as const;

const HISTORY = [
  {
    name: "Project Weekly Notes.pdf",
    src: "Meeting audio · 32min → Notes",
    when: "2h ago",
    status: "Done",
  },
  {
    name: "Lecture Summary.md",
    src: "Lecture video · 1h12m → Notes",
    when: "Yesterday",
    status: "Done",
  },
];

export function Summarize({ toast }: { toast: (m: string, t?: "ok" | "err" | "info") => void }) {
  const sessionId = useSessionId();
  const [fmt, setFmt] = useState<(typeof FORMATS)[number]>("PDF");
  const [busy, setBusy] = useState(false);

  const onFiles = async (files: FileList | null) => {
    if (!files?.length) return;
    setBusy(true);
    try {
      const msg = `请总结附件，期望输出格式：${fmt}（前端演示文案，实际格式以后端为准）`;
      const text = await chatMultipart(msg, [...files], sessionId);
      toast("处理完成", "ok");
      console.info(text.slice(0, 500));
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
          <h1 className="text-2xl font-bold text-ink dark:text-white">Voice/Video Summary</h1>
          <p className="mt-1 text-sm text-ink-muted">
            Meeting audio → PDF notes. Lecture video → Study notes.
          </p>
        </div>
      </div>

      <label className="flex min-h-[200px] cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-surface-border bg-surface-card/60 px-6 py-12 text-center hover:border-brand/50">
        <input
          type="file"
          accept="audio/*,video/*,.mp3,.wav,.mp4,.mov,.m4a"
          multiple
          className="hidden"
          disabled={busy}
          onChange={(e) => void onFiles(e.target.files)}
        />
        <span className="text-4xl text-brand">▶</span>
        <p className="mt-3 font-semibold text-ink dark:text-white">
          Drop audio/video here, or click to upload
        </p>
        <p className="mt-1 text-xs text-ink-muted">Supports MP3, WAV, MP4, MOV, M4A</p>
      </label>

      <section>
        <h2 className="mb-2 text-sm font-semibold text-ink dark:text-white">Output Format</h2>
        <div className="flex flex-wrap gap-2">
          {FORMATS.map((f) => (
            <button
              key={f}
              type="button"
              onClick={() => setFmt(f)}
              className={
                fmt === f
                  ? "rounded-full bg-brand px-4 py-2 text-xs font-semibold text-white"
                  : "rounded-full border border-surface-border bg-white px-4 py-2 text-xs font-medium text-ink-muted hover:border-brand/40 dark:bg-ink"
              }
            >
              {f}
            </button>
          ))}
        </div>
      </section>

      <section>
        <h2 className="mb-3 text-lg font-semibold text-ink dark:text-white">Recent Generations</h2>
        <div className="overflow-hidden rounded-2xl border border-surface-border bg-white dark:bg-ink">
          {HISTORY.map((h) => (
            <div
              key={h.name}
              className="flex flex-wrap items-center gap-3 border-b border-surface-border px-4 py-3 last:border-0"
            >
              <span className="text-xl">📄</span>
              <div className="min-w-0 flex-1">
                <p className="font-medium text-ink dark:text-white">{h.name}</p>
                <p className="text-xs text-ink-muted">{h.src}</p>
                <p className="text-xs text-ink-muted">{h.when}</p>
              </div>
              <span className="rounded-full bg-success/15 px-2 py-0.5 text-xs font-semibold text-success">
                {h.status}
              </span>
              <div className="flex gap-2 text-sm font-medium text-brand">
                <button type="button" className="hover:underline">
                  View
                </button>
                <button type="button" className="hover:underline">
                  Download
                </button>
                <button type="button" className="text-ink-muted hover:text-danger hover:underline">
                  Delete
                </button>
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
