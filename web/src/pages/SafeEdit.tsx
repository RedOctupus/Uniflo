const VERSIONS = [
  {
    v: "v3",
    label: "Current",
    when: "Today 14:32",
    who: "You",
    delta: "+1,240 words",
  },
  {
    v: "v2",
    label: "",
    when: "Yesterday 09:15",
    who: "",
    delta: "+890 words",
  },
  {
    v: "v1",
    label: "Initial",
    when: "2026-04-20",
    who: "",
    delta: "",
  },
];

export function SafeEdit({ toast }: { toast: (m: string, t?: "ok" | "err" | "info") => void }) {
  return (
    <div className="mx-auto max-w-2xl space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-ink dark:text-white">Safe Edit</h1>
        <p className="mt-1 text-sm text-ink-muted">
          Auto-backup, one-click restore. Edit without fear.
        </p>
      </div>

      <section className="rounded-2xl border border-surface-border bg-white p-5 dark:bg-ink">
        <h2 className="text-sm font-semibold text-ink-muted">Select file to edit</h2>
        <button
          type="button"
          className="mt-3 flex w-full items-center justify-between rounded-xl border border-surface-border bg-surface-card px-4 py-3 text-left hover:border-brand/40"
        >
          <div className="flex items-center gap-3">
            <span className="text-2xl">📄</span>
            <div>
              <p className="font-semibold text-ink dark:text-white">Project Plan_v1.pdf</p>
              <p className="text-xs text-ink-muted">Work/Project A/ · 2.4 MB</p>
            </div>
          </div>
          <span className="text-ink-muted">▾</span>
        </button>

        <button
          type="button"
          className="btn-brand mt-4 w-full py-3"
          onClick={() => toast("演示：已创建备份副本并打开编辑器（需云盘与编辑器对接）", "info")}
        >
          🛡 Backup & Edit
        </button>
      </section>

      <section>
        <h2 className="mb-4 text-lg font-semibold text-ink dark:text-white">Version History</h2>
        <div className="relative pl-6">
          <div className="absolute bottom-2 left-[11px] top-2 w-px bg-surface-border" />
          {VERSIONS.map((row) => (
            <div key={row.v} className="relative mb-6 flex gap-4">
              <div
                className={
                  row.label === "Current"
                    ? "absolute -left-1 top-1 h-3 w-3 rounded-full border-2 border-white bg-brand shadow"
                    : "absolute -left-1 top-1 h-3 w-3 rounded-full border border-surface-border bg-white dark:bg-ink"
                }
              />
              <div className="ml-4 flex-1 rounded-2xl border border-surface-border bg-white p-4 dark:bg-ink">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="font-semibold text-ink dark:text-white">{row.v}</span>
                    {row.label && (
                      <span className="ml-2 rounded-full bg-brand/15 px-2 py-0.5 text-xs font-semibold text-brand">
                        {row.label}
                      </span>
                    )}
                    <p className="mt-1 text-xs text-ink-muted">
                      {row.when}
                      {row.who ? ` · ${row.who}` : ""}
                    </p>
                  </div>
                  {row.delta && (
                    <span className="text-xs font-medium text-brand">{row.delta}</span>
                  )}
                </div>
                <div className="mt-3 flex flex-wrap gap-2 text-sm font-medium">
                  {row.label === "Current" ? (
                    <>
                      <button type="button" className="text-brand hover:underline">
                        View
                      </button>
                      <button type="button" className="text-brand hover:underline">
                        Download
                      </button>
                    </>
                  ) : (
                    <button
                      type="button"
                      className="text-ink-muted hover:text-brand hover:underline"
                      onClick={() => toast(`演示：还原到 ${row.v}`, "info")}
                    >
                      Restore to this
                    </button>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
