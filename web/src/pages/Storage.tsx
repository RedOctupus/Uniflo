import { type ReactNode, useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useAppState } from "@/context/AppState";
import { Toggle } from "@/components/Toggle";
import { UniFloIconArrowRight } from "@/components/UniFloIcons";
import {
  chatCompletionNonStream,
  deleteWorkspaceRoot,
  fetchModelId,
  fetchWorkspaceList,
  type WorkspaceEntry,
  type WorkspaceRootInfo,
} from "@/lib/api";
import { useSessionId } from "@/hooks/useSessionId";
import { useWorkspaceRoots } from "@/hooks/useWorkspaceRoots";
import { FALLBACK_BUILTIN_ROOTS } from "@/lib/workspaceRootsFallback";

const VIEW_KEY = "uniflo.storageView";
const ROOT_ID_KEY = "uniflo.storageRootId";
const CLOUD_ROOT_KEY = "uniflo.storageCloudRootId";

type StorageView = "local" | "cloud";

function loadRootId(): string {
  try {
    const v = localStorage.getItem(ROOT_ID_KEY);
    if (v && v.length > 0) return v;
  } catch {
    /* ignore */
  }
  return "workspace";
}

function loadCloudRootIdRaw(): string {
  try {
    const v = localStorage.getItem(CLOUD_ROOT_KEY);
    if (v && v.length > 0) return v;
  } catch {
    /* ignore */
  }
  return "";
}

function formatBytes(n: number | null): string {
  if (n == null || Number.isNaN(n)) return "—";
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  if (n < 1024 * 1024 * 1024) return `${(n / (1024 * 1024)).toFixed(1)} MB`;
  return `${(n / (1024 * 1024 * 1024)).toFixed(2)} GB`;
}

function loadView(): StorageView {
  try {
    return localStorage.getItem(VIEW_KEY) === "cloud" ? "cloud" : "local";
  } catch {
    return "local";
  }
}

