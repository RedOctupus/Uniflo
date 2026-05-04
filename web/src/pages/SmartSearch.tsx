import { useEffect, useMemo, useState } from "react";
import { useAppState } from "@/context/AppState";
import { fetchWorkspaceSearch, type WorkspaceSearchHit } from "@/lib/api";
import { useWorkspaceRoots } from "@/hooks/useWorkspaceRoots";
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
  const { recentSearches, addRecentSearch } = useAppState();
  const { roots, rootsLoad, refetchRoots } = useWorkspaceRoots();
  const [rootId, setRootId] = useState<string>(() => loadRootId());
  const [q, setQ] = useState("");
  const [active, setActive] = useState<TagFilter>("全部");
  const [hits, setHits] = useState<WorkspaceSearchHit[]>([]);
  const [truncated, setTruncated] = useState(false);
  const [scanned, setScanned] = useState(0);
  const [searched, setSearched] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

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
    setLoading(true);
    setError(null);
    setSearched(true);
    try {
      addRecentSearch(term);
      const res = await fetchWorkspaceSearch(term, rootId);
      setHits(res.data);
      setTruncated(res.truncated);
      setScanned(res.scanned);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setHits([]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <h1 className="text-2xl font-bold text-ink dark:text-goldNight-bright">智能检索</h1>

      <p className="particle-readable-surface rounded-xl border border-surface-border px-4 py-3 text-sm text-ink-muted dark:border-night-border">
        在选定<strong className="text-ink dark:text-onDark"> 浏览根目录 </strong>
        下按文件名子串搜索（<code className="text-ink dark:text-onDark">GET /api/workspace/search?root=</code>
        ）。与「存储」页一致：内置四类根 + 环境变量{" "}
        <code className="text-ink dark:text-onDark">UNIFLO_WEB_EXTRA_ROOTS</code>{" "}
        挂载的目录。扫描范围过大时会限制文件数。
      </p>

      {rootsLoad === "err" && (
        <div className="particle-readable-surface rounded-xl border border-warn/40 px-4 py-3 text-sm text-ink ring-1 ring-warn/15 dark:text-onDark dark:border-warn/45 dark:ring-warn/20">
          <p>
            连不上后端，检索范围暂时只有内置四项；启动{" "}
            <code className="text-ink dark:text-onDark">uniflo serve</code> 后点「重试」可加载挂载盘等完整选项。
          </p>
          <details className="mt-2 text-xs text-caption dark:text-body">
            <summary className="cursor-pointer select-none font-medium text-brand hover:underline">
              仍失败？检查代理与部署
            </summary>
            <ul className="mt-2 list-disc space-y-1 pl-4">
              <li>
                开发：仓库根 <code className="text-ink dark:text-onDark">.env</code> 中{" "}
                <code className="text-ink dark:text-onDark">VITE_API_PROXY_TARGET=http://127.0.0.1:8900</code>
                ，重启 dev
              </li>
              <li>
                静态部署：构建时 <code className="text-ink dark:text-onDark">VITE_API_BASE_URL</code> 指向 API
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
        <span className="shrink-0 text-sm font-medium text-ink dark:text-onDark">检索范围</span>
        <select
          value={rootId}
          onChange={(e) => setSearchRoot(e.target.value)}
          className="particle-readable-surface min-w-0 flex-1 rounded-xl border border-surface-border px-3 py-2 text-sm text-ink outline-none dark:border-night-border dark:text-onDark"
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

      <div className="particle-readable-surface flex items-center gap-2 rounded-full border border-surface-border px-3 py-2 shadow-sm dark:border-night-border">
        <span className="pl-1 text-caption dark:text-onDark/55" aria-hidden>
          🔍
        </span>
        <input
          className="min-w-0 flex-1 bg-transparent text-sm text-ink outline-none placeholder:text-caption dark:text-onDark dark:placeholder:text-onDark/45"
          placeholder="文件名关键词…"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && void run()}
        />
        <button
          type="button"
          className="text-caption hover:text-brand dark:text-onDark/55 dark:hover:text-brand"
          onClick={() => setQ("")}
        >
          ✕
        </button>
        <button
          type="button"
          className="btn-brand !py-2"
          disabled={loading}
          onClick={() => void run()}
        >
          {loading ? "…" : "检索"}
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
                : "rounded-full border border-surface-border particle-readable-surface px-3 py-1.5 text-xs font-medium text-caption hover:border-brand/40 dark:border-night-border dark:text-onDark/85 dark:hover:border-brand/50"
            }
          >
            {t}
          </button>
        ))}
      </div>

      {error && (
        <p className="particle-readable-surface rounded-xl border border-danger/35 px-4 py-2 text-sm text-danger">
          {error}
        </p>
      )}

      <p className="text-sm text-caption dark:text-onDark/65">
        {searched && !loading
          ? `共 ${filtered.length} 条（筛选后） · 原始命中 ${hits.length} 条 · 已扫描约 ${scanned} 个文件${
              truncated ? "（已达扫描上限）" : ""
            }`
          : "输入关键词后点击「检索」"}
      </p>

      {searched && !loading && filtered.length === 0 && !error && (
        <div className="particle-readable-surface rounded-2xl border border-dashed border-surface-border/90 px-6 py-10 text-center text-sm text-caption dark:border-night-border/80 dark:text-onDark/75">
          无匹配项——试试缩短关键词，或前往「存储状态」浏览本地目录
        </div>
      )}

      {filtered.length > 0 && (
        <ul className="particle-readable-surface space-y-2 rounded-2xl border border-surface-border p-3 dark:border-night-border">
          {filtered.map((h) => (
            <li
              key={h.path}
              className="particle-readable-surface rounded-xl border border-surface-border/70 px-3 py-2 text-sm dark:border-night-border"
            >
              <p className="font-medium text-ink dark:text-onDark">{h.name}</p>
              <p className="break-all text-xs text-caption dark:text-onDark/55">{h.path}</p>
            </li>
          ))}
        </ul>
      )}

      <section>
        <h2 className="mb-2 text-sm font-semibold text-caption dark:text-onDark/65">
          近期检索
        </h2>
        {recentSearches.length === 0 ? (
          <p className="text-xs text-caption dark:text-onDark/55">暂无记录</p>
        ) : (
          <div className="flex flex-wrap gap-2">
            {recentSearches.map((s) => (
              <button
                key={s}
                type="button"
                className="rounded-full bg-surface-card px-3 py-1.5 text-xs font-medium text-ink hover:border hover:border-brand/30 dark:bg-night-soft dark:text-onDark dark:hover:border-brand/45"
                onClick={() => setQ(s)}
              >
                {s}
              </button>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
