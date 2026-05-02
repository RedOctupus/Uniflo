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
      <h1 className="text-2xl font-bold text-ink dark:text-white">智能搜索</h1>

      <p className="rounded-xl border border-surface-border bg-surface-card/80 px-4 py-3 text-sm text-ink-muted">
        在选定<strong className="text-ink dark:text-white"> 浏览根目录 </strong>
        下按文件名子串搜索（<code className="text-ink">GET /api/workspace/search?root=</code>
        ）。与「存储」页一致：内置四类根 + 环境变量{" "}
        <code className="text-ink">UNIFLO_WEB_EXTRA_ROOTS</code>{" "}
        挂载的目录。扫描范围过大时会限制文件数。
      </p>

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

      <div className="flex items-center gap-2 rounded-full border border-surface-border bg-white px-3 py-2 shadow-sm dark:bg-ink">
        <span className="pl-1 text-ink-muted">🔍</span>
        <input
          className="min-w-0 flex-1 bg-transparent text-sm outline-none dark:text-white"
          placeholder="文件名关键词…"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && void run()}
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
          {loading ? "…" : "搜索"}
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
      </div>

      {error && (
        <p className="rounded-xl border border-danger/30 bg-danger/5 px-4 py-2 text-sm text-danger">
          {error}
        </p>
      )}

      <p className="text-sm text-ink-muted">
        {searched && !loading
          ? `共 ${filtered.length} 条（筛选后） · 原始命中 ${hits.length} 条 · 已扫描约 ${scanned} 个文件${
              truncated ? "（已达扫描上限）" : ""
            }`
          : "输入关键词后点击「搜索」"}
      </p>

      {searched && !loading && filtered.length === 0 && !error && (
        <div className="rounded-2xl border border-dashed border-surface-border bg-surface-card/40 px-6 py-10 text-center text-sm text-ink-muted">
          无匹配项。可缩短关键词或到「存储」页的本地目录浏览。
        </div>
      )}

      {filtered.length > 0 && (
        <ul className="space-y-2 rounded-2xl border border-surface-border bg-white p-3 dark:bg-ink">
          {filtered.map((h) => (
            <li
              key={h.path}
              className="rounded-xl border border-surface-border/60 bg-surface-card/40 px-3 py-2 text-sm"
            >
              <p className="font-medium text-ink dark:text-slate-100">{h.name}</p>
              <p className="break-all text-xs text-ink-muted">{h.path}</p>
            </li>
          ))}
        </ul>
      )}

      <section>
        <h2 className="mb-2 text-sm font-semibold text-ink-muted">最近搜索</h2>
        {recentSearches.length === 0 ? (
          <p className="text-xs text-ink-muted">尚无记录</p>
        ) : (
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
        )}
      </section>
    </div>
  );
}