export function StorageFileBrowser({
  roots,
  rootId,
  onRootChange,
  relPath,
  setRelPath,
  entries,
  listLoading,
  listError,
  listTruncated,
  onRefresh,
  selectLabel,
  renderEntryActions,
  rootsPending = false,
  onDeleteRoot,
  deletingRootId,
}: {
  roots: WorkspaceRootInfo[];
  /** 为 true 且 roots 为空时显示「加载中…」（与 API 失败后的空数组区分） */
  rootsPending?: boolean;
  rootId: string;
  onRootChange: (id: string) => void;
  relPath: string;
  setRelPath: (s: string) => void;
  entries: WorkspaceEntry[];
  listLoading: boolean;
  listError: string | null;
  listTruncated: boolean;
  onRefresh: () => void;
  selectLabel: string;
  renderEntryActions?: (entry: WorkspaceEntry, relPath: string) => ReactNode;
  onDeleteRoot?: (id: string) => void;
  deletingRootId?: string | null;
}) {
  const rootsSelectLabelId = useId();
  const meta = roots.find((r) => r.id === rootId);
  const crumbs = relPath ? relPath.split("/").filter(Boolean) : [];
  const crumbPrefix = (i: number) => crumbs.slice(0, i + 1).join("/");

  return (
    <>
      <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-end sm:justify-between">
        <div className="flex min-w-0 flex-1 flex-col gap-1 sm:max-w-md">
          <span id={rootsSelectLabelId} className="text-sm font-medium text-ink dark:text-onDark">
            {selectLabel}
          </span>
          {onDeleteRoot ? (
            <div
              role="group"
              aria-labelledby={rootsSelectLabelId}
              className="mt-1 flex max-h-48 flex-col gap-1 overflow-y-auto rounded-xl border border-surface-border bg-white px-2 py-1.5 panel-night"
            >
              {rootsPending && roots.length === 0 ? (
                <span className="px-2 py-1.5 text-sm text-ink-muted">加载中…</span>
              ) : roots.length === 0 ? (
                <span className="px-2 py-1.5 text-sm text-ink-muted">无可用浏览根</span>
              ) : (
                roots.map((r) => {
                  const isCustom = (r.source ?? "builtin") === "custom";
                  const isSelected = r.id === rootId;
                  return (
                    <div
                      key={r.id}
                      className={`flex items-center gap-1 rounded-lg px-2 py-1.5 text-sm transition-colors ${
                        isSelected
                        ? "bg-surfaceSoft font-medium text-brand dark:bg-night-soft"
                        : "cursor-pointer text-ink hover:bg-surfaceSoft dark:text-onDark dark:hover:bg-night-soft"
                      }`}
                      onClick={() => onRootChange(r.id)}
                    >
                      <span className="min-w-0 flex-1 truncate">{r.label}</span>
                      {isCustom && onDeleteRoot ? (
                        <button
                          type="button"
                          className="shrink-0 rounded p-0.5 text-ink-muted hover:bg-red-100 hover:text-red-600 disabled:opacity-50"
                          disabled={deletingRootId === r.id}
                          onClick={(e) => {
                            e.stopPropagation();
                            onDeleteRoot(r.id);
                          }}
                          title={`删除「${r.label}」`}
                        >
                          {deletingRootId === r.id ? "…" : "✕"}
                        </button>
                      ) : null}
                    </div>
                  );
                })
              )}
            </div>
          ) : (
            <select
              value={rootId}
              onChange={(e) => onRootChange(e.target.value)}
              aria-labelledby={rootsSelectLabelId}
              className="rounded-xl border border-surface-border bg-white px-3 py-2 text-sm text-ink outline-none panel-night dark:text-onDark"
            >
              {rootsPending && roots.length === 0 ? (
                <option value={rootId}>加载中…</option>
              ) : roots.length === 0 ? (
                <option value="workspace">无可用浏览根</option>
              ) : (
                roots.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.label}
                  </option>
                ))
              )}
            </select>
          )}
        </div>
        <button
          type="button"
          className="rounded-xl border border-surface-border px-3 py-1.5 text-sm font-medium text-ink-muted hover:border-brand hover:text-brand"
          onClick={() => void onRefresh()}
        >
          刷新目录
        </button>
      </div>

      <p className="rounded-xl border border-surface-border bg-surface-card px-4 py-3 text-sm text-ink-muted dark:bg-night-soft">
        <span className="block">{meta?.description ?? "由后端允许的路径根之一。"}</span>
        {meta?.path ? (
          <span className="mt-1.5 block">
            <span className="text-ink-muted">根路径：</span>
            <code className="break-all text-ink dark:text-onDark">{meta.path}</code>
          </span>
        ) : null}
        {relPath ? (
          <span className="mt-1.5 block">
            <span className="text-ink-muted">当前浏览：</span>
            <code className="break-all text-ink dark:text-onDark">
              {relPath.split("/").filter(Boolean).join(" / ")}
            </code>
          </span>
        ) : null}
      </p>

      <nav className="flex flex-wrap items-center gap-1 text-sm">
        <button
          type="button"
          className="font-medium text-brand hover:underline"
          onClick={() => setRelPath("")}
        >
          根目录
        </button>
        {crumbs.map((c, i) => (
          <span key={crumbPrefix(i)} className="flex items-center gap-1">
            <span className="text-ink-muted">/</span>
            <button
              type="button"
              className="text-brand hover:underline"
              onClick={() => setRelPath(crumbPrefix(i))}
            >
              {c}
            </button>
          </span>
        ))}
      </nav>

      {listError && (
        <p className="rounded-xl border border-danger/30 bg-danger/5 px-4 py-3 text-sm text-danger">
          {listError}
        </p>
      )}

      <div className="overflow-hidden rounded-2xl border border-surface-border bg-white panel-night">
        {listLoading ? (
          <p className="px-4 py-8 text-center text-sm text-ink-muted">加载中…</p>
        ) : entries.length === 0 ? (
          <p className="px-4 py-12 text-center text-sm text-ink-muted">此目录为空或不可读。</p>
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="border-b border-surface-border bg-surface-card text-xs font-semibold text-ink-muted dark:bg-night-soft">
              <tr>
                <th className="px-4 py-2">名称</th>
                <th className="px-4 py-2">类型</th>
                <th className="px-4 py-2">大小</th>
                {renderEntryActions ? <th className="px-4 py-2 text-right">操作</th> : null}
              </tr>
            </thead>
            <tbody>
              {relPath && (
                <tr className="border-b border-surface-border/80">
                  <td className="px-4 py-2" colSpan={renderEntryActions ? 4 : 3}>
                    <button
                      type="button"
                      className="text-brand hover:underline"
                      onClick={() => {
                        const parts = relPath.split("/").filter(Boolean);
                        parts.pop();
                        setRelPath(parts.join("/"));
                      }}
                    >
                      ↑ 上级目录
                    </button>
                  </td>
                </tr>
              )}
              {entries.map((e) => {
                const entryRelPath = relPath ? `${relPath}/${e.name}` : e.name;
                return (
                  <tr key={e.name} className="border-b border-surface-border/60 last:border-0">
                    <td className="px-4 py-2 font-medium text-ink dark:text-onDark">
                      {e.type === "dir" ? (
                        <button
                          type="button"
                          className="text-left text-brand hover:underline"
                          onClick={() => setRelPath(entryRelPath)}
                        >
                          📁 {e.name}
                        </button>
                      ) : (
                        <span>📄 {e.name}</span>
                      )}
                    </td>
                    <td className="px-4 py-2 text-ink-muted">{e.type === "dir" ? "文件夹" : "文件"}</td>
                    <td className="px-4 py-2 text-ink-muted">
                      {e.type === "file" ? formatBytes(e.size) : "—"}
                    </td>
                    {renderEntryActions ? (
                      <td className="px-4 py-2 text-right">{renderEntryActions(e, entryRelPath)}</td>
                    ) : null}
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
        {listTruncated && (
          <p className="border-t border-surface-border px-4 py-2 text-xs text-ink-muted">
            仅显示前 500 项；请进入子目录浏览更多。
          </p>
        )}
      </div>
    </>
  );
}

export function Storage({ toast }: { toast: (m: string, t?: "ok" | "err" | "info") => void }) {
  const { organizeRules, setOrganizeRule } = useAppState();
  const sessionId = useSessionId();

  const [view, setView] = useState<StorageView>(loadView);
  const setViewPersist = (v: StorageView) => {
    setView(v);
    try {
      localStorage.setItem(VIEW_KEY, v);
    } catch {
      /* ignore */
    }
  };

  const { roots, rootsLoad, refetchRoots } = useWorkspaceRoots();
  const [rootId, setRootId] = useState<string>(() => loadRootId());
  const [cloudRootId, setCloudRootId] = useState<string>(() => loadCloudRootIdRaw());
  const [relPath, setRelPath] = useState("");
  const [entries, setEntries] = useState<WorkspaceEntry[]>([]);
  const [listTruncated, setListTruncated] = useState(false);
  const [listError, setListError] = useState<string | null>(null);
  const [listLoading, setListLoading] = useState(true);
  /** 由 GET /api/workspace/list 返回的 root_abs 回填，roots 接口失败时仍能显示各根真实路径 */
  const [rootAbsById, setRootAbsById] = useState<Record<string, string>>({});
  /** 忽略切换根目录后仍返回的旧列表请求，避免表格被错误覆盖 */
  const listFetchGen = useRef(0);
  const [deletingRootId, setDeletingRootId] = useState<string | null>(null);

  const builtinRoots = useMemo(
    () => roots.filter((r) => (r.source ?? "builtin") === "builtin"),
    [roots],
  );
  const extraRoots = useMemo(
    () => roots.filter((r) => r.source === "extra" && r.available !== false),
    [roots],
  );

  /** 本地「浏览位置」：合并 list 返回的 root_abs，切换根时路径与表格同步更新 */
  const localBrowseRoots = useMemo(() => {
    const raw =
      builtinRoots.length > 0 ? builtinRoots : rootsLoad === "pending" ? [] : FALLBACK_BUILTIN_ROOTS;
    return raw.map((r) => ({
      ...r,
      path: rootAbsById[r.id] ?? r.path ?? "",
    }));
  }, [builtinRoots, rootsLoad, rootAbsById]);

  const extraRootsEnriched = useMemo(
    () =>
      extraRoots.map((r) => ({
        ...r,
        path: rootAbsById[r.id] ?? r.path ?? "",
      })),
    [extraRoots, rootAbsById],
  );

  useEffect(() => {
    const valid = localBrowseRoots.some((x) => x.id === rootId);
    if (valid) return;
    if (!localBrowseRoots.length) return;
    const fallback =
      localBrowseRoots.find((b) => b.id === "workspace")?.id ?? localBrowseRoots[0]!.id;
    setRootId(fallback);
    try {
      localStorage.setItem(ROOT_ID_KEY, fallback);
    } catch {
      /* ignore */
    }
  }, [localBrowseRoots, rootId]);

  useEffect(() => {
    if (!extraRoots.length) {
      setCloudRootId("");
      return;
    }
    setCloudRootId((prev) => {
      if (prev && extraRoots.some((e) => e.id === prev)) return prev;
      try {
        const saved = localStorage.getItem(CLOUD_ROOT_KEY);
        if (saved && extraRoots.some((e) => e.id === saved)) return saved;
      } catch {
        /* ignore */
      }
      return extraRoots[0].id;
    });
  }, [extraRoots]);

  useEffect(() => {
    setRelPath("");
  }, [view, rootId, cloudRootId]);

  const persistRoot = (id: string) => {
    if (id !== rootId) setRelPath("");
    setRootId(id);
    try {
      localStorage.setItem(ROOT_ID_KEY, id);
    } catch {
      /* ignore */
    }
  };

  const removeCustomRoot = async (id: string) => {
    setDeletingRootId(id);
    try {
      await deleteWorkspaceRoot(id);
      if (rootId === id) persistRoot("workspace");
      refetchRoots();
      toast("资料目录已删除", "ok");
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
    } finally {
      setDeletingRootId(null);
    }
  };

  const persistCloudRoot = (id: string) => {
    if (id !== cloudRootId) setRelPath("");
    setCloudRootId(id);
    try {
      localStorage.setItem(CLOUD_ROOT_KEY, id);
    } catch {
      /* ignore */
    }
  };

  const loadList = useCallback(async () => {
    const rid = view === "cloud" ? cloudRootId : rootId;
    if (view === "cloud") {
      if (!rid || !extraRoots.some((e) => e.id === rid)) {
        listFetchGen.current += 1;
        setListLoading(false);
        setEntries([]);
        setListError(null);
        setListTruncated(false);
        return;
      }
    }

    const gen = ++listFetchGen.current;
    setListLoading(true);
    setListError(null);
    try {
      const res = await fetchWorkspaceList(relPath, rid);
      if (gen !== listFetchGen.current) return;
      setEntries(res.entries);
      setListTruncated(res.truncated);
      if (res.root_abs) {
        setRootAbsById((prev) => (prev[rid] === res.root_abs ? prev : { ...prev, [rid]: res.root_abs! }));
      }
    } catch (e) {
      if (gen !== listFetchGen.current) return;
      setListError(e instanceof Error ? e.message : String(e));
      setEntries([]);
    } finally {
      if (gen === listFetchGen.current) setListLoading(false);
    }
  }, [relPath, view, rootId, cloudRootId, extraRoots]);
  const hasPathFromList = Object.keys(rootAbsById).length > 0;

  useEffect(() => {
    if (view === "local") {
      void loadList();
      return;
    }
    if (extraRoots.length > 0 && cloudRootId && extraRoots.some((e) => e.id === cloudRootId)) {
      void loadList();
    } else {
      listFetchGen.current += 1;
      setListLoading(false);
      setEntries([]);
      setListError(null);
      setListTruncated(false);
    }
  }, [loadList, view, extraRoots, cloudRootId, rootId]);

  const [model, setModel] = useState<string | null>(null);
  const [organizeBusy, setOrganizeBusy] = useState(false);
  const [lastReply, setLastReply] = useState<string | null>(null);

  useEffect(() => {
    fetchModelId()
      .then(setModel)
      .catch(() => setModel(null));
  }, []);

  const runOrganize = useCallback(async () => {
    if (!model) {
      toast("无法连接 API：请先运行 uniflo serve", "err");
      return;
    }
    const parts: string[] = [];
    if (organizeRules.byTopic) parts.push("按内容主题分类");
    if (organizeRules.byTime) parts.push("按时间归档");
    if (organizeRules.autoTag) parts.push("为文件生成标签建议");
    const prefs = parts.length ? parts.join("、") : "（未勾选具体规则）";
    const prompt = [
      "你是工作区助手。用户整理偏好：" + prefs + "。",
      "请列出工作区顶层目录与文件概况（不要删除或移动任何文件），",
      "并给出安全的、可逐步执行的整理建议。回复使用简体中文。",
    ].join("");
    setOrganizeBusy(true);
    setLastReply(null);
    try {
      const { content: text } = await chatCompletionNonStream(model, prompt, sessionId);
      setLastReply(text?.trim() ? text : "（空回复）");
      toast("已获取整理建议", "ok");
    } catch (e) {
      const aborted =
        (e instanceof DOMException && e.name === "AbortError") ||
        (e instanceof Error && /abort/i.test(e.message));
      const msg = aborted
        ? "请求超时（约 2 分钟内未返回）。请检查网络、API 密钥或稍后重试。"
        : e instanceof Error
          ? e.message
          : String(e);
      toast(msg, "err");
      setLastReply(`请求失败：${msg}`);
    } finally {
      setOrganizeBusy(false);
    }
  }, [model, organizeRules, sessionId, toast]);

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between">
        <h1 className="text-2xl font-bold text-ink dark:text-goldNight-bright">存储</h1>
        <div className="flex rounded-xl border border-surface-border bg-surface-card p-1 dark:bg-night-soft">
          <button
            type="button"
            onClick={() => setViewPersist("local")}
            className={[
              "rounded-lg px-4 py-2 text-sm font-semibold transition",
              view === "local"
                ? "bg-brand text-white shadow-sm"
                : "text-ink-muted hover:text-ink dark:hover:text-onDark",
            ].join(" ")}
          >
            本地存储
          </button>
          <button
            type="button"
            onClick={() => setViewPersist("cloud")}
            className={[
              "rounded-lg px-4 py-2 text-sm font-semibold transition",
              view === "cloud"
                ? "bg-brand text-white shadow-sm"
                : "text-ink-muted hover:text-ink dark:hover:text-onDark",
            ].join(" ")}
          >
            挂载盘
          </button>
        </div>
      </div>

      {view === "cloud" && extraRoots.length === 0 && (
        <div className="space-y-4">
          <p className="rounded-xl border border-surface-border bg-surface-card px-4 py-3 text-sm text-ink-muted dark:bg-night-soft">
            「挂载盘」通过环境变量 <code className="text-ink">UNIFLO_WEB_EXTRA_ROOTS</code>{" "}
            声明本机已挂载的目录（如同步盘、外接盘）。配置为 JSON 数组，每项含{" "}
            <code className="text-ink">id</code>、<code className="text-ink">label</code>、
            <code className="text-ink">path</code>。修改后需<strong className="text-ink dark:text-goldNight-bright">
              {" "}
              重启
            </strong>
            <code className="text-ink"> uniflo serve </code>
            后生效。
          </p>
          <pre className="overflow-x-auto rounded-2xl border border-surface-border bg-white p-4 text-left text-xs text-ink shadow-sm panel-night dark:text-onDark">
            {`export UNIFLO_WEB_EXTRA_ROOTS='[
  {"id":"sync","label":"同步目录","path":"/Users/me/Library/CloudStorage/..."}
]'`}
          </pre>
          <p className="text-sm text-ink-muted">
            路径须为当前进程可读的真实目录。配置正确后，本页将列出对应根并可直接浏览文件。
          </p>
          <Link
            to="/settings/integrations"
            className="inline-flex items-center gap-1 text-sm font-semibold text-brand hover:underline"
          >
            查看服务与 MCP 运行状态
            <UniFloIconArrowRight className="h-3.5 w-3.5 shrink-0 opacity-85" aria-hidden />
          </Link>
        </div>
      )}

      {view === "cloud" && extraRoots.length > 0 && (
        <StorageFileBrowser
          roots={extraRootsEnriched}
          rootId={cloudRootId}
          onRootChange={persistCloudRoot}
          relPath={relPath}
          setRelPath={setRelPath}
          entries={entries}
          listLoading={listLoading}
          listError={listError}
          listTruncated={listTruncated}
          onRefresh={loadList}
          selectLabel="挂载根目录"
        />
      )}

      {view === "local" && (
        <>
          {rootsLoad === "err" && !hasPathFromList && (
            <div className="rounded-xl border border-warn/30 bg-warn/5 px-4 py-3 text-sm text-ink">
              <p>
                当前既拿不到 <code className="text-ink">/api/workspace/roots</code>，也无法列出目录。推荐在 <code className="text-ink">web/</code> 执行{" "}
                <code className="text-ink">npm run dev:all</code>（一键启动 <code className="text-ink">uniflo serve</code> 与 Vite）；或先在本机运行已配置好密钥的{" "}
                <code className="text-ink">uniflo serve</code> 再 <code className="text-ink">npm run dev</code>。仓库根 <code className="text-ink">.env.development</code>{" "}
                已默认 <code className="text-ink">VITE_API_PROXY_TARGET=http://127.0.0.1:8900</code>。亦可 <code className="text-ink">uniflo serve --build-web</code> 后只用终端里的 Web UI 地址。
              </p>
              <details className="mt-2 text-xs text-ink-muted">
                <summary className="cursor-pointer select-none font-medium text-brand hover:underline">
                  静态部署与其它说明
                </summary>
                <ul className="mt-2 list-disc space-y-1 pl-4">
                  <li>静态包：构建时设置 <code className="text-ink">VITE_API_BASE_URL</code> 指向 API</li>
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
          {rootsLoad === "err" && hasPathFromList && (
            <div className="rounded-xl border border-surface-border bg-surface-card px-4 py-2 text-xs text-ink-muted dark:bg-night-soft">
              <code className="text-ink">/api/workspace/roots</code> 暂不可用，各根的<strong className="text-ink dark:text-onDark">磁盘路径</strong>
              已由「刷新目录」时的列表接口同步；切换「浏览位置」会实时更新路径与文件表。
              <button
                type="button"
                onClick={() => void refetchRoots()}
                className="ml-2 font-semibold text-brand hover:underline"
              >
                重试元数据
              </button>
            </div>
          )}
          <StorageFileBrowser
            roots={localBrowseRoots}
            rootsPending={rootsLoad === "pending"}
            rootId={rootId}
            onRootChange={persistRoot}
            relPath={relPath}
            setRelPath={setRelPath}
            entries={entries}
            listLoading={listLoading}
            listError={listError}
            listTruncated={listTruncated}
            onRefresh={loadList}
            selectLabel="浏览位置"
            onDeleteRoot={(id) => void removeCustomRoot(id)}
            deletingRootId={deletingRootId}
          />

          <section className="border-t border-surface-border pt-8">
            <h2 className="text-lg font-semibold text-ink dark:text-goldNight-bright">整理建议</h2>
            <p className="mt-2 text-sm text-ink-muted">
              整理建议<strong className="text-ink dark:text-goldNight-bright"> 始终针对 AI 默认工作区 </strong>
              （与上方「浏览位置」无关）。根据下方规则生成提示词，经 <code className="text-ink">uniflo serve</code>{" "}
              调用当前配置的 LLM（与 AI Home 相同）。
              {model && (
                <>
                  {" "}
                  当前模型：<span className="font-mono text-brand">{model}</span>
                </>
              )}
            </p>

            <button
              type="button"
              className="btn-brand mt-4 w-full max-w-md py-3 text-base shadow-lift"
              disabled={organizeBusy}
              onClick={() => void runOrganize()}
            >
              {organizeBusy ? "请求中…" : "生成整理建议"}
            </button>
            {organizeBusy && (
              <p className="mt-2 text-xs text-ink-muted">
                正在等待模型完整回复（非流式），最长约 2 分钟。
              </p>
            )}
            {!model && (
              <p className="mt-2 text-sm text-danger">未检测到模型，请先启动 uniflo serve 并配置 LLM。</p>
            )}

            {lastReply && (
              <div className="mt-4 rounded-2xl border border-surface-border bg-white p-4 text-left text-sm text-ink shadow-sm panel-night dark:text-onDark">
                <p className="mb-2 text-xs font-semibold text-ink-muted">最近一次回复</p>
                <div className="whitespace-pre-wrap">{lastReply}</div>
              </div>
            )}

            <h3 className="mb-3 mt-8 text-base font-semibold text-ink dark:text-goldNight-bright">整理规则（写入提示词）</h3>
            <div className="space-y-3">
              <div className="flex items-center justify-between gap-4 rounded-2xl border border-surface-border bg-white p-4 panel-night">
                <div>
                  <p className="font-medium text-ink dark:text-goldNight-bright">按内容主题</p>
                  <p className="text-xs text-ink-muted">按类型或主题分文件夹</p>
                </div>
                <Toggle
                  checked={organizeRules.byTopic}
                  onChange={(v) => setOrganizeRule("byTopic", v)}
                  ariaLabel="按主题"
                />
              </div>
              <div className="flex items-center justify-between gap-4 rounded-2xl border border-surface-border bg-white p-4 panel-night">
                <div>
                  <p className="font-medium text-ink dark:text-goldNight-bright">按时间</p>
                  <p className="text-xs text-ink-muted">按年/月归档</p>
                </div>
                <Toggle
                  checked={organizeRules.byTime}
                  onChange={(v) => setOrganizeRule("byTime", v)}
                  ariaLabel="按时间"
                />
              </div>
              <div className="flex items-center justify-between gap-4 rounded-2xl border border-surface-border bg-white p-4 panel-night">
                <div>
                  <p className="font-medium text-ink dark:text-goldNight-bright">自动标签</p>
                  <p className="text-xs text-ink-muted">在提示中请求标签建议</p>
                </div>
                <Toggle
                  checked={organizeRules.autoTag}
                  onChange={(v) => setOrganizeRule("autoTag", v)}
                  ariaLabel="自动标签"
                />
              </div>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
