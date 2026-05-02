export function DriveHealth({ toast }: { toast: (m: string, t?: "ok" | "err" | "info") => void }) {
  const used = 78.2;
  const total = 100;
  const r = 52;
  const c = 2 * Math.PI * r;
  const offset = c * (1 - used / total);

  const cards = [
    { title: "Duplicates", a: "12 groups", b: "Free 2.1 GB", action: "Clean", border: "border-sky-300" },
    { title: "Cold Files", a: "45 files", b: "90 days untouched", action: "Archive", border: "border-brand/40" },
    { title: "Large Files", a: "3 files", b: "> 1GB idle", action: "View", border: "border-warn" },
    { title: "Empty Folders", a: "5 folders", b: "Safe to delete", action: "Delete", border: "border-brand-soft/50" },
  ] as const;

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <h1 className="text-2xl font-bold text-ink dark:text-white">Drive Health</h1>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="rounded-2xl border border-surface-border bg-white p-6 shadow-sm dark:bg-ink lg:col-span-1">
          <div className="flex items-center gap-6">
            <svg viewBox="0 0 120 120" className="h-36 w-36 -rotate-90 text-surface-border">
              <circle cx="60" cy="60" r={r} stroke="currentColor" strokeWidth="12" fill="none" />
              <circle
                cx="60"
                cy="60"
                r={r}
                className="text-brand"
                stroke="currentColor"
                strokeWidth="12"
                fill="none"
                strokeDasharray={c}
                strokeDashoffset={offset}
                strokeLinecap="round"
              />
            </svg>
            <div>
              <p className="text-sm font-medium text-ink-muted">Used</p>
              <p className="text-2xl font-bold text-ink dark:text-white">
                Storage {used} GB / {total} GB
              </p>
              <p className="mt-2 text-sm font-medium text-danger">Full in ~30 days</p>
              <button type="button" className="mt-2 text-sm font-semibold text-brand hover:underline">
                Cleanup Suggestions →
              </button>
            </div>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3">
          {cards.map((c) => (
            <div
              key={c.title}
              className={`rounded-2xl border-2 ${c.border} bg-white p-4 shadow-sm dark:bg-ink`}
            >
              <div className="flex items-start justify-between gap-2">
                <h3 className="text-sm font-semibold text-ink dark:text-white">{c.title}</h3>
                <button
                  type="button"
                  className="text-xs font-semibold text-brand hover:underline"
                  onClick={() => toast(`演示：${c.action}`, "info")}
                >
                  [{c.action}]
                </button>
              </div>
              <p className="mt-2 text-2xl font-bold text-ink dark:text-white">{c.a}</p>
              <p className="text-xs text-ink-muted">{c.b}</p>
            </div>
          ))}
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border-2 border-warn bg-warn/10 px-4 py-4">
        <div className="flex items-start gap-3">
          <span className="text-xl">⚠️</span>
          <div>
            <p className="text-sm font-medium text-ink dark:text-white">
              Suggestion: 12 duplicate groups can free 2.1 GB, 5 empty folders deletable
            </p>
            <p className="text-xs text-ink-muted">After cleanup: ~2.5 GB freed</p>
          </div>
        </div>
        <button
          type="button"
          className="btn-brand shrink-0"
          onClick={() => toast("演示：一键清理（需后端任务）", "ok")}
        >
          One-Click Clean
        </button>
      </div>
    </div>
  );
}
