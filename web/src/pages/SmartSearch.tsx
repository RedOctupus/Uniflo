import { useEffect, useMemo, useRef, useState } from "react";
import { useAppState } from "@/context/AppState";
import { fetchWorkspaceSearch, type WorkspaceSearchHit } from "@/lib/api";
import { runWorkspaceSemanticSearch } from "@/lib/workspaceSemanticSearch";
import { useWorkspaceRoots } from "@/hooks/useWorkspaceRoots";
import { isImeComposingKeyEvent } from "@/lib/keyboardIme";
import { FALLBACK_BUILTIN_ROOTS } from "@/lib/workspaceRootsFallback";

const ROOT_ID_KEY = "uniflo.storageRootId";

function loadRootId(): string {
  try {
    const v = localStorage.getItem(ROOT_ID_KEY);
    if (v && v.length > 0) return v;
  } catch {
    /* ignore */
  }
  return "workspace";
}

type SemanticExtChip = "none" | "docs" | "sheets" | "pdf";

/** Backend work phase shown during search; updated by request step, not token streaming. */
type SearchWorkPhase = "idle" | "keyword_scan" | "semantic_coarse" | "semantic_llm";

function workPhaseLabel(phase: SearchWorkPhase): { title: string; detail: string } {
  switch (phase) {
    case "keyword_scan":
      return {
        title: "Keyword Search",
        detail:
          "The backend is scanning files and matching by your selected file-name or path rule. This step does not call the LLM.",
      };
    case "semantic_coarse":
      return {
        title: "Semantic Prefilter (keywords + disk)",
        detail:
          "When an LLM is configured, it expands natural language into likely path or file-name terms, then scans the disk with OR substring matching. Without expansion, only your original terms are used.",
      };
    case "semantic_llm":
      return {
        title: "LLM Ranking",
        detail:
          "The backend reads snippets from up to 30 candidate files and asks the LLM for relevance scores and short reasons. This usually takes a few seconds and falls back to modified-time sorting on timeout.",
      };
    default:
      return { title: "", detail: "" };
  }
}

function extsForSemanticChip(chip: SemanticExtChip): string | undefined {
  if (chip === "docs") return "pdf,docx,txt,md,html,htm";
  if (chip === "sheets") return "xlsx,csv";
  if (chip === "pdf") return "pdf";
  return undefined;
}

function formatCoarseExpansionWarning(code: string): string {
  if (code === "expand_timeout") {
    return "Keyword expansion timed out. Prefiltering used only your original terms. Increase UNIFLO_SEMANTIC_EXPAND_TIMEOUT_S and restart if needed.";
  }
  return code;
}

function formatSemanticSearchWarning(code: string): string {
  switch (code) {
    case "no_llm":
      return "未配置大模型 API，无法做关键词发散与 AI 排序；仅按文件名/路径关键词粗筛。请在 uniflo serve 配置 providers 与 API 密钥后重启。";
    case "rank_failed":
      return "AI 排序请求失败，已保留粗筛候选列表（按修改时间排序）。";
    case "fallback":
      return "AI ranking is unavailable. Candidates are sorted by modified time.";
    case "llm_timeout":
      return "LLM ranking timed out. Candidates are sorted by modified time. Increase UNIFLO_SEMANTIC_RERANK_TIMEOUT_S and restart if needed.";
    case "json_parse_failed":
      return "AI 排序结果无法解析，已改用路径/摘要智能匹配排序。";
    case "llm_error_empty":
      return "大模型未返回可用正文（常见于思考模式占满 token）。已按修改时间展示粗筛结果；可在设置中换非思考模型或检查 API 配额后重试。";
    case "expand_empty":
      return "关键词发散未返回内容，粗筛仅使用您输入的原词。";
    default:
      if (code.startsWith("llm_error:")) {
        return `Ranking request failed: ${code.slice("llm_error:".length)}. Falling back to modified-time sorting.`;
      }
      return `Semantic search note: ${code}`;
  }
}

const TAGS = ["All", "Images", "Videos", "Documents", "Audio", "Last 7 days", "Last year"] as const;
type TagFilter = (typeof TAGS)[number];

