const FOLDERS = [
  { name: "Work Files", files: 128, size: "2.3 GB", smart: true },
  { name: "Family Photos", files: 3420, size: "15.6 GB", smart: true },
  { name: "Downloads", files: 47, size: "3.2 GB", smart: false },
  { name: "Archive", files: 890, size: "8.1 GB", smart: false },
];

const RECENT = [
  { name: "Project Weekly Notes.pdf", path: "Work/Meetings/", when: "Today", size: "1.2 MB" },
  { name: "Budget_2026.xlsx", path: "Work/Finance/", when: "Yesterday", size: "540 KB" },
  { name: "Canton Tower Night.jpg", path: "Family/2025 Travel/GZ/", when: "3 days ago", size: "3.2 MB" },
];

export function MyDrive() {
  return (
    <div className="mx-auto max-w-5xl space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold text-ink dark:text-white">My Drive</h1>
        <div className="flex items-center gap-2">
          <button
            type="button"
            className="rounded-xl border border-surface-border bg-white px-3 py-2 text-sm font-medium text-ink hover:border-brand dark:bg-ink"
          >
            Grid View
          </button>
          <button type="button" className="text-sm font-semibold text-brand hover:underline">
            + New Folder
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {FOLDERS.map((f) => (
          <button
            key={f.name}
            type="button"
            className="group rounded-2xl border border-surface-border bg-surface-card p-4 text-left shadow-sm transition hover:-translate-y-0.5 hover:border-brand/40 hover:shadow-card"
          >
            <div className="flex items-start justify-between">
              <span className="text-2xl text-sky-500">📁</span>
              {f.smart && <span className="text-brand">◇</span>}
            </div>
            <p className="mt-3 font-semibold text-ink dark:text-white">{f.name}</p>
            <p className="mt-1 text-xs text-ink-muted">
              {f.files.toLocaleString()} files · {f.size}
            </p>
          </button>
        ))}
      </div>

      <section>
        <h2 className="mb-3 text-lg font-semibold text-ink dark:text-white">Recent</h2>
        <div className="overflow-hidden rounded-2xl border border-surface-border bg-white dark:bg-ink">
          {RECENT.map((r) => (
            <div
              key={r.name}
              className="flex flex-wrap items-center gap-3 border-b border-surface-border px-4 py-3 last:border-0 hover:bg-surface-card/80"
            >
              <span className="text-xl">📄</span>
              <div className="min-w-0 flex-1">
                <p className="truncate font-medium text-ink dark:text-white">{r.name}</p>
                <p className="truncate text-xs text-ink-muted">
                  {r.path} · {r.when} · {r.size}
                </p>
              </div>
              <button type="button" className="text-sm font-medium text-brand hover:underline">
                Open
              </button>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
