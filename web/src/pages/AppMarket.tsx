import { useCallback, useEffect, useMemo, useState } from "react";
import {
  createSecondLevelSkill,
  deleteMarketUserItem,
  deleteSecondLevelSkill,
  fetchMarketItems,
  fetchMarketMeta,
  fetchSecondLevelSkill,
  patchMarketUserItem,
  patchSecondLevelSkill,
  postMarketInstall,
  postMarketUserItem,
  postMarketUninstall,
} from "@/lib/api";
import type { MarketItemRow, MarketMetaPayload, MarketSource } from "@/types/market";

const SOURCE_TABS: Array<{ value: "" | MarketSource; label: string }> = [
  { value: "", label: "All" },
  { value: "uniflo", label: "Uniflo" },
  { value: "clawhub", label: "Clawhub" },
  { value: "skillmp", label: "SkillMp" },
];

function sourceLabel(s: MarketSource): string {
  if (s === "uniflo") return "Uniflo";
  if (s === "clawhub") return "Clawhub";
  return "SkillMp";
}

function dataModeBadge(mode: string): { text: string; className: string } {
  if (mode === "live") return { text: "Live", className: "bg-emerald-500/15 text-emerald-800 dark:text-emerald-200" };
  if (mode === "local")
    return { text: "Custom", className: "bg-violet-500/15 text-violet-900 dark:text-violet-100" };
  return { text: "Mock", className: "bg-amber-500/15 text-amber-900 dark:text-amber-100" };
}

type LocalModal =
  | null
  | { mode: "create"; source: "clawhub" | "skillmp"; name: string; description: string }
  | { mode: "edit"; source: "clawhub" | "skillmp"; itemId: string; name: string; description: string };

type SlModal =
  | null
  | { mode: "create"; name: string; description: string; content: string }
  | { mode: "edit"; id: string; name: string; description: string; content: string };

type SkillmpListMeta = {
  page: number;
  limit: number;
  hasMore: boolean;
  mode?: string;
  total?: number;
  totalPages?: number;
  totalIsExact?: boolean;
};

type ClawhubListMeta = {
  hasMore: boolean;
  nextCursor?: string | null;
  limit: number;
  mode?: string;
  sort?: string;
  searchMode?: string;
};

