import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAppState } from "@/context/AppState";
import { Library } from "@/pages/Library";
import { Organize } from "@/pages/Organize";
import { SmartSearch } from "@/pages/SmartSearch";
import { Summarize } from "@/pages/Summarize";
import {
  addWorkspaceContext,
  addWorkspaceFileContext,
  createTaskWorkspace,
  fetchWorkspaceList,
  importLibrarySourceFile,
  type LibraryRecord,
  type WorkspaceEntry,
  type WorkspaceRootInfo,
  type WorkspaceSearchHit,
} from "@/lib/api";
import { useSessionId } from "@/hooks/useSessionId";
import { useWorkspaceRoots } from "@/hooks/useWorkspaceRoots";
import { FALLBACK_BUILTIN_ROOTS } from "@/lib/workspaceRootsFallback";

const FILE_HUB_BASE = "/file-hub";
const VIEW_KEY = "uniflo.fileHubView";
const ROOT_ID_KEY = "uniflo.storageRootId";
const CLOUD_ROOT_KEY = "uniflo.storageCloudRootId";
const AI_WORKSPACE_SEARCH_ROOT_ID_KEY = "uniflo.aiWorkspaceSearchRootId";
const AI_WORKSPACE_SEARCH_SUBPATH_KEY = "uniflo.aiWorkspaceSearchSubpath";
const AI_WORKSPACE_SEARCH_SCOPE_KEY = "uniflo.aiWorkspaceSearchScope";

type StorageView =
  | "local"
  | "cloud"
  | "search"
  | "library"
  | "library-sources"
  | "library-source-search"
  | "summarize"
  | "organize";

export type FileHubSourceType = "local" | "mounted" | "library" | "cloud_placeholder";
export type FileHubItemKind = "file" | "directory";
export type FileHubCapability = "summarize" | "search" | "import_library" | "organize" | "send_chat" | "send_flow";

export type FileHubItem = {
  id: string;
  source_type: FileHubSourceType;
  root_id?: string;
  rel_path?: string;
  library_file_id?: string;
  name: string;
  kind: FileHubItemKind;
  size?: number | null;
  capabilities: FileHubCapability[];
  provenance: string;
};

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
    const value = localStorage.getItem(VIEW_KEY);
    if (
      value === "local" ||
      value === "cloud" ||
      value === "search" ||
      value === "library" ||
      value === "library-sources" ||
      value === "library-source-search" ||
      value === "summarize" ||
      value === "organize"
    ) {
      return value;
    }
  } catch {
    /* ignore */
  }
  return "local";
}