function matchesTag(hit: WorkspaceSearchHit, tag: TagFilter): boolean {
  if (tag === "All") return true;
  if (tag === "Images")
    return /\.(png|jpe?g|gif|webp|bmp|svg|heic)$/i.test(hit.name);
  if (tag === "Videos") return /\.(mp4|mov|mkv|avi|webm|m4v)$/i.test(hit.name);
  if (tag === "Documents")
    return /\.(pdf|docx?|txt|md|xlsx?|pptx?|csv|rtf)$/i.test(hit.name);
  if (tag === "Audio") return /\.(mp3|wav|m4a|flac|aac|ogg)$/i.test(hit.name);
  const now = Date.now() / 1000;
  if (tag === "Last 7 days") return now - hit.mtime < 7 * 24 * 3600;
  if (tag === "Last year") {
    const d = new Date(hit.mtime * 1000);
    const y = new Date().getFullYear() - 1;
    return d.getFullYear() === y;
  }
  return true;
}

export function SmartSearch({
  onSelectHit,
  onSummarizeHit,
}: {
  onSelectHit?: (hit: WorkspaceSearchHit, rootId: string) => void;
  onSummarizeHit?: (hit: WorkspaceSearchHit, rootId: string) => void;
}) {
  const { recentSearches, addRecentSearch, removeRecentSearch, clearRecentSearches } = useAppState();
  const { roots, rootsLoad, refetchRoots } = useWorkspaceRoots();
  const [rootId, setRootId] = useState<string>(() => loadRootId());
  const [searchScope, setSearchScope] = useState<"file" | "path">("file");
  const [searchStyle, setSearchStyle] = useState<"auto" | "substring" | "glob">("auto");
  const [q, setQ] = useState("");
  const [active, setActive] = useState<TagFilter>("All");
  const [hits, setHits] = useState<WorkspaceSearchHit[]>([]);
  const [truncated, setTruncated] = useState(false);
  const [scanned, setScanned] = useState(0);
  const [searched, setSearched] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [useSemantic, setUseSemantic] = useState(true);
  const [semanticWarning, setSemanticWarning] = useState<string | null>(null);
  const [rankedByAi, setRankedByAi] = useState(false);
  const [candidateCount, setCandidateCount] = useState<number | null>(null);
  const [includeLarge, setIncludeLarge] = useState(false);
  const [commonDirsOnly, setCommonDirsOnly] = useState(false);
  const [semanticExtChip, setSemanticExtChip] = useState<SemanticExtChip>("none");
  const [semanticLiteral, setSemanticLiteral] = useState(false);
  const [coarseExpansion, setCoarseExpansion] = useState<string[] | null>(null);
  const [coarseExpansionWarning, setCoarseExpansionWarning] = useState<string | null>(null);
  const [rankingPhase, setRankingPhase] = useState(false);
  const [workPhase, setWorkPhase] = useState<SearchWorkPhase>("idle");
  const [elapsedSec, setElapsedSec] = useState(0);
  const searchAbortRef = useRef<AbortController | null>(null);

  const searchableRoots = useMemo(
    () =>
      roots.filter(
        (r) =>
          (r.source ?? "builtin") === "builtin" ||
          (r.source === "extra" && r.available !== false),
      ),
    [roots],
  );

  /** Use server roots when available, including mounted drives; fallback to builtins on failure. */
  const searchScopeRoots = useMemo(() => {
    if (searchableRoots.length > 0) return searchableRoots;
    if (rootsLoad === "pending") return [];
    return FALLBACK_BUILTIN_ROOTS;
  }, [searchableRoots, rootsLoad]);

  const filtered = useMemo(
    () => hits.filter((h) => matchesTag(h, active)),
    [hits, active],
  );

  /** After AI ranking, highlight the first list item as the most likely match. */
  const topPick = useMemo(() => {
    if (!rankedByAi || !useSemantic || filtered.length === 0) return null;
    return filtered[0]!;
  }, [rankedByAi, useSemantic, filtered]);

  const listWithoutTopPick = useMemo(() => {
    if (topPick) return filtered.slice(1);
    return filtered;
  }, [topPick, filtered]);

  const topPickRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const valid = searchScopeRoots.some((x) => x.id === rootId);
    if (valid) return;
    if (!searchScopeRoots.length) return;
    const fb =
      searchScopeRoots.find((r) => r.id === "workspace")?.id ?? searchScopeRoots[0]!.id;
    setRootId(fb);
    try {
      localStorage.setItem(ROOT_ID_KEY, fb);
    } catch {
      /* ignore */
    }
  }, [searchScopeRoots, rootId]);

  useEffect(() => {
    if (!loading) {
      setElapsedSec(0);
      return;
    }
    const t0 = Date.now();
    setElapsedSec(0);
    const id = setInterval(() => setElapsedSec(Math.floor((Date.now() - t0) / 1000)), 400);
    return () => clearInterval(id);
  }, [loading]);

  useEffect(() => {
    if (loading || !topPick) return;
    topPickRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [loading, topPick]);

  const setSearchRoot = (id: string) => {
    setRootId(id);
    try {
      localStorage.setItem(ROOT_ID_KEY, id);
    } catch {
      /* ignore */
    }
  };

  const run = async () => {
    const term = q.trim();
    if (!term) {
      setError("Enter a keyword");
      return;
    }
    searchAbortRef.current?.abort();
    const ac = new AbortController();
    searchAbortRef.current = ac;
    setLoading(true);
    setRankingPhase(false);
    setWorkPhase(useSemantic ? "semantic_coarse" : "keyword_scan");
    setError(null);
    setSearched(true);
    setSemanticWarning(null);
    setRankedByAi(false);
    setCandidateCount(null);
    setCoarseExpansion(null);
    setCoarseExpansionWarning(null);
    try {
      addRecentSearch(term);
      if (useSemantic) {
        setWorkPhase("semantic_coarse");
        const sem = await runWorkspaceSemanticSearch(term, rootId, {
          scope: searchScope,
          style: searchStyle,
          includeLarge,
          commonDirsOnly,
          exts: extsForSemanticChip(semanticExtChip),
          semanticLiteral,
          signal: ac.signal,
        });
        if (ac.signal.aborted) return;
        setRankingPhase(Boolean(sem.candidateCount && sem.candidateCount > 0 && !sem.rankedByAi));
        setHits(sem.hits);
        setTruncated(sem.truncated);
        setScanned(sem.scanned);
        setCandidateCount(sem.candidateCount);
        setCoarseExpansion(sem.coarseExpansion);
        setCoarseExpansionWarning(sem.coarseExpansionWarning);
        setSemanticWarning(sem.semanticWarning);
        setRankedByAi(sem.rankedByAi);
      } else {
        const res = await fetchWorkspaceSearch(term, rootId, {
          scope: searchScope,
          style: searchStyle,
          semantic: false,
          signal: ac.signal,
        });
        if (ac.signal.aborted) return;
        setHits(res.data);
        setTruncated(res.truncated);
        setScanned(res.scanned);
      }
    } catch (e) {
      if (
        (typeof DOMException !== "undefined" && e instanceof DOMException && e.name === "AbortError") ||
        (e instanceof Error && e.name === "AbortError")
      ) {
        return;
      }
      setError(e instanceof Error ? e.message : String(e));
      setHits([]);
    } finally {
      setLoading(false);
      setRankingPhase(false);
      setWorkPhase("idle");
      searchAbortRef.current = null;
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <h1 className="text-2xl font-bold text-ink dark:text-white">UniFlo Search</h1>

      <details className="rounded-xl border border-surface-border bg-surface-card/50 px-4 py-2 text-sm text-ink-muted dark:bg-ink/50">
        <summary className="cursor-pointer select-none font-medium text-ink dark:text-slate-100">
          Trying to find one file with a fuzzy description?
        </summary>
        <ol className="mt-3 list-decimal space-y-2 pl-5 text-xs leading-relaxed">
          <li>
            Keep <strong className="text-ink dark:text-slate-200">Semantic search</strong> on, then choose the <strong>search scope</strong> where the file is most likely located.
          </li>
          <li>
            Describe it in one sentence with <strong>unique clues</strong>: time, course name, format, tech stack, and so on. Leave original-terms-only off so the model can infer common English terms and abbreviations.
          </li>
          <li>
            After searching, check the <strong>Top pick</strong> card, score, and reason. If it is wrong, refine the description or switch the type chip.
          </li>
        </ol>
      </details>

      {rootsLoad === "err" && (
        <div className="rounded-xl border border-warn/30 bg-warn/5 px-4 py-3 text-sm text-ink">
          <p>
            The backend is unavailable, so only built-in scopes are shown. Start <code className="text-ink">uniflo serve</code> and click Retry to load mounted drives and all scopes.
          </p>
          <details className="mt-2 text-xs text-ink-muted">
            <summary className="cursor-pointer select-none font-medium text-brand hover:underline">
              Still failing? Check proxy and deployment
            </summary>
            <ul className="mt-2 list-disc space-y-1 pl-4">
              <li>
                Development: set this in the repository root <code className="text-ink">.env</code>:{" "}
                <code className="text-ink">VITE_API_PROXY_TARGET=http://127.0.0.1:8900</code>, then restart dev.
              </li>
              <li>
                Static deployment: set <code className="text-ink">VITE_API_BASE_URL</code> to the API URL at build time
              </li>
            </ul>
          </details>
          <button
            type="button"
            onClick={() => void refetchRoots()}
            className="mt-3 rounded-lg border border-brand/40 bg-brand/10 px-3 py-1.5 text-xs font-semibold text-brand hover:bg-brand/15"
          >
            Retry loading roots
          </button>
        </div>
      )}

      <label className="flex flex-col gap-1 sm:flex-row sm:items-center sm:gap-3">
        <span className="shrink-0 text-sm font-medium text-ink dark:text-slate-100">Search scope</span>
        <select
          value={rootId}
          onChange={(e) => setSearchRoot(e.target.value)}
          className="min-w-0 flex-1 rounded-xl border border-surface-border bg-white px-3 py-2 text-sm text-ink outline-none dark:bg-ink dark:text-slate-100"
        >
          {rootsLoad === "pending" && searchScopeRoots.length === 0 ? (
            <option value={rootId}>Loading...</option>
          ) : searchScopeRoots.length === 0 ? (
            <option value="workspace">No available scopes</option>
          ) : (
            searchScopeRoots.map((r) => (
              <option key={r.id} value={r.id}>
                {r.label}
              </option>
            ))
          )}
        </select>
      </label>

      <div className="flex flex-col gap-3 rounded-xl border border-surface-border bg-white p-3 shadow-sm dark:bg-ink sm:flex-row sm:items-center">
        <label className="flex min-w-0 flex-1 flex-col gap-1 sm:max-w-xs">
          <span className="text-xs font-medium text-ink-muted">Match scope</span>
          <select
            value={searchScope}
            onChange={(e) => setSearchScope(e.target.value as "file" | "path")}
            className="rounded-lg border border-surface-border bg-surface-card/60 px-2 py-1.5 text-sm text-ink outline-none dark:text-slate-100"
          >
            <option value="file">File name only</option>
            <option value="path">Full relative path, including folders</option>
          </select>
        </label>
        <label className="flex min-w-0 flex-1 flex-col gap-1 sm:max-w-xs">
          <span className="text-xs font-medium text-ink-muted">Match mode</span>
          <select
            value={searchStyle}
            onChange={(e) => setSearchStyle(e.target.value as "auto" | "substring" | "glob")}
            className="rounded-lg border border-surface-border bg-surface-card/60 px-2 py-1.5 text-sm text-ink outline-none dark:text-slate-100"
          >
            <option value="auto">Auto (use glob when *?[] is present)</option>
            <option value="substring">Substring / multi-word only, no glob</option>
            <option value="glob">Always use glob</option>
          </select>
        </label>
      </div>

      <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-surface-border bg-surface-card/40 px-3 py-2.5 dark:bg-ink/40">
        <input
          type="checkbox"
          className="mt-0.5"
          checked={useSemantic}
          onChange={(e) => setUseSemantic(e.target.checked)}
        />
        <span className="text-sm text-ink dark:text-slate-100">
          <span className="font-medium">Semantic search (on by default)</span>
          <span className="block text-xs text-ink-muted">
            Best for natural-language file lookup. When off, search uses literal keywords or glob matching. Candidates are listed first, then ranked with AI.
          </span>
        </span>
      </label>

      {useSemantic && (
        <div className="space-y-2 rounded-xl border border-surface-border bg-surface-card/30 px-3 py-3 dark:bg-ink/30">
          <p className="text-xs font-medium text-ink-muted">Semantic search options</p>
          <label className="flex cursor-pointer items-center gap-2 text-sm text-ink dark:text-slate-100">
            <input
              type="checkbox"
              checked={semanticLiteral}
              onChange={(e) => setSemanticLiteral(e.target.checked)}
            />
            Use original terms only (disables LLM keyword expansion)
          </label>
          <label className="flex cursor-pointer items-center gap-2 text-sm text-ink dark:text-slate-100">
            <input
              type="checkbox"
              checked={commonDirsOnly}
              onChange={(e) => setCommonDirsOnly(e.target.checked)}
            />
            Search common subfolders only when Home is the root
          </label>
          <label className="flex cursor-pointer items-center gap-2 text-sm text-ink dark:text-slate-100">
            <input
              type="checkbox"
              checked={includeLarge}
              onChange={(e) => setIncludeLarge(e.target.checked)}
            />
            Include files larger than 50 MB
          </label>
          <div className="flex flex-wrap gap-2 pt-1">
            <span className="w-full text-xs text-ink-muted">File type</span>
            {(
              [
                { id: "none" as const, label: "AllType" },
                { id: "docs" as const, label: "Documents" },
                { id: "sheets" as const, label: "Spreadsheets" },
                { id: "pdf" as const, label: "PDF" },
              ] as const
            ).map(({ id, label }) => (
              <button
                key={id}
                type="button"
                onClick={() => setSemanticExtChip(id)}
                className={
                  semanticExtChip === id
                    ? "rounded-full bg-brand px-3 py-1 text-xs font-semibold text-white"
                    : "rounded-full border border-surface-border bg-white px-3 py-1 text-xs text-ink-muted hover:border-brand/40 dark:bg-ink"
                }
              >
                {label}
              </button>
            ))}
          </div>
        </div>
      )}

        <div className="flex flex-wrap items-center gap-2">
          <span className="w-full text-xs font-medium text-ink-muted sm:w-auto">Examples (click to fill)</span>
          <button
            type="button"
            className="rounded-full border border-surface-border bg-white px-3 py-1 text-xs text-ink-muted hover:border-brand/50 dark:bg-ink"
            onClick={() => {
              setUseSemantic(true);
              setSemanticLiteral(false);
              setQ("database notes from last semester, probably a pdf");
            }}
          >
            Fuzzy: database notes pdf
          </button>
          <button
            type="button"
            className="rounded-full border border-surface-border bg-white px-3 py-1 text-xs text-ink-muted hover:border-brand/50 dark:bg-ink"
            onClick={() => {
              setUseSemantic(true);
              setSemanticLiteral(false);
              setQ("that docker compose intro document");
            }}
          >
            Fuzzy: docker document
          </button>
        </div>

      <div className="flex items-center gap-2 rounded-full border border-surface-border bg-white px-3 py-2 shadow-sm dark:bg-ink">
        <span className="pl-1 text-ink-muted">🔍</span>
        <input
          className="min-w-0 flex-1 bg-transparent text-sm outline-none dark:text-white"
          placeholder={
            useSemantic
              ? "Describe it naturally, e.g. MySQL beginner notes from last semester, that docker md..."
              : "File name or path keywords. Use spaces for multiple terms, e.g. *.pdf, report *"
          }
          value={q}
          onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => {
            if (e.key !== "Enter") return;
            if (isImeComposingKeyEvent(e)) return;
            void run();
          }}
        />
        <button type="button" className="text-ink-muted hover:text-brand" onClick={() => setQ("")}>
          ✕
        </button>
        <button
          type="button"
          className="btn-brand !py-2"
          disabled={loading}
          onClick={() => void run()}
        >
          {loading ? (rankingPhase ? "AI ranking..." : "Processing...") : "Search"}
        </button>
        {loading ? (
          <button
            type="button"
            className="rounded-full border border-surface-border px-3 py-2 text-xs font-medium text-ink-muted transition hover:border-danger/40 hover:text-danger dark:border-night-border dark:text-onDark/70"
            onClick={() => searchAbortRef.current?.abort()}
          >
            Stop
          </button>
        ) : null}
      </div>

      {loading && workPhase !== "idle" ? (
        <div
          className="rounded-xl border border-surface-border border-l-4 border-l-brand bg-surface-card/90 px-4 py-3 shadow-sm dark:bg-ink/80"
          role="status"
          aria-live="polite"
          aria-busy="true"
        >
          <p className="flex items-center gap-2 text-xs font-semibold text-ink dark:text-slate-100">
            <span className="inline-block h-2 w-2 shrink-0 rounded-full bg-brand animate-pulse" aria-hidden />
            <span>
              Current task
              {elapsedSec > 0 ? (
                <span className="ml-2 font-normal text-ink-muted">· elapsed {elapsedSec}s</span>
              ) : null}
            </span>
          </p>
          <p className="mt-1 text-sm font-medium text-ink dark:text-slate-100">
            {workPhaseLabel(workPhase).title}
          </p>
          <p className="mt-1.5 text-xs leading-relaxed text-ink-muted">{workPhaseLabel(workPhase).detail}</p>
        </div>
      ) : null}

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
      </div>

      {error && (
        <p className="rounded-xl border border-danger/30 bg-danger/5 px-4 py-2 text-sm text-danger">
          {error}
        </p>
      )}

      {semanticWarning && (
        <p className="rounded-xl border border-warn/30 bg-warn/5 px-4 py-2 text-xs text-ink-muted">
          {formatSemanticSearchWarning(semanticWarning)}
        </p>
      )}

      {useSemantic && coarseExpansion != null && coarseExpansion.length > 0 && searched && !loading && (
        <p className="rounded-xl border border-brand/20 bg-brand/5 px-3 py-2 text-xs text-ink-muted">
          <span className="font-medium text-ink dark:text-slate-200">Prefilter expansion terms </span>
          {coarseExpansion.join(" · ")}
          {coarseExpansionWarning ? (
            <span className="mt-1 block text-warn">Note: {formatCoarseExpansionWarning(coarseExpansionWarning)}</span>
          ) : null}
        </p>
      )}

      {useSemantic && candidateCount != null && searched && !loading && (
        <p className="text-xs text-ink-muted">
          Candidates {candidateCount}
          {rankedByAi ? " · ranked by LLM" : ""}
        </p>
      )}

      <p className="text-sm text-ink-muted">
        {searched && !loading
          ? `Total ${filtered.length} after filters · raw hits ${hits.length} · scanned ${scanned} files${
              truncated
                ? useSemantic
                  ? " (prefilter candidate limit reached; disk scan may be incomplete)"
                  : " (truncated by per-request result limit)"
                : ""
            }`
          : "Enter keywords, then click Search"}
      </p>

      {searched && !loading && filtered.length === 0 && !error && (
        <div className="rounded-2xl border border-dashed border-surface-border bg-surface-card/40 px-6 py-10 text-center text-sm text-ink-muted">
          No matches. Try shorter keywords or browse local folders in File Hub.
        </div>
      )}

      {topPick && !loading ? (
        <div
          ref={topPickRef}
          className="rounded-2xl border-2 border-brand/40 bg-brand/5 p-4 shadow-sm dark:bg-brand/10"
        >
          <p className="text-xs font-semibold uppercase tracking-wide text-brand">Top pick · most likely match</p>
          <p className="mt-2 text-base font-semibold text-ink dark:text-slate-100">
            {topPick.name}
            {typeof topPick.relevance_score === "number" ? (
              <span className="ml-2 text-sm font-normal text-brand"> · {topPick.relevance_score}/10</span>
            ) : null}
          </p>
          <p className="mt-1 break-all font-mono text-xs text-ink-muted">{topPick.path}</p>
          {topPick.reason ? (
            <p className="mt-2 text-sm text-ink dark:text-slate-200">{topPick.reason}</p>
          ) : null}
          <div className="mt-3 flex flex-wrap gap-2">
            <button
              type="button"
              className="rounded-lg border border-brand/30 bg-white px-3 py-1.5 text-xs font-medium text-brand hover:bg-brand/10 dark:bg-ink"
              onClick={() => {
                void navigator.clipboard.writeText(topPick.path).catch(() => {
                  /* ignore */
                });
              }}
            >
              Copy relative path
            </button>
            {onSelectHit ? (
              <button
                type="button"
                className="rounded-lg border border-surface-border bg-white px-3 py-1.5 text-xs font-medium text-ink-muted hover:border-brand hover:text-brand dark:bg-ink"
                onClick={() => onSelectHit(topPick, rootId)}
              >
                Select
              </button>
            ) : null}
            {onSummarizeHit ? (
              <button
                type="button"
                className="rounded-lg border border-brand/30 bg-white px-3 py-1.5 text-xs font-medium text-brand hover:bg-brand/10 dark:bg-ink"
                onClick={() => onSummarizeHit(topPick, rootId)}
              >
                Summarize
              </button>
            ) : null}
          </div>
        </div>
      ) : null}

      {listWithoutTopPick.length > 0 ? (
        <ul className="space-y-2 rounded-2xl border border-surface-border bg-white p-3 dark:bg-ink">
          {listWithoutTopPick.map((h) => (
            <li
              key={`${h.path}::${h.name}::${h.mtime}`}
              className="rounded-xl border border-surface-border/60 bg-surface-card/40 px-3 py-2 text-sm"
            >
              <p className="font-medium text-ink dark:text-slate-100">
                {h.name}
                {typeof h.relevance_score === "number" ? (
                  <span className="ml-2 text-xs font-normal text-brand"> · {h.relevance_score}/10</span>
                ) : null}
              </p>
              <p className="break-all text-xs text-ink-muted" title={h.reason || undefined}>
                {h.path}
              </p>
              {h.reason ? (
                <p className="mt-1 text-xs text-ink-muted/90" title={h.reason}>
                  {h.reason}
                </p>
              ) : null}
              {(onSelectHit || onSummarizeHit) ? (
                <div className="mt-2 flex flex-wrap gap-2">
                  {onSelectHit ? (
                    <button
                      type="button"
                      className="rounded-lg border border-surface-border px-2 py-1 text-xs font-semibold text-ink-muted hover:border-brand hover:text-brand"
                      onClick={() => onSelectHit(h, rootId)}
                    >
                      Select
                    </button>
                  ) : null}
                  {onSummarizeHit ? (
                    <button
                      type="button"
                      className="rounded-lg border border-brand/30 px-2 py-1 text-xs font-semibold text-brand hover:bg-brand/5"
                      onClick={() => onSummarizeHit(h, rootId)}
                    >
                      Summarize
                    </button>
                  ) : null}
                </div>
              ) : null}
            </li>
          ))}
        </ul>
      ) : null}

      <section>
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-ink-muted">Recent searches</h2>
          {recentSearches.length > 0 ? (
            <button
              type="button"
              className="shrink-0 text-xs font-medium text-ink-muted hover:text-danger"
              onClick={() => {
                if (typeof window !== "undefined" && !window.confirm("Clear all recent searches?")) return;
                clearRecentSearches();
              }}
            >
              Clear all
            </button>
          ) : null}
        </div>
        {recentSearches.length === 0 ? (
          <p className="text-xs text-ink-muted">No history yet</p>
        ) : (
          <div className="flex flex-wrap gap-2">
            {recentSearches.map((s, idx) => (
              <div
                key={`recent-${idx}-${s.slice(0, 24)}`}
                className="group relative inline-flex max-w-full items-stretch rounded-full border border-surface-border bg-surface-card"
              >
                <button
                  type="button"
                  className="max-w-[min(100%,14rem)] truncate rounded-l-full py-1.5 pl-3 pr-1 text-left text-xs font-medium text-ink hover:bg-surface-card/80 dark:hover:bg-ink/80"
                  title={s}
                  onClick={() => setQ(s)}
                >
                  {s}
                </button>
                <button
                  type="button"
                  className="flex shrink-0 items-center rounded-r-full border-l border-surface-border/60 px-2 text-ink-muted hover:bg-danger/10 hover:text-danger"
                  aria-label={`Delete「${s.length > 20 ? `${s.slice(0, 20)}…` : s}」`}
                  onClick={(e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    removeRecentSearch(s);
                  }}
                >
                  <span className="text-xs leading-none" aria-hidden>
                    ✕
                  </span>
                </button>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
