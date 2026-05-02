import { useMemo, useState } from "react";
import { useAppState } from "@/context/AppState";

const TAGS = ["All", "Images", "Videos", "Docs", "Audio", "Last 7d", "Last Year"] as const;

const MOCK = [
  {
    name: "Canton Tower Night.jpg",
    path: "Family/2025 Travel/GZ/",
    when: "2025-03-15",
    size: "3.2 MB",
    score: 98,
    type: "image",
  },
  {
    name: "Meeting Notes Q1.docx",
    path: "Work/Meetings/",
    when: "2026-04-12",
    size: "820 KB",
    score: 91,
    type: "doc",
  },
  {
    name: "Interview Clip.m4a",
    path: "Media/Interviews/",
    when: "2026-03-02",
    size: "24 MB",
    score: 84,
    type: "audio",
  },
];

export function SmartSearch() {
  const { recentSearches, addRecentSearch } = useAppState();
  const [q, setQ] = useState("Find last year's Canton Tower photos");
  const [active, setActive] = useState<(typeof TAGS)[number]>("All");
  const [semantic, setSemantic] = useState(true);
  const [ms, setMs] = useState(800);

  const filtered = useMemo(() => {
    let rows = MOCK;
    if (active === "Images") rows = rows.filter((m) => m.type === "image");
    else if (active === "Docs") rows = rows.filter((m) => m.type === "doc");
    else if (active === "Audio") rows = rows.filter((m) => m.type === "audio");
    if (!semantic) rows = rows.map((m) => ({ ...m, score: Math.max(60, m.score - 15) }));
    return rows;
  }, [active, semantic]);

  const run = () => {
    addRecentSearch(q);
    setMs(600 + Math.floor(Math.random() * 400));
  };

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <h1 className="text-2xl font-bold text-ink dark:text-white">Smart Search</h1>

      <div className="flex items-center gap-2 rounded-full border border-surface-border bg-white px-3 py-2 shadow-sm dark:bg-ink">
        <span className="pl-1 text-ink-muted">🔍</span>
        <input
          className="min-w-0 flex-1 bg-transparent text-sm outline-none dark:text-white"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && run()}
        />
        <button type="button" className="text-ink-muted hover:text-brand" onClick={() => setQ("")}>
          ✕
        </button>
        <button type="button" className="text-ink-muted hover:text-brand" title="语音搜索">
          🎤
        </button>
        <button type="button" className="btn-brand !py-2" onClick={run}>
          Search
        </button>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        {TAGS.map((t) => (
          <button
            key={t}
            type="button"
            onClick={() => setActive(t)}
            className={
              active === t
                ? "rounded-full bg-brand px-3 py-1.5 text-xs font-semibold text-white"
                : "rounded-full border border-surface-border bg-surface-card px-3 py-1.5 text-xs font-medium text-ink-muted hover:border-brand/40"
            }
          >
            {t}
          </button>
        ))}
        <button
          type="button"
          onClick={() => setSemantic(!semantic)}
          className={
            semantic
              ? "ml-auto rounded-full bg-brand px-3 py-1.5 text-xs font-semibold text-white"
              : "ml-auto rounded-full border border-surface-border px-3 py-1.5 text-xs font-medium text-ink-muted"
          }
        >
          ◆ Semantic
        </button>
      </div>

      <p className="text-sm text-ink-muted">
        {filtered.length} results found ({(ms / 1000).toFixed(1)}s)
      </p>

      <div className="space-y-3">
        {filtered.map((m) => (
          <div
            key={m.name}
            className="flex flex-wrap gap-4 rounded-2xl border border-brand/15 bg-white p-4 shadow-sm transition hover:border-brand/40 hover:shadow-card dark:bg-ink"
          >
            <div className="flex h-20 w-28 items-center justify-center rounded-xl bg-surface-card text-ink-muted">
              preview
            </div>
            <div className="min-w-0 flex-1">
              <p className="font-semibold text-ink dark:text-white">{m.name}</p>
              <p className="mt-1 text-xs text-ink-muted">
                {m.path} · {m.when} · {m.size}
              </p>
              <p className="mt-2 text-xs font-semibold text-brand">Relevance {m.score}%</p>
            </div>
            <div className="flex items-center gap-2 self-center">
              <button type="button" className="text-sm font-medium text-brand hover:underline">
                Open
              </button>
              <button type="button" className="text-sm font-medium text-ink-muted hover:text-brand">
                Download
              </button>
              <button type="button" className="text-sm font-medium text-ink-muted hover:text-brand">
                Share
              </button>
            </div>
          </div>
        ))}
      </div>

      <section>
        <h2 className="mb-2 text-sm font-semibold text-ink-muted">Recent Searches</h2>
        <div className="flex flex-wrap gap-2">
          {recentSearches.map((s) => (
            <button
              key={s}
              type="button"
              className="rounded-full bg-surface-card px-3 py-1.5 text-xs font-medium text-ink hover:border hover:border-brand/30"
              onClick={() => setQ(s)}
            >
              {s}
            </button>
          ))}
        </div>
      </section>
    </div>
  );
}
