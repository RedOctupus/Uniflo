import { useEffect, useMemo, useRef, useState } from "react";
import { useAppState } from "@/context/AppState";
import {
  fetchWorkspaceSearch,
  fetchWorkspaceSemanticRank,
  type WorkspaceSearchHit,
} from "@/lib/api";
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

/** 搜索进行中时展示的后端工作阶段（由前端按请求步骤切换，非流式 token 级） */
type SearchWorkPhase = "idle" | "keyword_scan" | "semantic_coarse" | "semantic_llm";

function workPhaseLabel(phase: SearchWorkPhase): { title: string; detail: string } {
  switch (phase) {
    case "keyword_scan":
      return {
        title: "关键词检索",
        detail:
          "后端正在遍历目录中的文件，并按你选的「文件名 / 路径」规则做子串或通配匹配。此步骤不调用大模型。",
      };
    case "semantic_coarse":
      return {
        title: "语义粗筛（关键词 + 磁盘）",
        detail:
          "若已配置大模型：先由模型把自然语言发散成更可能出现在路径/文件名里的技术词（如「数据库」→ mysql、postgresql），再扫描磁盘做 OR 子串匹配；未配置或未勾选发散时仅用你输入的原词。",
      };
    case "semantic_llm":
      return {
        title: "大模型排序",
        detail:
          "后端正在读取至多 30 个候选文件的前几百字节片段，并调用大模型根据路径与片段生成相关度分数和简短理由；通常需数秒，超时会自动降级为按修改时间排序。",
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
    return "关键词发散超时，已仅用你输入的原词做粗筛。可在环境变量 UNIFLO_SEMANTIC_EXPAND_TIMEOUT_S（秒，默认 30）调高后重启。";
  }
  return code;
}

function formatSemanticSearchWarning(code: string): string {
  switch (code) {
    case "fallback":
      return "AI 排序不可用，已按修改时间展示候选文件。";
    case "llm_timeout":
      return "大模型排序等待超时，已改为按修改时间展示候选。若网络或模型较慢，可在运行 serve 的环境设置 UNIFLO_SEMANTIC_RERANK_TIMEOUT_S（秒，默认 75）后重启。";
    case "json_parse_failed":
      return "大模型返回的排序结果无法解析，已降级为按修改时间排序。";
    default:
      if (code.startsWith("llm_error:")) {
        return `排序请求失败：${code.slice("llm_error:".length)}。已降级为按修改时间排序。`;
      }
      return `语义检索提示：${code}`;
  }
}

const TAGS = ["全部", "图片", "视频", "文档", "音频", "近7天", "去年"] as const;
type TagFilter = (typeof TAGS)[number];

function matchesTag(hit: WorkspaceSearchHit, tag: TagFilter): boolean {
  if (tag === "全部") return true;
  if (tag === "图片")
    return /\.(png|jpe?g|gif|webp|bmp|svg|heic)$/i.test(hit.name);
  if (tag === "视频") return /\.(mp4|mov|mkv|avi|webm|m4v)$/i.test(hit.name);
  if (tag === "文档")
    return /\.(pdf|docx?|txt|md|xlsx?|pptx?|csv|rtf)$/i.test(hit.name);
  if (tag === "音频") return /\.(mp3|wav|m4a|flac|aac|ogg)$/i.test(hit.name);
  const now = Date.now() / 1000;
  if (tag === "近7天") return now - hit.mtime < 7 * 24 * 3600;
  if (tag === "去年") {
    const d = new Date(hit.mtime * 1000);
    const y = new Date().getFullYear() - 1;
    return d.getFullYear() === y;
  }
  return true;
}

export function SmartSearch() {
  const { recentSearches, addRecentSearch, removeRecentSearch, clearRecentSearches } = useAppState();
  const { roots, rootsLoad, refetchRoots } = useWorkspaceRoots();
  const [rootId, setRootId] = useState<string>(() => loadRootId());
  const [searchScope, setSearchScope] = useState<"file" | "path">("file");
  const [searchStyle, setSearchStyle] = useState<"auto" | "substring" | "glob">("auto");
  const [q, setQ] = useState("");
  const [active, setActive] = useState<TagFilter>("全部");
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

  /** 有 API 结果用服务端（含挂载盘）；仅在请求中且无数据时为空；失败或空响应用内置四项 */
  const searchScopeRoots = useMemo(() => {
    if (searchableRoots.length > 0) return searchableRoots;
    if (rootsLoad === "pending") return [];
    return FALLBACK_BUILTIN_ROOTS;
  }, [searchableRoots, rootsLoad]);

  const filtered = useMemo(
    () => hits.filter((h) => matchesTag(h, active)),
    [hits, active],
  );

  /** AI 排序完成后，把列表第一条视为「最可能的那一个」单独突出 */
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
      setError("请输入关键词");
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
        const quick = await fetchWorkspaceSearch(term, rootId, {
          scope: searchScope,
          style: searchStyle,
          semantic: true,
          semanticQuick: true,
          includeLarge,
          commonDirsOnly,
          exts: extsForSemanticChip(semanticExtChip),
          semanticLiteral,
          signal: ac.signal,
        });
        if (ac.signal.aborted) return;
        setHits(quick.data);
        setTruncated(quick.truncated);
        setScanned(quick.scanned);
        setCandidateCount(typeof quick.candidate_count === "number" ? quick.candidate_count : null);
        if (Array.isArray(quick.semantic_expansion) && quick.semantic_expansion.length > 0) {
          setCoarseExpansion(quick.semantic_expansion);
        } else {
          setCoarseExpansion(null);
        }
        setCoarseExpansionWarning(
          typeof quick.semantic_expansion_warning === "string"
            ? quick.semantic_expansion_warning
            : null,
        );
        if (quick.semantic_warning) {
          setSemanticWarning(quick.semantic_warning);
        }
        setRankedByAi(false);
        if (quick.rank_pending && quick.candidates?.length) {
          setWorkPhase("semantic_llm");
          setRankingPhase(true);
          const ranked = await fetchWorkspaceSemanticRank(term, rootId, quick.candidates, {
            signal: ac.signal,
          });
          if (ac.signal.aborted) return;
          setHits(ranked.data);
          setRankedByAi(Boolean(ranked.ranked_by_ai));
          if (ranked.semantic_warning) {
            setSemanticWarning(ranked.semantic_warning);
          }
        }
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
      <h1 className="text-2xl font-bold text-ink dark:text-white">智能搜索</h1>

      <p className="rounded-xl border border-surface-border bg-surface-card/80 px-4 py-3 text-sm text-ink-muted">
        在选定<strong className="text-ink dark:text-white"> 浏览根目录 </strong>
        下检索文件：<strong className="text-ink dark:text-white">仅文件名</strong>或
        <strong className="text-ink dark:text-white"> 含路径 </strong>
        子串；多个词用空格分开表示<strong className="text-ink dark:text-white"> 同时包含 </strong>
        （顺序不限）；含 <code className="text-ink">* ? []</code> 时可通配。
        勾选<strong className="text-ink dark:text-white"> 语义检索 </strong>
        时，先在常见文档类型中<strong className="text-ink dark:text-white"> 粗筛候选 </strong>
        ：已配置大模型时会先把说法<strong className="text-ink dark:text-white"> 发散成路径里常见的技术词 </strong>
        （如「数据库」联想 mysql、SQL 等）再扫盘；也可勾选「仅原词」关闭发散。随后读取文件头并由大模型排序；失败时保留列表并按修改时间排序。
      </p>

      <details className="rounded-xl border border-surface-border bg-surface-card/50 px-4 py-2 text-sm text-ink-muted dark:bg-ink/50">
        <summary className="cursor-pointer select-none font-medium text-ink dark:text-slate-100">
          想用模糊说法找到「某一个」文件？
        </summary>
        <ol className="mt-3 list-decimal space-y-2 pl-5 text-xs leading-relaxed">
          <li>
            保持勾选<strong className="text-ink dark:text-slate-200"> 语义检索 </strong>（默认已开），并选好<strong>搜索范围</strong>（文件最可能在哪个根目录）。
          </li>
          <li>
            用一句话描述，尽量带<strong>独有线索</strong>：时间、课程名、格式（pdf/md）、技术栈等；不要勾「仅按原词粗筛」，以便联想路径里常见的英文/缩写。
          </li>
          <li>
            搜索结束后看<strong>首推</strong>卡片与分数/理由；不对就改描述或换类型芯片再搜。
          </li>
        </ol>
      </details>

      {rootsLoad === "err" && (
        <div className="rounded-xl border border-warn/30 bg-warn/5 px-4 py-3 text-sm text-ink">
          <p>
            连不上后端，搜索范围暂时只有内置四项；启动 <code className="text-ink">uniflo serve</code> 后点「重试」可加载挂载盘等完整选项。
          </p>
          <details className="mt-2 text-xs text-ink-muted">
            <summary className="cursor-pointer select-none font-medium text-brand hover:underline">
              仍失败？检查代理与部署
            </summary>
            <ul className="mt-2 list-disc space-y-1 pl-4">
              <li>
                开发：仓库根 <code className="text-ink">.env</code> 中{" "}
                <code className="text-ink">VITE_API_PROXY_TARGET=http://127.0.0.1:8900</code>，重启 dev
              </li>
              <li>
                静态部署：构建时 <code className="text-ink">VITE_API_BASE_URL</code> 指向 API
              </li>
            </ul>
          </details>
          <button
            type="button"
            onClick={() => void refetchRoots()}
            className="mt-3 rounded-lg border border-brand/40 bg-brand/10 px-3 py-1.5 text-xs font-semibold text-brand hover:bg-brand/15"
          >
            重试获取根目录
          </button>
        </div>
      )}

      <label className="flex flex-col gap-1 sm:flex-row sm:items-center sm:gap-3">
        <span className="shrink-0 text-sm font-medium text-ink dark:text-slate-100">搜索范围</span>
        <select
          value={rootId}
          onChange={(e) => setSearchRoot(e.target.value)}
          className="min-w-0 flex-1 rounded-xl border border-surface-border bg-white px-3 py-2 text-sm text-ink outline-none dark:bg-ink dark:text-slate-100"
        >
          {rootsLoad === "pending" && searchScopeRoots.length === 0 ? (
            <option value={rootId}>加载中…</option>
          ) : searchScopeRoots.length === 0 ? (
            <option value="workspace">无可用范围</option>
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
          <span className="text-xs font-medium text-ink-muted">匹配范围</span>
          <select
            value={searchScope}
            onChange={(e) => setSearchScope(e.target.value as "file" | "path")}
            className="rounded-lg border border-surface-border bg-surface-card/60 px-2 py-1.5 text-sm text-ink outline-none dark:text-slate-100"
          >
            <option value="file">仅文件名</option>
            <option value="path">完整相对路径（含文件夹）</option>
          </select>
        </label>
        <label className="flex min-w-0 flex-1 flex-col gap-1 sm:max-w-xs">
          <span className="text-xs font-medium text-ink-muted">匹配方式</span>
          <select
            value={searchStyle}
            onChange={(e) => setSearchStyle(e.target.value as "auto" | "substring" | "glob")}
            className="rounded-lg border border-surface-border bg-surface-card/60 px-2 py-1.5 text-sm text-ink outline-none dark:text-slate-100"
          >
            <option value="auto">自动（有 *?[] 时用通配）</option>
            <option value="substring">仅子串 / 多词（不用通配）</option>
            <option value="glob">始终按通配符</option>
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
          <span className="font-medium">语义检索（默认开启）</span>
          <span className="block text-xs text-ink-muted">
            适合用自然语言找文件；关闭后则按字面关键词 / 通配搜索。先列出候选再 AI 排序（约数秒）。
          </span>
        </span>
      </label>

      {useSemantic && (
        <div className="space-y-2 rounded-xl border border-surface-border bg-surface-card/30 px-3 py-3 dark:bg-ink/30">
          <p className="text-xs font-medium text-ink-muted">语义检索选项</p>
          <label className="flex cursor-pointer items-center gap-2 text-sm text-ink dark:text-slate-100">
            <input
              type="checkbox"
              checked={semanticLiteral}
              onChange={(e) => setSemanticLiteral(e.target.checked)}
            />
            仅按原词粗筛（关闭大模型关键词发散，适合文件名里就有原词时）
          </label>
          <label className="flex cursor-pointer items-center gap-2 text-sm text-ink dark:text-slate-100">
            <input
              type="checkbox"
              checked={commonDirsOnly}
              onChange={(e) => setCommonDirsOnly(e.target.checked)}
            />
            仅搜索常用子目录（仅当家目录为搜索根时：桌面、文档、下载等）
          </label>
          <label className="flex cursor-pointer items-center gap-2 text-sm text-ink dark:text-slate-100">
            <input
              type="checkbox"
              checked={includeLarge}
              onChange={(e) => setIncludeLarge(e.target.checked)}
            />
            包含大于 50MB 的文件
          </label>
          <div className="flex flex-wrap gap-2 pt-1">
            <span className="w-full text-xs text-ink-muted">文件类型（可多选其一）</span>
            {(
              [
                { id: "none" as const, label: "全部类型" },
                { id: "docs" as const, label: "文档" },
                { id: "sheets" as const, label: "表格" },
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
          <span className="w-full text-xs font-medium text-ink-muted sm:w-auto">示例（点一下填入）</span>
          <button
            type="button"
            className="rounded-full border border-surface-border bg-white px-3 py-1 text-xs text-ink-muted hover:border-brand/50 dark:bg-ink"
            onClick={() => {
              setUseSemantic(true);
              setSemanticLiteral(false);
              setQ("上学期整理的数据库笔记，应该是 pdf");
            }}
          >
            模糊：数据库笔记 pdf
          </button>
          <button
            type="button"
            className="rounded-full border border-surface-border bg-white px-3 py-1 text-xs text-ink-muted hover:border-brand/50 dark:bg-ink"
            onClick={() => {
              setUseSemantic(true);
              setSemanticLiteral(false);
              setQ("docker compose 入门那份文档");
            }}
          >
            模糊：docker 文档
          </button>
        </div>

      <div className="flex items-center gap-2 rounded-full border border-surface-border bg-white px-3 py-2 shadow-sm dark:bg-ink">
        <span className="pl-1 text-ink-muted">🔍</span>
        <input
          className="min-w-0 flex-1 bg-transparent text-sm outline-none dark:text-white"
          placeholder={
            useSemantic
              ? "用自然语言描述，例如：上学期的 MySQL 入门笔记、docker 那份 md…"
              : "文件名或路径关键词，空格分多词；如 *.pdf、report *"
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
          {loading ? (rankingPhase ? "AI 排序…" : "处理中…") : "搜索"}
        </button>
        {loading ? (
          <button
            type="button"
            className="rounded-full border border-surface-border px-3 py-2 text-xs font-medium text-ink-muted transition hover:border-danger/40 hover:text-danger dark:border-night-border dark:text-onDark/70"
            onClick={() => searchAbortRef.current?.abort()}
          >
            中断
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
              当前任务
              {elapsedSec > 0 ? (
                <span className="ml-2 font-normal text-ink-muted">· 已用时 {elapsedSec}s</span>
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
          <span className="font-medium text-ink dark:text-slate-200">粗筛发散词 </span>
          {coarseExpansion.join(" · ")}
          {coarseExpansionWarning ? (
            <span className="mt-1 block text-warn">提示：{formatCoarseExpansionWarning(coarseExpansionWarning)}</span>
          ) : null}
        </p>
      )}

      {useSemantic && candidateCount != null && searched && !loading && (
        <p className="text-xs text-ink-muted">
          候选 {candidateCount} 个
          {rankedByAi ? " · 已由大模型排序" : ""}
        </p>
      )}

      <p className="text-sm text-ink-muted">
        {searched && !loading
          ? `共 ${filtered.length} 条（筛选后） · 原始命中 ${hits.length} 条 · 已扫描 ${scanned} 个文件${
              truncated
                ? useSemantic
                  ? "（粗筛候选已达上限，磁盘可能未完全扫完）"
                  : "（已截断：单次返回条数上限）"
                : ""
            }`
          : "输入关键词后点击「搜索」"}
      </p>

      {searched && !loading && filtered.length === 0 && !error && (
        <div className="rounded-2xl border border-dashed border-surface-border bg-surface-card/40 px-6 py-10 text-center text-sm text-ink-muted">
          无匹配项。可缩短关键词或到「存储」页的本地目录浏览。
        </div>
      )}

      {topPick && !loading ? (
        <div
          ref={topPickRef}
          className="rounded-2xl border-2 border-brand/40 bg-brand/5 p-4 shadow-sm dark:bg-brand/10"
        >
          <p className="text-xs font-semibold uppercase tracking-wide text-brand">首推 · 最可能匹配</p>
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
              复制相对路径
            </button>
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
            </li>
          ))}
        </ul>
      ) : null}

      <section>
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-ink-muted">最近搜索</h2>
          {recentSearches.length > 0 ? (
            <button
              type="button"
              className="shrink-0 text-xs font-medium text-ink-muted hover:text-danger"
              onClick={() => {
                if (typeof window !== "undefined" && !window.confirm("确定清除全部最近搜索？")) return;
                clearRecentSearches();
              }}
            >
              清除全部
            </button>
          ) : null}
        </div>
        {recentSearches.length === 0 ? (
          <p className="text-xs text-ink-muted">尚无记录</p>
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
                  aria-label={`删除「${s.length > 20 ? `${s.slice(0, 20)}…` : s}」`}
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