function storageViewFromPath(pathname: string): StorageView {
  const normalized = pathname.replace(/^\/storage\b/, FILE_HUB_BASE);
  if (normalized === FILE_HUB_BASE || normalized === `${FILE_HUB_BASE}/`) return "local";
  if (normalized.startsWith(`${FILE_HUB_BASE}/mounted`)) return "cloud";
  if (normalized.startsWith(`${FILE_HUB_BASE}/cloud`)) return "cloud";
  if (normalized.startsWith(`${FILE_HUB_BASE}/search`)) return "search";
  if (normalized.startsWith(`${FILE_HUB_BASE}/library/source-search`)) return "library-source-search";
  if (normalized.startsWith(`${FILE_HUB_BASE}/library/sources`)) return "library-sources";
  if (normalized.startsWith(`${FILE_HUB_BASE}/library`)) return "library";
  if (normalized.startsWith(`${FILE_HUB_BASE}/summarize`)) return "summarize";
  if (normalized.startsWith(`${FILE_HUB_BASE}/organize`)) return "organize";
  if (normalized.startsWith(`${FILE_HUB_BASE}/browse`)) return "local";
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

function itemFromWorkspaceEntry(
  entry: WorkspaceEntry,
  entryRelPath: string,
  rootId: string,
  sourceType: "local" | "mounted",
): FileHubItem {
  return {
    id: `${sourceType}:${rootId}:${entryRelPath}`,
    source_type: sourceType,
    root_id: rootId,
    rel_path: entryRelPath,
    name: entry.name,
    kind: entry.type === "dir" ? "directory" : "file",
    size: entry.size,
    capabilities: entry.type === "file"
      ? ["summarize", "search", "import_library", "organize", "send_chat", "send_flow"]
      : ["search", "organize", "send_chat", "send_flow"],
    provenance: `${rootId}:${entryRelPath || "/"}`,
  };
}

function itemFromSearchHit(hit: WorkspaceSearchHit, rootId: string): FileHubItem {
  return {
    id: `local:${rootId}:${hit.path}`,
    source_type: "local",
    root_id: rootId,
    rel_path: hit.path,
    name: hit.name,
    kind: "file",
    size: hit.size,
    capabilities: ["summarize", "search", "import_library", "organize", "send_chat", "send_flow"],
    provenance: `${rootId}:${hit.path}`,
  };
}

function itemFromLibraryRecord(file: LibraryRecord): FileHubItem {
  return {
    id: `library:${file.file_id}`,
    source_type: "library",
    library_file_id: file.file_id,
    name: file.display_name || file.filename,
    kind: "file",
    size: file.size,
    capabilities: ["summarize", "search", "send_chat", "send_flow"],
    provenance: `library:${file.file_id}`,
  };
}

function dirname(path: string): string {
  const parts = path.split("/").filter(Boolean);
  parts.pop();
  return parts.join("/");
}

function commonDirectory(items: FileHubItem[]): { rootId: string; subpath: string } | null {
  const local = items.filter((item) => item.root_id && (item.source_type === "local" || item.source_type === "mounted"));
  if (!local.length) return null;
  const rootId = local[0]!.root_id!;
  if (!local.every((item) => item.root_id === rootId)) return null;
  const pathParts = local.map((item) => {
    const rel = item.rel_path ?? "";
    const scopePath = item.kind === "directory" ? rel : dirname(rel);
    return scopePath.split("/").filter(Boolean);
  });
  const first = pathParts[0] ?? [];
  const out: string[] = [];
  for (let i = 0; i < first.length; i += 1) {
    if (pathParts.every((parts) => parts[i] === first[i])) out.push(first[i]!);
    else break;
  }
  return { rootId, subpath: out.join("/") };
}

function describeItemsForPrompt(items: FileHubItem[]): string {
  return items
    .map((item, index) => {
      const id = item.library_file_id ? `, file_id=${item.library_file_id}` : "";
      const path = item.rel_path ? `, path=${item.root_id}:${item.rel_path}` : "";
      return `${index + 1}. ${item.name} [${item.source_type}, ${item.kind}${id}${path}]`;
    })
    .join("\n");
}

function FileHubSelectionBasket({
  items,
  busy,
  onRemove,
  onClear,
  onSummarize,
  onSendChat,
  onSendFlow,
  onImportLibrary,
}: {
  items: FileHubItem[];
  busy: boolean;
  onRemove: (id: string) => void;
  onClear: () => void;
  onSummarize: () => void;
  onSendChat: () => void;
  onSendFlow: () => void;
  onImportLibrary: () => void;
}) {
  return (
    <section className="rounded-[24px] border border-white/55 bg-white/45 p-4 shadow-[0_20px_60px_rgba(70,54,95,0.13),inset_0_1px_0_rgba(255,255,255,0.72)] backdrop-blur-2xl dark:border-white/[0.07] dark:bg-white/[0.05]">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.22em] text-ink-muted">Selected Context</p>
          <h2 className="mt-1 text-lg font-semibold text-ink dark:text-white">
            {items.length ? `${items.length} selected file context item${items.length > 1 ? "s" : ""}` : "No files selected"}
          </h2>
          <p className="mt-1 text-sm text-ink-muted">
            Pick files from Browse, Search, Library, or Import Sources, then send the same context to Chat or Flow.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button type="button" className="btn-brand !py-2" disabled={!items.length || busy} onClick={onSendChat}>
            Send to Chat
          </button>
          <button
            type="button"
            className="rounded-xl border border-brand/40 px-3 py-2 text-sm font-semibold text-brand hover:bg-brand/5 disabled:opacity-50"
            disabled={!items.length || busy}
            onClick={onSendFlow}
          >
            {busy ? "Working..." : "Send to Flow"}
          </button>
          <button
            type="button"
            className="rounded-xl border border-surface-border px-3 py-2 text-sm font-medium text-ink-muted hover:border-brand hover:text-brand disabled:opacity-50"
            disabled={!items.length || busy}
            onClick={onSummarize}
          >
            Summarize
          </button>
          <button
            type="button"
            className="rounded-xl border border-surface-border px-3 py-2 text-sm font-medium text-ink-muted hover:border-brand hover:text-brand disabled:opacity-50"
            disabled={!items.some((item) => item.capabilities.includes("import_library")) || busy}
            onClick={onImportLibrary}
          >
            Import to Library
          </button>
          <button
            type="button"
            className="rounded-xl border border-surface-border px-3 py-2 text-sm font-medium text-ink-muted hover:border-danger/40 hover:text-danger disabled:opacity-50"
            disabled={!items.length || busy}
            onClick={onClear}
          >
            Clear
          </button>
        </div>
      </div>

      {items.length ? (
        <div className="mt-4 flex flex-wrap gap-2">
          {items.map((item) => (
            <span
              key={item.id}
              className="inline-flex max-w-full items-center gap-2 rounded-full border border-surface-border bg-white/70 px-3 py-1.5 text-xs text-ink-muted dark:bg-ink/70"
              title={item.provenance}
            >
              <span className="truncate">
                {item.name} · {item.source_type} · {item.kind}
              </span>
              <button
                type="button"
                className="font-semibold text-ink-muted hover:text-danger"
                onClick={() => onRemove(item.id)}
                aria-label={`Remove ${item.name}`}
              >
                x
              </button>
            </span>
          ))}
        </div>
      ) : null}
    </section>
  );
}

