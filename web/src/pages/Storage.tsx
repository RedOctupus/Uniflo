import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAppState } from "@/context/AppState";
import { Toggle } from "@/components/Toggle";
import { Library } from "@/pages/Library";
import { SmartSearch } from "@/pages/SmartSearch";
import {
  chatCompletionNonStream,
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

type StorageView =
  | "local"
  | "cloud"
  | "search"
  | "library"
  | "library-sources"
  | "library-source-search"
  | "organize";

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

function storageViewFromPath(pathname: string): StorageView {
  if (pathname.startsWith("/storage/cloud")) return "cloud";
  if (pathname.startsWith("/storage/search")) return "search";
  if (pathname.startsWith("/storage/library/source-search")) return "library-source-search";
  if (pathname.startsWith("/storage/library/sources")) return "library-sources";
  if (pathname.startsWith("/storage/library")) return "library";
  if (pathname.startsWith("/storage/organize")) return "organize";
  return loadView();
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
  rootsPending = false,
  renderEntryActions,
}: {
  roots: WorkspaceRootInfo[];
  /** Shows Loading when roots are empty because they are still pending, not because the API failed. */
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
  renderEntryActions?: (entry: WorkspaceEntry, entryRelPath: string) => ReactNode;
}) {
  const meta = roots.find((r) => r.id === rootId);
  const crumbs = relPath ? relPath.split("/").filter(Boolean) : [];
  const crumbPrefix = (i: number) => crumbs.slice(0, i + 1).join("/");

  return (
    <>
      <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-end sm:justify-between">
        <label className="flex min-w-0 flex-1 flex-col gap-1 sm:max-w-md">
          <span className="text-sm font-medium text-ink dark:text-slate-100">{selectLabel}</span>
          <select
            value={rootId}
            onChange={(e) => onRootChange(e.target.value)}
            className="rounded-xl border border-surface-border bg-white px-3 py-2 text-sm text-ink outline-none dark:bg-ink dark:text-slate-100"
          >
            {rootsPending && roots.length === 0 ? (
              <option value={rootId}>Loading...</option>
            ) : roots.length === 0 ? (
              <option value="workspace">No available browse roots</option>
            ) : (
              roots.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.label}
                </option>
              ))
            )}
          </select>
        </label>
        <button
          type="button"
          className="rounded-xl border border-surface-border px-3 py-1.5 text-sm font-medium text-ink-muted hover:border-brand hover:text-brand"
          onClick={() => void onRefresh()}
        >
          Refresh directory
        </button>
      </div>

      <p className="rounded-xl border border-surface-border bg-surface-card/80 px-4 py-3 text-sm text-ink-muted">
        <span className="block">{meta?.description ?? "One of the path roots allowed by the backend."}</span>
        {meta?.path ? (
          <span className="mt-1.5 block">
            <span className="text-ink-muted">Root path: </span>
            <code className="break-all text-ink dark:text-slate-100">{meta.path}</code>
          </span>
        ) : null}
        {relPath ? (
          <span className="mt-1.5 block">
            <span className="text-ink-muted">Current path: </span>
            <code className="break-all text-ink dark:text-slate-100">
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
          Root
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

      <div className="overflow-hidden rounded-2xl border border-surface-border bg-white dark:bg-ink">
        {listLoading ? (
          <p className="px-4 py-8 text-center text-sm text-ink-muted">Loading...</p>
        ) : entries.length === 0 ? (
          <p className="px-4 py-12 text-center text-sm text-ink-muted">This directory is empty or unreadable.</p>
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="border-b border-surface-border bg-surface-card/50 text-xs font-semibold text-ink-muted">
              <tr>
                <th className="px-4 py-2">Name</th>
                <th className="px-4 py-2">Type</th>
                <th className="px-4 py-2">Size</th>
                {renderEntryActions ? <th className="px-4 py-2 text-right">Actions</th> : null}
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
                      ↑ Parent directory
                    </button>
                  </td>
                </tr>
              )}
              {entries.map((e) => {
                const entryRelPath = relPath ? `${relPath}/${e.name}` : e.name;
                return (
                  <tr key={e.name} className="border-b border-surface-border/60 last:border-0">
                    <td className="px-4 py-2 font-medium text-ink dark:text-slate-100">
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
                    <td className="px-4 py-2 text-ink-muted">{e.type === "dir" ? "Folder" : "File"}</td>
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
            Only the first 500 items are shown. Open subfolders to browse more.
          </p>
        )}
      </div>
    </>
  );
}

export function Storage({ toast }: { toast: (m: string, t?: "ok" | "err" | "info") => void }) {
  const { organizeRules, setOrganizeRule } = useAppState();
  const sessionId = useSessionId();
  const { pathname } = useLocation();
  const navigate = useNavigate();

  const [view, setView] = useState<StorageView>(() => storageViewFromPath(pathname));
  const setViewPersist = (v: StorageView) => {
    setView(v);
    try {
      if (v === "local" || v === "cloud") localStorage.setItem(VIEW_KEY, v);
    } catch {
      /* ignore */
    }
    const pathByView: Record<StorageView, string> = {
      local: "/storage",
      cloud: "/storage/cloud",
      search: "/storage/search",
      library: "/storage/library",
      "library-sources": "/storage/library/sources",
      "library-source-search": "/storage/library/source-search",
      organize: "/storage/organize",
    };
    navigate(pathByView[v]);
  };

  useEffect(() => {
    setView(storageViewFromPath(pathname));
  }, [pathname]);

  const { roots, rootsLoad, refetchRoots } = useWorkspaceRoots();
  const [rootId, setRootId] = useState<string>(() => loadRootId());
  const [cloudRootId, setCloudRootId] = useState<string>(() => loadCloudRootIdRaw());
  const [relPath, setRelPath] = useState("");
  const [entries, setEntries] = useState<WorkspaceEntry[]>([]);
  const [listTruncated, setListTruncated] = useState(false);
  const [listError, setListError] = useState<string | null>(null);
  const [listLoading, setListLoading] = useState(true);
  /** Backfilled from GET /api/workspace/list so paths remain visible if the roots API fails. */
  const [rootAbsById, setRootAbsById] = useState<Record<string, string>>({});
  /** Ignores stale list requests after root changes so the table is not overwritten. */
  const listFetchGen = useRef(0);

  const builtinRoots = useMemo(
    () => roots.filter((r) => (r.source ?? "builtin") === "builtin"),
    [roots],
  );
  const extraRoots = useMemo(
    () => roots.filter((r) => r.source === "extra" && r.available !== false),
    [roots],
  );

  /** Local Browse location roots enriched with root_abs from list responses. */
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
      toast("Cannot connect to API. Run uniflo serve first.", "err");
      return;
    }
    const parts: string[] = [];
    if (organizeRules.byTopic) parts.push("group by topic");
    if (organizeRules.byTime) parts.push("archive by time");
    if (organizeRules.autoTag) parts.push("suggest file tags");
    const prefs = parts.length ? parts.join(", ") : "(no specific rules selected)";
    const prompt = [
      "You are a workspace assistant. User organization preferences: " + prefs + ". ",
      "List the top-level folders and files in the workspace without deleting or moving anything. ",
      "Give safe organization suggestions that can be applied step by step. Reply in English.",
    ].join("");
    setOrganizeBusy(true);
    setLastReply(null);
    try {
      const { content: text } = await chatCompletionNonStream(model, prompt, sessionId);
      setLastReply(text?.trim() ? text : "(empty reply)");
      toast("Organization suggestions received", "ok");
    } catch (e) {
      const aborted =
        (e instanceof DOMException && e.name === "AbortError") ||
        (e instanceof Error && /abort/i.test(e.message));
      const msg = aborted
        ? "Request timed out after about 2 minutes. Check network, API key, or try again later."
        : e instanceof Error
          ? e.message
          : String(e);
      toast(msg, "err");
      setLastReply(`Request failed: ${msg}`);
    } finally {
      setOrganizeBusy(false);
    }
  }, [model, organizeRules, sessionId, toast]);

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between">
        <h1 className="text-2xl font-bold text-ink dark:text-white">File Hub</h1>
        <div className="flex flex-wrap gap-1 rounded-xl border border-surface-border bg-surface-card/60 p-1 dark:bg-ink">
          {[
            ["local", "Browse Files"],
            ["cloud", "Mounted Drives"],
            ["search", "Search"],
            ["library", "Library"],
            ["library-sources", "Import Sources"],
            ["library-source-search", "Source Search"],
            ["organize", "Organize"],
          ].map(([id, label]) => (
            <button
              type="button"
              key={id}
              onClick={() => setViewPersist(id as StorageView)}
              className={[
                "rounded-lg px-3 py-2 text-sm font-semibold transition active:translate-y-px",
                view === id
                  ? "bg-brand text-white shadow-sm"
                  : "text-ink-muted hover:text-ink dark:hover:text-slate-200",
              ].join(" ")}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {view === "cloud" && extraRoots.length === 0 && (
        <div className="space-y-4">
          <p className="rounded-xl border border-surface-border bg-surface-card/80 px-4 py-3 text-sm text-ink-muted">
            Mounted drives are configured with <code className="text-ink">UNIFLO_WEB_EXTRA_ROOTS</code>. Provide a JSON array
            of local mounted directories, each with <code className="text-ink">id</code>,{" "}
            <code className="text-ink">label</code>, and <code className="text-ink">path</code>. Restart{" "}
            <code className="text-ink">uniflo serve</code> after changing it.
          </p>
          <pre className="overflow-x-auto rounded-2xl border border-surface-border bg-white p-4 text-left text-xs text-ink shadow-sm dark:bg-ink dark:text-slate-200">
            {`export UNIFLO_WEB_EXTRA_ROOTS='[
  {"id":"sync","label":"Sync directory","path":"/Users/me/Library/CloudStorage/..."}
]'`}
          </pre>
          <p className="text-sm text-ink-muted">
            Paths must be real directories readable by the current process. Once configured, this page will list those roots for direct browsing.
          </p>
          <Link
            to="/settings/integrations"
            className="inline-block text-sm font-semibold text-brand hover:underline"
          >
            View service and MCP runtime status →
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
          selectLabel="Mounted root"
        />
      )}

      {(view === "library" || view === "library-sources" || view === "library-source-search") && (
        <Library toast={toast} basePath="/storage/library" embedded />
      )}

      {view === "search" && <SmartSearch />}

      {view === "local" && (
        <>
          {rootsLoad === "err" && !hasPathFromList && (
            <div className="rounded-xl border border-warn/30 bg-warn/5 px-4 py-3 text-sm text-ink">
              <p>
                The app cannot load <code className="text-ink">/api/workspace/roots</code> or list directories. From{" "}
                <code className="text-ink">web/</code>, run <code className="text-ink">npm run dev:all</code> to start both{" "}
                <code className="text-ink">uniflo serve</code> and Vite, or run <code className="text-ink">uniflo serve</code>{" "}
                first and then <code className="text-ink">npm run dev</code>. The repository{" "}
                <code className="text-ink">.env.development</code> defaults to{" "}
                <code className="text-ink">VITE_API_PROXY_TARGET=http://127.0.0.1:8900</code>.
              </p>
              <details className="mt-2 text-xs text-ink-muted">
                <summary className="cursor-pointer select-none font-medium text-brand hover:underline">
                  Static deployment notes
                </summary>
                <ul className="mt-2 list-disc space-y-1 pl-4">
                  <li>For static builds, set <code className="text-ink">VITE_API_BASE_URL</code> to the API URL at build time</li>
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
          {rootsLoad === "err" && hasPathFromList && (
            <div className="rounded-xl border border-surface-border bg-surface-card/60 px-4 py-2 text-xs text-ink-muted">
              <code className="text-ink">/api/workspace/roots</code> is temporarily unavailable. Disk paths were synced from the directory listing API; switching Browse location updates the path and file table live.
              <button
                type="button"
                onClick={() => void refetchRoots()}
                className="ml-2 font-semibold text-brand hover:underline"
              >
                Retry metadata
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
            selectLabel="Browse location"
          />
        </>
      )}

      {view === "organize" && (
        <section className="border-t border-surface-border pt-8">
          <h2 className="text-lg font-semibold text-ink dark:text-white">Organize</h2>
          <p className="mt-2 text-sm text-ink-muted">
            Organization suggestions always target the <strong className="text-ink dark:text-white">AI default workspace</strong>. The rules below are written into the prompt and sent to the current LLM through <code className="text-ink">uniflo serve</code>.
            {model && (
              <>
                {" "}
                Current model: <span className="font-mono text-brand">{model}</span>
              </>
            )}
          </p>

          <button
            type="button"
            className="btn-brand mt-4 w-full max-w-md py-3 text-base shadow-lift"
            disabled={organizeBusy}
            onClick={() => void runOrganize()}
          >
            {organizeBusy ? "Requesting..." : "Generate organization suggestions"}
          </button>
          {organizeBusy && (
            <p className="mt-2 text-xs text-ink-muted">
              Waiting for the full model response, up to about 2 minutes.
            </p>
          )}
          {!model && (
            <p className="mt-2 text-sm text-danger">No model detected. Start uniflo serve and configure an LLM first.</p>
          )}

          {lastReply && (
            <div className="mt-4 rounded-2xl border border-surface-border bg-white p-4 text-left text-sm text-ink shadow-sm dark:bg-ink dark:text-slate-100">
              <p className="mb-2 text-xs font-semibold text-ink-muted">Latest response</p>
              <div className="whitespace-pre-wrap">{lastReply}</div>
            </div>
          )}

          <h3 className="mb-3 mt-8 text-base font-semibold text-ink dark:text-white">Organization rules used in the prompt</h3>
          <div className="space-y-3">
            <div className="flex items-center justify-between gap-4 rounded-2xl border border-surface-border bg-white p-4 dark:bg-ink">
              <div>
                <p className="font-medium text-ink dark:text-white">By topic</p>
                <p className="text-xs text-ink-muted">Group folders by type or topic</p>
              </div>
              <Toggle
                checked={organizeRules.byTopic}
                onChange={(v) => setOrganizeRule("byTopic", v)}
                ariaLabel="By topic"
              />
            </div>
            <div className="flex items-center justify-between gap-4 rounded-2xl border border-surface-border bg-white p-4 dark:bg-ink">
              <div>
                <p className="font-medium text-ink dark:text-white">By time</p>
                <p className="text-xs text-ink-muted">Archive by year or month</p>
              </div>
              <Toggle
                checked={organizeRules.byTime}
                onChange={(v) => setOrganizeRule("byTime", v)}
                ariaLabel="By time"
              />
            </div>
            <div className="flex items-center justify-between gap-4 rounded-2xl border border-surface-border bg-white p-4 dark:bg-ink">
              <div>
                <p className="font-medium text-ink dark:text-white">Auto tags</p>
                <p className="text-xs text-ink-muted">Ask for tag suggestions in the prompt</p>
              </div>
              <Toggle
                checked={organizeRules.autoTag}
                onChange={(v) => setOrganizeRule("autoTag", v)}
                ariaLabel="Auto tags"
              />
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