export function AppMarket({ toast }: { toast: (m: string, t?: "ok" | "err" | "info") => void }) {
  const [q, setQ] = useState("");
  const [debouncedQ, setDebouncedQ] = useState("");
  const [source, setSource] = useState<"" | MarketSource>("");
  const [skillmpSearch, setSkillmpSearch] = useState<"keyword" | "ai">("keyword");
  /** SkillsMP keyword API sortBy: stars | recent. AI mode has no sort parameter. */
  const [skillmpSort, setSkillmpSort] = useState<"stars" | "recent">("stars");
  const [skillmpPage, setSkillmpPage] = useState(1);
  const [skillmpListMeta, setSkillmpListMeta] = useState<SkillmpListMeta | null>(null);
  const [clawhubSearch, setClawhubSearch] = useState<"keyword" | "ai">("keyword");
  const [clawhubSort, setClawhubSort] = useState<"stars" | "recent">("stars");
  const [clawhubPage, setClawhubPage] = useState(1);
  const [clawhubCursorStack, setClawhubCursorStack] = useState<(string | null)[]>([null]);
  const [clawhubListMeta, setClawhubListMeta] = useState<ClawhubListMeta | null>(null);
  const [meta, setMeta] = useState<MarketMetaPayload | null>(null);
  const [rows, setRows] = useState<MarketItemRow[]>([]);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [localModal, setLocalModal] = useState<LocalModal>(null);
  const [slModal, setSlModal] = useState<SlModal>(null);
  const [modalSaving, setModalSaving] = useState(false);

  useEffect(() => {
    const t = window.setTimeout(() => setDebouncedQ(q.trim()), 300);
    return () => window.clearTimeout(t);
  }, [q]);

  useEffect(() => {
    setQ("");
    setDebouncedQ("");
  }, [source]);

  useEffect(() => {
    setSkillmpPage(1);
    setClawhubPage(1);
    setClawhubCursorStack([null]);
  }, [debouncedQ, source, skillmpSearch, skillmpSort, clawhubSearch, clawhubSort]);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const chScope = source === "" || source === "clawhub";
      const clawhubBrowseMode = !debouncedQ;
      const chCursor =
        chScope && clawhubBrowseMode && clawhubSearch === "keyword"
          ? clawhubCursorStack[clawhubPage - 1] ?? undefined
          : undefined;
      const [m, pack] = await Promise.all([
        fetchMarketMeta(),
        fetchMarketItems({
          q: debouncedQ || undefined,
          source: source || undefined,
          skillmpSearch: source === "" || source === "skillmp" ? skillmpSearch : undefined,
          skillmpSort:
            (source === "" || source === "skillmp") && skillmpSearch === "keyword" ? skillmpSort : undefined,
          skillmpPage:
            (source === "" || source === "skillmp") && skillmpSearch === "keyword" ? skillmpPage : undefined,
          clawhubCursor: chCursor,
          clawhubSearch: chScope ? clawhubSearch : undefined,
          clawhubSort: chScope && clawhubSearch === "keyword" ? clawhubSort : undefined,
        }),
      ]);
      setMeta(m);
      if (!pack) {
        toast("Cannot connect to the market API. Make sure uniflo serve is running and the browser can reach /api.", "err");
        setRows([]);
        setWarnings([]);
        setSkillmpListMeta(null);
        setClawhubListMeta(null);
        return;
      }
      if (pack.error) {
        toast(pack.error, "err");
      }
      setRows(pack.data);
      const skillMpLive = m?.sources?.skillmp?.data_mode === "live";
      const smSkillmp = source === "" || source === "skillmp";
      if (smSkillmp && skillMpLive && skillmpSearch === "keyword" && pack.skillmpMeta) {
        setSkillmpListMeta({
          page: pack.skillmpMeta.page,
          limit: pack.skillmpMeta.limit,
          hasMore: pack.skillmpMeta.hasMore,
          mode: pack.skillmpMeta.mode,
          total: pack.skillmpMeta.total,
          totalPages: pack.skillmpMeta.totalPages,
          totalIsExact: pack.skillmpMeta.totalIsExact,
        });
      } else {
        setSkillmpListMeta(null);
      }
      const chLive = m?.sources?.clawhub?.data_mode === "live";
      if (chScope && chLive && clawhubSearch === "keyword" && pack.clawhubMeta) {
        setClawhubListMeta({
          hasMore: pack.clawhubMeta.hasMore,
          nextCursor: pack.clawhubMeta.nextCursor ?? null,
          limit: pack.clawhubMeta.limit,
          mode: pack.clawhubMeta.mode,
          sort: pack.clawhubMeta.sort,
          searchMode: pack.clawhubMeta.searchMode,
        });
        const nc = pack.clawhubMeta.nextCursor ?? null;
        setClawhubCursorStack((prev) => {
          const next = prev.slice(0, clawhubPage);
          while (next.length <= clawhubPage) next.push(null);
          next[clawhubPage] = nc;
          return next;
        });
      } else {
        setClawhubListMeta(null);
      }
      const w = [...(pack.warnings ?? [])];
      if (pack.error) w.push(pack.error);
      setWarnings(w);
    } catch {
      toast("Failed to load market", "err");
      setRows([]);
      setWarnings([]);
      setSkillmpListMeta(null);
      setClawhubListMeta(null);
    } finally {
      setLoading(false);
    }
  }, [
    debouncedQ,
    source,
    skillmpSearch,
    skillmpSort,
    skillmpPage,
    clawhubSearch,
    clawhubSort,
    clawhubPage,
    toast,
  ]);

  useEffect(() => {
    void load();
  }, [load]);

  const mockHint = useMemo(() => {
    if (!meta?.sources) return null;
    const parts: string[] = [];
    for (const key of ["clawhub", "skillmp"] as const) {
      const s = meta.sources[key];
      if (s?.data_mode === "mock") parts.push(sourceLabel(key));
    }
    if (!parts.length) return null;
    const path = meta.sources?.clawhub?.user_items_path ?? "market/user_market_items.json";
    return `${parts.join(", ")} use mock data. Installs are written to ${meta.installed_store_path ?? "market/installed.json"}; custom Clawhub/SkillMp items are written to ${path}.`;
  }, [meta]);

  const onInstall = async (row: MarketItemRow) => {
    const iid = row.item_id;
    if (!iid || row.source === "uniflo") return;
    setBusyId(row.id);
    try {
      const ok = await postMarketInstall({ source: row.source, item_id: iid });
      if (ok) {
        toast("Marked as installed", "ok");
        void load();
      } else toast("Install failed", "err");
    } finally {
      setBusyId(null);
    }
  };

  const onUninstall = async (row: MarketItemRow) => {
    const iid = row.item_id;
    if (!iid || row.source === "uniflo") return;
    setBusyId(row.id);
    try {
      const ok = await postMarketUninstall({ source: row.source, item_id: iid });
      if (ok) {
        toast("Install record removed", "ok");
        void load();
      } else toast("Uninstall failed", "err");
    } finally {
      setBusyId(null);
    }
  };

  const openLocalEdit = (row: MarketItemRow) => {
    const iid = row.item_id;
    if (!iid || row.data_mode !== "local") return;
    if (row.source !== "clawhub" && row.source !== "skillmp") return;
    setLocalModal({
      mode: "edit",
      source: row.source,
      itemId: iid,
      name: row.name,
      description: row.description ?? "",
    });
  };

  const submitLocalModal = async () => {
    if (!localModal) return;
    setModalSaving(true);
    try {
      if (localModal.mode === "create") {
        const res = await postMarketUserItem({
          source: localModal.source,
          name: localModal.name,
          description: localModal.description || undefined,
        });
        if (!res.ok) {
          toast(res.message, "err");
          return;
        }
        toast("Custom item created", "ok");
        setLocalModal(null);
        void load();
        return;
      }
      const res = await patchMarketUserItem({
        source: localModal.source,
        item_id: localModal.itemId,
        name: localModal.name,
        description: localModal.description,
      });
      if (!res.ok) {
        toast(res.message, "err");
        return;
      }
      toast("Saved", "ok");
      setLocalModal(null);
      void load();
    } finally {
      setModalSaving(false);
    }
  };

  const onDeleteLocal = async (row: MarketItemRow) => {
    const iid = row.item_id;
    if (!iid || row.data_mode !== "local") return;
    if (row.source !== "clawhub" && row.source !== "skillmp") return;
    if (!window.confirm(`Delete custom item "${row.name}"?`)) return;
    setBusyId(row.id);
    try {
      const res = await deleteMarketUserItem({ source: row.source, item_id: iid });
      if (!res.ok) {
        toast(res.message, "err");
        return;
      }
      toast("Deleted", "ok");
      void load();
    } finally {
      setBusyId(null);
    }
  };

  const openSlEdit = async (skillId: string) => {
    setModalSaving(true);
    try {
      const d = await fetchSecondLevelSkill(skillId);
      if (!d) {
        toast("Failed to load second-level skill", "err");
        return;
      }
      setSlModal({
        mode: "edit",
        id: skillId,
        name: d.metadata.name,
        description: d.metadata.description ?? "",
        content: d.content,
      });
    } finally {
      setModalSaving(false);
    }
  };

  const submitSlModal = async () => {
    if (!slModal) return;
    setModalSaving(true);
    try {
      if (slModal.mode === "create") {
        const meta = await createSecondLevelSkill({
          name: slModal.name,
          description: slModal.description || undefined,
          content: slModal.content || undefined,
        });
        if (!meta) {
          toast("Create failed", "err");
          return;
        }
        toast("Second-level skill created", "ok");
        setSlModal(null);
        void load();
        return;
      }
      const meta = await patchSecondLevelSkill(slModal.id, {
        name: slModal.name,
        description: slModal.description,
        content: slModal.content,
      });
      if (!meta) {
        toast("Save failed", "err");
        return;
      }
      toast("Saved", "ok");
      setSlModal(null);
      void load();
    } finally {
      setModalSaving(false);
    }
  };

  const onDeleteSecondLevel = async (skillId: string, name: string) => {
    if (!window.confirm(`Delete second-level skill "${name}"?`)) return;
    setBusyId(`sl:${skillId}`);
    try {
      const ok = await deleteSecondLevelSkill(skillId);
      if (ok) {
        toast("Deleted", "ok");
        void load();
      } else toast("Delete failed", "err");
    } finally {
      setBusyId(null);
    }
  };

  const showSlToolbar = source === "" || source === "uniflo";
  const showChToolbar = source === "" || source === "clawhub";
  const showSmToolbar = source === "" || source === "skillmp";
  const showSkillmpKeywordPager =
    showSmToolbar && meta?.sources?.skillmp?.data_mode === "live" && skillmpSearch === "keyword";
  const showClawhubKeywordPager =
    showChToolbar && meta?.sources?.clawhub?.data_mode === "live" && clawhubSearch === "keyword";

  return (
    <div className="mx-auto flex h-full min-h-0 max-w-5xl flex-col gap-4 p-4 md:p-6">
      <header className="shrink-0">
        <h1 className="text-xl font-semibold text-ink dark:text-white">UniFlo Market</h1>
      </header>

      <div className="flex shrink-0 flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative min-w-0 flex-1">
          <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-ink-muted">⌕</span>
          <input
            type="search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search by name or description..."
            className="w-full rounded-xl border border-surface-border bg-white py-2.5 pl-9 pr-3 text-sm text-ink outline-none ring-brand/0 transition focus:border-brand/50 focus:ring-2 focus:ring-brand/20 dark:bg-ink dark:text-white"
            aria-label="Market search"
          />
        </div>
        <div className="flex flex-wrap gap-2">
          {SOURCE_TABS.map((tab) => (
            <button
              key={tab.label}
              type="button"
              onClick={() => setSource(tab.value)}
              className={`rounded-full border px-3 py-1.5 text-sm font-medium transition ${
                source === tab.value
                  ? "border-brand bg-brand/10 text-brand dark:text-white"
                  : "border-surface-border text-ink-muted hover:border-brand/40 hover:text-ink dark:hover:text-white"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      <div className="flex shrink-0 flex-wrap gap-2">
        {showSlToolbar ? (
          <button
            type="button"
            onClick={() => setSlModal({ mode: "create", name: "", description: "", content: "" })}
            className="rounded-xl border border-brand bg-brand/10 px-3 py-1.5 text-sm font-medium text-brand dark:text-white"
          >
            New Second-level Skill
          </button>
        ) : null}
        {showChToolbar ? (
          <button
            type="button"
            onClick={() => setLocalModal({ mode: "create", source: "clawhub", name: "", description: "" })}
            className="rounded-xl border border-surface-border px-3 py-1.5 text-sm font-medium text-ink hover:border-brand/40 dark:text-white"
          >
            + Custom Clawhub Item
          </button>
        ) : null}
        {showSmToolbar ? (
          <button
            type="button"
            onClick={() => setLocalModal({ mode: "create", source: "skillmp", name: "", description: "" })}
            className="rounded-xl border border-surface-border px-3 py-1.5 text-sm font-medium text-ink hover:border-brand/40 dark:text-white"
          >
            + Custom SkillMp Item
          </button>
        ) : null}
      </div>

      {mockHint ? (
        <p className="shrink-0 rounded-xl border border-amber-500/25 bg-amber-500/10 px-3 py-2 text-xs text-amber-950 dark:text-amber-50">
          {mockHint}
        </p>
      ) : null}

      {(meta?.skillmp_env_configured === false || meta?.sources?.skillmp?.env_configured === false) && (
        <div className="shrink-0 rounded-xl border border-red-500/30 bg-red-500/10 px-3 py-2 text-sm text-red-950 dark:text-red-100">
          SkillsMP API key was not detected. Set <code className="rounded bg-black/5 px-1 dark:bg-white/10">UNIFLO_SKILLMP_API_KEY</code> in the repository root <code className="rounded bg-black/5 px-1 dark:bg-white/10">.env</code>, then restart <code className="rounded bg-black/5 px-1 dark:bg-white/10">uniflo serve</code>. When running dev from <code className="rounded bg-black/5 px-1 dark:bg-white/10">web/</code>, the backend will also search upward for <code className="rounded bg-black/5 px-1 dark:bg-white/10">.env</code>.
        </div>
      )}

      {(source === "" || source === "clawhub") && meta?.sources?.clawhub?.data_mode === "live" ? (
        <div className="flex shrink-0 flex-wrap items-center gap-x-4 gap-y-2 text-sm">
          <div className="flex flex-wrap items-center gap-3">
            <span className="text-ink-muted">Clawhub search:</span>
            <div className="flex rounded-full border border-surface-border p-0.5">
              <button
                type="button"
                onClick={() => setClawhubSearch("keyword")}
                className={`rounded-full px-3 py-1 text-xs font-medium ${
                  clawhubSearch === "keyword"
                    ? "bg-brand/15 text-brand dark:text-white"
                    : "text-ink-muted"
                }`}
              >
                Keyword
              </button>
              <button
                type="button"
                onClick={() => setClawhubSearch("ai")}
                className={`rounded-full px-3 py-1 text-xs font-medium ${
                  clawhubSearch === "ai"
                    ? "bg-brand/15 text-brand dark:text-white"
                    : "text-ink-muted"
                }`}
              >
                AI semantic
              </button>
            </div>
          </div>
          {clawhubSearch === "keyword" ? (
            <div className="flex flex-wrap items-center gap-3">
              <span className="text-ink-muted">Sort:</span>
              <div className="flex rounded-full border border-surface-border p-0.5">
                <button
                  type="button"
                  onClick={() => setClawhubSort("stars")}
                  className={`rounded-full px-3 py-1 text-xs font-medium ${
                    clawhubSort === "stars"
                      ? "bg-brand/15 text-brand dark:text-white"
                      : "text-ink-muted"
                  }`}
                >
                  Stars
                </button>
                <button
                  type="button"
                  onClick={() => setClawhubSort("recent")}
                  className={`rounded-full px-3 py-1 text-xs font-medium ${
                    clawhubSort === "recent"
                      ? "bg-brand/15 text-brand dark:text-white"
                      : "text-ink-muted"
                  }`}
                >
                  Recently updated
                </button>
              </div>
            </div>
          ) : null}
        </div>
      ) : null}

      {showClawhubKeywordPager ? (
        <div className="flex shrink-0 flex-wrap items-center justify-between gap-3 rounded-xl border border-surface-border bg-surface-muted/30 px-3 py-2 text-sm dark:bg-white/5">
          <div className="min-w-0 space-y-0.5 text-xs text-ink-muted">
            <p>
              {clawhubListMeta?.mode === "search" ? (
                <>Clawhub search (up to {clawhubListMeta?.limit ?? 48} items; the official API does not provide pagination cursors)</>
              ) : (
                <>
                  Clawhub browse pagination (up to {clawhubListMeta?.limit ?? 48} items
                  {clawhubListMeta?.sort ? `; sort: ${clawhubListMeta.sort === "stars" ? "Stars" : "Recently updated"}` : ""})
                </>
              )}
            </p>
            <p>
              Page {" "}
              <span className="font-medium tabular-nums text-ink dark:text-white">{clawhubPage}</span>  page
            </p>
          </div>
          <div className="flex shrink-0 gap-2">
            <button
              type="button"
              disabled={loading || clawhubPage <= 1}
              onClick={() => setClawhubPage((p) => Math.max(1, p - 1))}
              className="rounded-xl border border-surface-border bg-white px-3 py-1.5 text-xs font-medium text-ink hover:border-brand/40 disabled:opacity-40 dark:bg-ink dark:text-white"
            >
              Previous
            </button>
            <button
              type="button"
              disabled={loading || clawhubListMeta === null || !clawhubListMeta.hasMore}
              onClick={() => setClawhubPage((p) => p + 1)}
              className="rounded-xl border border-surface-border bg-white px-3 py-1.5 text-xs font-medium text-ink hover:border-brand/40 disabled:opacity-40 dark:bg-ink dark:text-white"
            >
              Next
            </button>
          </div>
        </div>
      ) : null}

      {(source === "" || source === "skillmp") && meta?.sources?.skillmp?.data_mode === "live" ? (
        <div className="flex shrink-0 flex-wrap items-center gap-x-4 gap-y-2 text-sm">
          <div className="flex flex-wrap items-center gap-3">
            <span className="text-ink-muted">SkillMp search:</span>
            <div className="flex rounded-full border border-surface-border p-0.5">
              <button
                type="button"
                onClick={() => setSkillmpSearch("keyword")}
                className={`rounded-full px-3 py-1 text-xs font-medium ${
                  skillmpSearch === "keyword"
                    ? "bg-brand/15 text-brand dark:text-white"
                    : "text-ink-muted"
                }`}
              >
                Keyword
              </button>
              <button
                type="button"
                onClick={() => setSkillmpSearch("ai")}
                className={`rounded-full px-3 py-1 text-xs font-medium ${
                  skillmpSearch === "ai"
                    ? "bg-brand/15 text-brand dark:text-white"
                    : "text-ink-muted"
                }`}
              >
                AI semantic
              </button>
            </div>
          </div>
          {skillmpSearch === "keyword" ? (
            <div className="flex flex-wrap items-center gap-3">
              <span className="text-ink-muted">Sort:</span>
              <div className="flex rounded-full border border-surface-border p-0.5">
                <button
                  type="button"
                  onClick={() => setSkillmpSort("stars")}
                  className={`rounded-full px-3 py-1 text-xs font-medium ${
                    skillmpSort === "stars"
                      ? "bg-brand/15 text-brand dark:text-white"
                      : "text-ink-muted"
                  }`}
                >
                  Stars (GitHub)
                </button>
                <button
                  type="button"
                  onClick={() => setSkillmpSort("recent")}
                  className={`rounded-full px-3 py-1 text-xs font-medium ${
                    skillmpSort === "recent"
                      ? "bg-brand/15 text-brand dark:text-white"
                      : "text-ink-muted"
                  }`}
                >
                  Recently updated
                </button>
              </div>
            </div>
          ) : null}
        </div>
      ) : null}

      {showSkillmpKeywordPager ? (
        <div className="flex shrink-0 flex-wrap items-center justify-between gap-3 rounded-xl border border-surface-border bg-surface-muted/30 px-3 py-2 text-sm dark:bg-white/5">
          <div className="min-w-0 space-y-0.5 text-xs text-ink-muted">
            <p>
              {skillmpListMeta?.total != null ? (
                <>
                  SkillsMP catalog has about{" "}
                  <span className="font-medium tabular-nums text-ink dark:text-white">
                    {skillmpListMeta.total.toLocaleString()}
                  </span>{" "}
                  items
                  {skillmpListMeta.totalIsExact === true
                    ? " (exact count)"
                    : " (official total may be capped or estimated)"}
                </>
              ) : (
                <>SkillsMP keyword pagination (up to {skillmpListMeta?.limit ?? 40} items)</>
              )}
            </p>
            <p>
              Page{" "}
              <span className="font-medium tabular-nums text-ink dark:text-white">{skillmpPage}</span>
              {skillmpListMeta?.totalPages != null ? (
                <>
                  , about {" "}
                  <span className="font-medium tabular-nums text-ink dark:text-white">
                    {skillmpListMeta.totalPages.toLocaleString()}
                  </span>{" "}
                  pages
                </>
              ) : null}
            </p>
          </div>
          <div className="flex shrink-0 gap-2">
            <button
              type="button"
              disabled={loading || skillmpPage <= 1}
              onClick={() => setSkillmpPage((p) => Math.max(1, p - 1))}
              className="rounded-xl border border-surface-border bg-white px-3 py-1.5 text-xs font-medium text-ink hover:border-brand/40 disabled:opacity-40 dark:bg-ink dark:text-white"
            >
              Previous
            </button>
            <button
              type="button"
              disabled={loading || skillmpListMeta === null || !skillmpListMeta.hasMore}
              onClick={() => setSkillmpPage((p) => p + 1)}
              className="rounded-xl border border-surface-border bg-white px-3 py-1.5 text-xs font-medium text-ink hover:border-brand/40 disabled:opacity-40 dark:bg-ink dark:text-white"
            >
              Next
            </button>
          </div>
        </div>
      ) : null}

      {warnings.length > 0 ? (
        <ul className="shrink-0 list-inside list-disc rounded-xl border border-amber-500/30 bg-amber-500/5 px-3 py-2 text-xs text-amber-950 dark:text-amber-100">
          {warnings.map((w) => (
            <li key={w}>{w}</li>
          ))}
        </ul>
      ) : null}

      <div className="min-h-0 flex-1 overflow-auto rounded-2xl border border-surface-border bg-white dark:bg-ink">
        {loading ? (
          <div className="p-8 text-center text-sm text-ink-muted">Loading...</div>
        ) : rows.length === 0 ? (
          <div className="p-8 text-center text-sm text-ink-muted">No matching items</div>
        ) : (
          <ul className="divide-y divide-surface-border">
            {rows.map((row) => {
              const badge = dataModeBadge(row.data_mode);
              const busy = busyId === row.id || busyId === `sl:${row.second_level_skill_id ?? ""}`;
              const isLocal = row.data_mode === "local";
              const slId = row.second_level_skill_id;
              return (
                <li key={row.id} className="flex flex-col gap-3 p-4 md:flex-row md:items-start md:justify-between">
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-medium text-ink dark:text-white">{row.name}</span>
                      <span className="rounded-md bg-surface-muted px-2 py-0.5 text-xs text-ink-muted">
                        {sourceLabel(row.source)}
                      </span>
                      {typeof row.stars === "number" ? (
                        <span className="rounded-md bg-surface-muted px-2 py-0.5 text-xs text-ink-muted">
                          ★ {row.stars}
                        </span>
                      ) : null}
                      <span className={`rounded-md px-2 py-0.5 text-xs font-medium ${badge.className}`}>
                        {badge.text}
                      </span>
                      {row.source !== "uniflo" ? (
                        <span
                          className={`rounded-md px-2 py-0.5 text-xs font-medium ${
                            row.installed
                              ? "bg-brand/15 text-brand dark:text-white"
                              : "bg-surface-muted text-ink-muted"
                          }`}
                        >
                          {row.installed ? "Installed" : "Not installed"}
                        </span>
                      ) : null}
                    </div>
                    {row.description ? (
                      <p className="text-sm text-ink-muted line-clamp-3">{row.description}</p>
                    ) : null}
                    {row.skill_url ? (
                      <a
                        href={row.skill_url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-xs font-medium text-brand hover:underline"
                      >
                        {row.source === "clawhub" ? "Clawhub page" : "SkillsMP page"}
                      </a>
                    ) : null}
                  </div>
                  <div className="flex shrink-0 flex-col items-stretch gap-2 md:items-end md:pt-0.5">
                    {row.source === "uniflo" ? (
                      slId ? (
                        <div className="flex flex-wrap justify-end gap-2">
                          <button
                            type="button"
                            disabled={busy || modalSaving}
                            onClick={() => void openSlEdit(slId)}
                            className="rounded-lg border border-surface-border px-3 py-1.5 text-sm font-medium text-ink hover:border-brand/40 disabled:opacity-50 dark:text-white"
                          >
                            Edit
                          </button>
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => void onDeleteSecondLevel(slId, row.name)}
                            className="rounded-lg border border-surface-border px-3 py-1.5 text-sm font-medium text-red-700 hover:border-red-500/40 disabled:opacity-50 dark:text-red-300"
                          >
                            Delete
                          </button>
                        </div>
                      ) : (
                        <span className="inline-flex rounded-lg border border-surface-border px-3 py-1.5 text-sm text-ink-muted">
                          In workspace
                        </span>
                      )
                    ) : (
                      <>
                        {isLocal ? (
                          <div className="flex flex-wrap justify-end gap-2">
                            <button
                              type="button"
                              disabled={busy}
                              onClick={() => openLocalEdit(row)}
                              className="rounded-lg border border-surface-border px-3 py-1.5 text-sm font-medium text-ink hover:border-brand/40 disabled:opacity-50 dark:text-white"
                            >
                              Edit
                            </button>
                            <button
                              type="button"
                              disabled={busy}
                              onClick={() => void onDeleteLocal(row)}
                              className="rounded-lg border border-surface-border px-3 py-1.5 text-sm font-medium text-red-700 hover:border-red-500/40 disabled:opacity-50 dark:text-red-300"
                            >
                              Delete
                            </button>
                          </div>
                        ) : null}
                        {row.installed ? (
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => void onUninstall(row)}
                            className="rounded-lg border border-surface-border px-3 py-1.5 text-sm font-medium text-ink hover:border-red-500/40 hover:text-red-700 disabled:opacity-50 dark:text-white dark:hover:text-red-300"
                          >
                            {busy ? "…" : "Uninstall"}
                          </button>
                        ) : (
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => void onInstall(row)}
                            className="rounded-lg border border-brand bg-brand/10 px-3 py-1.5 text-sm font-medium text-brand hover:bg-brand/20 disabled:opacity-50 dark:text-white"
                          >
                            {busy ? "…" : "Install"}
                          </button>
                        )}
                      </>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      {localModal ? (
        <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 p-4 sm:items-center">
          <div className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-2xl border border-surface-border bg-white p-5 shadow-xl dark:bg-ink">
            <h3 className="text-lg font-semibold text-ink dark:text-white">
              {localModal.mode === "create"
                ? `New ${localModal.source === "clawhub" ? "Clawhub" : "SkillMp"} Custom Item`
                : "Edit Custom Item"}
            </h3>
            <div className="mt-4 space-y-3">
              <label className="block text-sm">
                <span className="text-ink-muted">Name</span>
                <input
                  value={localModal.name}
                  onChange={(e) => setLocalModal((m) => (m ? { ...m, name: e.target.value } : m))}
                  className="mt-1 w-full rounded-xl border border-surface-border bg-white px-3 py-2 text-ink dark:bg-night-soft dark:text-onDark"
                />
              </label>
              <label className="block text-sm">
                <span className="text-ink-muted">Description</span>
                <textarea
                  value={localModal.description}
                  onChange={(e) =>
                    setLocalModal((m) => (m ? { ...m, description: e.target.value } : m))
                  }
                  rows={3}
                  className="mt-1 w-full rounded-xl border border-surface-border bg-white px-3 py-2 text-ink dark:bg-night-soft dark:text-onDark"
                />
              </label>
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setLocalModal(null)}
                className="rounded-xl border border-surface-border px-4 py-2 text-sm text-ink-muted"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={modalSaving || !localModal.name.trim()}
                onClick={() => void submitLocalModal()}
                className="rounded-xl border border-brand bg-brand/10 px-4 py-2 text-sm font-medium text-brand disabled:opacity-50 dark:text-white"
              >
                {modalSaving ? "Saving..." : "Save"}
              </button>
            </div>
          </div>
        </div>
      ) : null}

      {slModal ? (
        <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 p-4 sm:items-center">
          <div className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-2xl border border-surface-border bg-white p-5 shadow-xl dark:bg-ink">
            <h3 className="text-lg font-semibold text-ink dark:text-white">
              {slModal.mode === "create" ? "New Second-level Skill" : "Edit Second-level Skill"}
            </h3>
            <div className="mt-4 space-y-3">
              <label className="block text-sm">
                <span className="text-ink-muted">Name</span>
                <input
                  value={slModal.name}
                  onChange={(e) => setSlModal((m) => (m ? { ...m, name: e.target.value } : m))}
                  className="mt-1 w-full rounded-xl border border-surface-border bg-white px-3 py-2 text-ink dark:bg-night-soft dark:text-onDark"
                />
              </label>
              <label className="block text-sm">
                <span className="text-ink-muted">Description</span>
                <textarea
                  value={slModal.description}
                  onChange={(e) => setSlModal((m) => (m ? { ...m, description: e.target.value } : m))}
                  rows={2}
                  className="mt-1 w-full rounded-xl border border-surface-border bg-white px-3 py-2 text-ink dark:bg-night-soft dark:text-onDark"
                />
              </label>
              <label className="block text-sm">
                <span className="text-ink-muted">Full SKILL.md</span>
                <textarea
                  value={slModal.content}
                  onChange={(e) => setSlModal((m) => (m ? { ...m, content: e.target.value } : m))}
                  rows={10}
                  className="mt-1 w-full rounded-xl border border-surface-border bg-white px-3 py-2 font-mono text-xs text-ink dark:bg-night-soft dark:text-onDark"
                />
              </label>
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setSlModal(null)}
                className="rounded-xl border border-surface-border px-4 py-2 text-sm text-ink-muted"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={modalSaving || !slModal.name.trim()}
                onClick={() => void submitSlModal()}
                className="rounded-xl border border-brand bg-brand/10 px-4 py-2 text-sm font-medium text-brand disabled:opacity-50 dark:text-white"
              >
                {modalSaving ? "Saving..." : "Save"}
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