export function FileHub({ toast }: { toast: (m: string, t?: "ok" | "err" | "info") => void }) {
  const { setPendingChatDraft } = useAppState();
  const sessionId = useSessionId();
  const { pathname } = useLocation();
  const navigate = useNavigate();

  const [view, setView] = useState<StorageView>(() => storageViewFromPath(pathname));
  const setViewPersist = (v: StorageView) => {
    setView(v);
    try {
      localStorage.setItem(VIEW_KEY, v);
    } catch {
      /* ignore */
    }
    const pathByView: Record<StorageView, string> = {
      local: `${FILE_HUB_BASE}/browse`,
      cloud: `${FILE_HUB_BASE}/mounted`,
      search: `${FILE_HUB_BASE}/search`,
      library: `${FILE_HUB_BASE}/library`,
      "library-sources": `${FILE_HUB_BASE}/library/sources`,
      "library-source-search": `${FILE_HUB_BASE}/library/source-search`,
      summarize: `${FILE_HUB_BASE}/summarize`,
      organize: `${FILE_HUB_BASE}/organize`,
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

  const [selectedItems, setSelectedItems] = useState<FileHubItem[]>([]);
  const [selectionBusy, setSelectionBusy] = useState(false);

  const addSelectedItem = useCallback(
    (item: FileHubItem) => {
      setSelectedItems((prev) => {
        if (prev.some((existing) => existing.id === item.id)) {
          toast(`${item.name} is already selected`, "info");
          return prev;
        }
        toast(`Selected ${item.name}`, "ok");
        return [...prev, item];
      });
    },
    [toast],
  );

  const sendItemsToChat = useCallback(
    (intent = "Use these file context items for the next task.", overrideItems?: FileHubItem[]) => {
      const items = overrideItems ?? selectedItems;
      if (!items.length) return;
      const scope = commonDirectory(items);
      if (scope) {
        try {
          localStorage.setItem(AI_WORKSPACE_SEARCH_ROOT_ID_KEY, scope.rootId);
          localStorage.setItem(AI_WORKSPACE_SEARCH_SUBPATH_KEY, scope.subpath);
          localStorage.setItem(AI_WORKSPACE_SEARCH_SCOPE_KEY, "default");
        } catch {
          /* ignore */
        }
      }
      const draft = [
        intent,
        "",
        "Selected File Hub context:",
        describeItemsForPrompt(items),
        scope
          ? `\nFolder search scope has been set to ${scope.rootId}${scope.subpath ? `/${scope.subpath}` : ""}.`
          : "",
      ].join("\n");
      setPendingChatDraft(draft);
      navigate("/chat");
    },
    [navigate, selectedItems, setPendingChatDraft],
  );

  const sendItemsToFlow = useCallback(async () => {
    if (!selectedItems.length) return;
    setSelectionBusy(true);
    try {
      const workspace = await createTaskWorkspace({
        title: `File Hub context (${selectedItems.length})`,
        goal: "Work with selected File Hub context",
        user_input: describeItemsForPrompt(selectedItems),
        session_key: sessionId,
      });
      const byRoot = new Map<string, string[]>();
      const libraryItems: FileHubItem[] = [];
      for (const item of selectedItems) {
        if (item.source_type === "library" && item.library_file_id) {
          libraryItems.push(item);
        } else if (item.root_id && item.rel_path) {
          const list = byRoot.get(item.root_id) ?? [];
          list.push(item.rel_path);
          byRoot.set(item.root_id, list);
        }
      }
      for (const [root, paths] of byRoot) {
        await addWorkspaceFileContext(workspace.id, { root, paths, status: "confirmed" });
      }
      for (const item of libraryItems) {
        await addWorkspaceContext(workspace.id, {
          kind: "library",
          ref_id: item.library_file_id!,
          status: "confirmed",
          title: item.name,
          description: item.provenance,
          metadata: {
            origin: "file_hub",
            file_id: item.library_file_id,
          },
        });
      }
      toast("Selected file context was sent to Flow", "ok");
      navigate("/workspace");
    } catch (error) {
      toast(error instanceof Error ? error.message : String(error), "err");
    } finally {
      setSelectionBusy(false);
    }
  }, [navigate, selectedItems, sessionId, toast]);

  const importSelectedToLibrary = useCallback(async () => {
    const candidates = selectedItems.filter(
      (item) => item.source_type !== "library" && item.kind === "file" && item.root_id && item.rel_path,
    );
    if (!candidates.length) {
      toast("No selected local files can be imported into Library", "info");
      return;
    }
    setSelectionBusy(true);
    try {
      for (const item of candidates) {
        await importLibrarySourceFile({
          root: item.root_id!,
          path: item.rel_path!,
          source: item.provenance,
        });
      }
      toast(`Imported ${candidates.length} file${candidates.length > 1 ? "s" : ""} into Library`, "ok");
    } catch (error) {
      toast(error instanceof Error ? error.message : String(error), "err");
    } finally {
      setSelectionBusy(false);
    }
  }, [selectedItems, toast]);

  return (
    <div className="mx-auto max-w-6xl space-y-6">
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
            ["summarize", "Summarize"],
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

      <FileHubSelectionBasket
        items={selectedItems}
        busy={selectionBusy}
        onRemove={(id) => setSelectedItems((prev) => prev.filter((item) => item.id !== id))}
        onClear={() => setSelectedItems([])}
        onSummarize={() => sendItemsToChat("Summarize these selected files and explain the important points.")}
        onSendChat={() => sendItemsToChat()}
        onSendFlow={() => void sendItemsToFlow()}
        onImportLibrary={() => void importSelectedToLibrary()}
      />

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
          renderEntryActions={(entry, entryRelPath) => {
            const item = itemFromWorkspaceEntry(entry, entryRelPath, cloudRootId, "mounted");
            return (
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  className="rounded-lg border border-surface-border px-2 py-1 text-xs font-semibold text-ink-muted hover:border-brand hover:text-brand"
                  onClick={() => addSelectedItem(item)}
                >
                  Select
                </button>
                {entry.type === "file" ? (
                  <button
                    type="button"
                    className="rounded-lg border border-brand/30 px-2 py-1 text-xs font-semibold text-brand hover:bg-brand/5"
                    onClick={() => {
                      addSelectedItem(item);
                      sendItemsToChat("Summarize this mounted-drive file.", [item]);
                    }}
                  >
                    Summarize
                  </button>
                ) : null}
              </div>
            );
          }}
        />
      )}

      {(view === "library" || view === "library-sources" || view === "library-source-search") && (
        <Library
          toast={toast}
          basePath={`${FILE_HUB_BASE}/library`}
          embedded
          onSelectLibraryFile={(file) => addSelectedItem(itemFromLibraryRecord(file))}
          onSelectSourceFile={(entry, rootId, relPath) => addSelectedItem(itemFromWorkspaceEntry(entry, relPath, rootId, "local"))}
          onSelectSourceSearchHit={(hit, rootId) => addSelectedItem(itemFromSearchHit(hit, rootId))}
        />
      )}

      {view === "search" && (
        <SmartSearch
          onSelectHit={(hit, rootId) => addSelectedItem(itemFromSearchHit(hit, rootId))}
          onSummarizeHit={(hit, rootId) => {
            addSelectedItem(itemFromSearchHit(hit, rootId));
            sendItemsToChat("Summarize this search result.", [itemFromSearchHit(hit, rootId)]);
          }}
        />
      )}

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
            renderEntryActions={(entry, entryRelPath) => {
              const item = itemFromWorkspaceEntry(entry, entryRelPath, rootId, "local");
              return (
                <div className="flex justify-end gap-2">
                  <button
                    type="button"
                    className="rounded-lg border border-surface-border px-2 py-1 text-xs font-semibold text-ink-muted hover:border-brand hover:text-brand"
                    onClick={() => addSelectedItem(item)}
                  >
                    Select
                  </button>
                  {entry.type === "file" ? (
                    <button
                      type="button"
                      className="rounded-lg border border-brand/30 px-2 py-1 text-xs font-semibold text-brand hover:bg-brand/5"
                      onClick={() => {
                        addSelectedItem(item);
                        sendItemsToChat("Summarize this local file.", [item]);
                      }}
                    >
                      Summarize
                    </button>
                  ) : null}
                </div>
              );
            }}
          />
        </>
      )}

      {view === "summarize" && <Summarize toast={toast} embedded />}

      {view === "organize" && <Organize toast={toast} embedded />}
    </div>
  );
}

export function Storage(props: { toast: (m: string, t?: "ok" | "err" | "info") => void }) {
  return <FileHub {...props} />;
}
