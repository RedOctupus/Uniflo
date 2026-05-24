import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useWorkspaceRoots } from "@/hooks/useWorkspaceRoots";
import { runWorkspaceSemanticSearch } from "@/lib/workspaceSemanticSearch";
import {
  archiveLibraryFile,
  createLibrarySnapshot,
  deleteLibraryFile,
  deleteLibrarySnapshot,
  downloadLibraryFile,
  fetchLibraryFileContent,
  fetchLibraryFiles,
  fetchLibrarySnapshots,
  fetchWorkspaceList,
  importLibrarySourceFile,
  restoreLibrarySnapshot,
  searchLibraryFiles,
  type LibraryRecord,
  type LibrarySnapshotRecord,
  type WorkspaceEntry,
  type WorkspaceRootInfo,
  type WorkspaceSearchHit,
  unarchiveLibraryFile,
  updateLibraryFileMetadata,
  uploadLibraryFiles,
} from "@/lib/api";
import { FALLBACK_BUILTIN_ROOTS } from "@/lib/workspaceRootsFallback";

type LibraryView = "collection" | "sources" | "source-search";
type CollectionGroup = { dayKey: string; label: string; items: LibraryRecord[] };

const SOURCE_ROOT_KEY = "uniflo.librarySourceRootId";
const SOURCE_SEARCH_ROOT_KEY = "uniflo.librarySourceSearchRootId";

function formatBytes(n: number | null | undefined): string {
  if (n == null || Number.isNaN(n)) return "-";
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  if (n < 1024 * 1024 * 1024) return `${(n / (1024 * 1024)).toFixed(1)} MB`;
  return `${(n / (1024 * 1024 * 1024)).toFixed(2)} GB`;
}

function formatTime(raw: string | null | undefined): string {
  if (!raw) return "-";
  const d = new Date(raw);
  if (Number.isNaN(d.getTime())) return raw;
  return d.toLocaleString();
}

function collectionDayKey(raw: string | null | undefined): string {
  if (!raw) return "unknown";
  const d = new Date(raw);
  if (Number.isNaN(d.getTime())) return "unknown";
  const year = d.getFullYear();
  const month = `${d.getMonth() + 1}`.padStart(2, "0");
  const day = `${d.getDate()}`.padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function collectionDayLabel(dayKey: string): string {
  return dayKey === "unknown" ? "Date added unknown" : `${dayKey} added`;
}

function pathToView(pathname: string, basePath: string): LibraryView {
  if (pathname.startsWith(`${basePath}/source-search`)) return "source-search";
  if (pathname.startsWith(`${basePath}/sources`)) return "sources";
  return "collection";
}

function loadSavedRoot(key: string): string {
  try {
    const value = localStorage.getItem(key);
    if (value && value.length > 0) return value;
  } catch {
    /* ignore */
  }
  return "workspace";
}

function allowedSourceRoots(
  roots: WorkspaceRootInfo[],
  rootsLoad: "pending" | "ok" | "err",
): WorkspaceRootInfo[] {
  const filtered = roots.filter((root) => {
    const source = root.source ?? "builtin";
    if (source === "extra") return root.available !== false;
    return root.id === "workspace" || root.id === "home";
  });
  if (filtered.length > 0) return filtered;
  if (rootsLoad === "pending") return [];
  return FALLBACK_BUILTIN_ROOTS.filter((root) => root.id === "workspace" || root.id === "home");
}

function TabButton({
  active,
  label,
  onClick,
}: {
  active: boolean;
  label: string;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={[
        "rounded-xl px-4 py-2 text-sm font-semibold transition",
        active
          ? "bg-brand text-white shadow-sm"
          : "bg-white text-ink-muted hover:bg-surface-card hover:text-ink dark:bg-ink dark:hover:text-slate-200",
      ].join(" ")}
    >
      {label}
    </button>
  );
}

export function Library({
  toast,
  basePath = "/file-hub/library",
  embedded = false,
  onSelectLibraryFile,
  onSelectSourceFile,
  onSelectSourceSearchHit,
}: {
  toast: (m: string, t?: "ok" | "err" | "info") => void;
  basePath?: string;
  embedded?: boolean;
  onSelectLibraryFile?: (file: LibraryRecord) => void;
  onSelectSourceFile?: (entry: WorkspaceEntry, rootId: string, relPath: string) => void;
  onSelectSourceSearchHit?: (hit: WorkspaceSearchHit, rootId: string) => void;
}) {
  const location = useLocation();
  const navigate = useNavigate();
  const view = pathToView(location.pathname, basePath);
  const { roots, rootsLoad, refetchRoots } = useWorkspaceRoots();
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const sourceRoots = useMemo(() => allowedSourceRoots(roots, rootsLoad), [roots, rootsLoad]);

  const [collectionQuery, setCollectionQuery] = useState("");
  const [includeArchived, setIncludeArchived] = useState(false);
  const [includeDeleted, setIncludeDeleted] = useState(false);
  const [collectionItems, setCollectionItems] = useState<LibraryRecord[]>([]);
  const [collectionLoading, setCollectionLoading] = useState(false);
  const [collectionError, setCollectionError] = useState<string | null>(null);
  const [actionKey, setActionKey] = useState<string | null>(null);
  const [expandedFileId, setExpandedFileId] = useState<string | null>(null);
  const [expandedContent, setExpandedContent] = useState("");
  const [contentLoading, setContentLoading] = useState(false);
  const [snapshots, setSnapshots] = useState<LibrarySnapshotRecord[]>([]);
  const [snapshotsLoading, setSnapshotsLoading] = useState(false);
  const [snapshotsError, setSnapshotsError] = useState<string | null>(null);

  const [sourceRootId, setSourceRootId] = useState(() => loadSavedRoot(SOURCE_ROOT_KEY));
  const [sourcePath, setSourcePath] = useState("");
  const [sourceEntries, setSourceEntries] = useState<WorkspaceEntry[]>([]);
  const [sourceLoading, setSourceLoading] = useState(false);
  const [sourceError, setSourceError] = useState<string | null>(null);
  const [sourceTruncated, setSourceTruncated] = useState(false);
  const [sourceRootAbs, setSourceRootAbs] = useState<Record<string, string>>({});

  const [sourceSearchRootId, setSourceSearchRootId] = useState(() => loadSavedRoot(SOURCE_SEARCH_ROOT_KEY));
  const [sourceSearchQuery, setSourceSearchQuery] = useState("");
  const [sourceSearchHits, setSourceSearchHits] = useState<WorkspaceSearchHit[]>([]);
  const [sourceSearchLoading, setSourceSearchLoading] = useState(false);
  const [sourceSearchError, setSourceSearchError] = useState<string | null>(null);
  const [sourceSearchScanned, setSourceSearchScanned] = useState(0);
  const [sourceSearchTruncated, setSourceSearchTruncated] = useState(false);
  const [sourceSearchRan, setSourceSearchRan] = useState(false);

  useEffect(() => {
    if (!sourceRoots.length) return;
    if (!sourceRoots.some((root) => root.id === sourceRootId)) {
      const fallback = sourceRoots.find((root) => root.id === "workspace")?.id ?? sourceRoots[0]!.id;
      setSourceRootId(fallback);
    }
    if (!sourceRoots.some((root) => root.id === sourceSearchRootId)) {
      const fallback = sourceRoots.find((root) => root.id === "workspace")?.id ?? sourceRoots[0]!.id;
      setSourceSearchRootId(fallback);
    }
  }, [sourceRoots, sourceRootId, sourceSearchRootId]);

  const persistSourceRoot = (next: string) => {
    setSourceRootId(next);
    setSourcePath("");
    try {
      localStorage.setItem(SOURCE_ROOT_KEY, next);
    } catch {
      /* ignore */
    }
  };

  const persistSourceSearchRoot = (next: string) => {
    setSourceSearchRootId(next);
    try {
      localStorage.setItem(SOURCE_SEARCH_ROOT_KEY, next);
    } catch {
      /* ignore */
    }
  };

  const loadCollection = useCallback(async () => {
    setCollectionLoading(true);
    setCollectionError(null);
    try {
      const trimmed = collectionQuery.trim();
      const response = trimmed
        ? await searchLibraryFiles({
            query: trimmed,
            includeArchived,
            includeDeleted,
            limit: 200,
          })
        : await fetchLibraryFiles({
            includeArchived,
            includeDeleted,
            limit: 200,
          });
      setCollectionItems(response.data);
    } catch (error) {
      setCollectionError(error instanceof Error ? error.message : String(error));
      setCollectionItems([]);
    } finally {
      setCollectionLoading(false);
    }
  }, [collectionQuery, includeArchived, includeDeleted]);

  useEffect(() => {
    void loadCollection();
  }, [loadCollection]);

  const groupedCollectionItems = useMemo<CollectionGroup[]>(() => {
    const sorted = [...collectionItems].sort((left, right) => {
      const leftTime = new Date(left.created_at).getTime();
      const rightTime = new Date(right.created_at).getTime();
      return (Number.isNaN(rightTime) ? 0 : rightTime) - (Number.isNaN(leftTime) ? 0 : leftTime);
    });
    const groups: CollectionGroup[] = [];
    for (const item of sorted) {
      const dayKey = collectionDayKey(item.created_at);
      const current = groups[groups.length - 1];
      if (!current || current.dayKey !== dayKey) {
        groups.push({ dayKey, label: collectionDayLabel(dayKey), items: [item] });
      } else {
        current.items.push(item);
      }
    }
    return groups;
  }, [collectionItems]);

  const loadSnapshots = useCallback(async () => {
    setSnapshotsLoading(true);
    setSnapshotsError(null);
    try {
      const response = await fetchLibrarySnapshots();
      setSnapshots(response.data);
    } catch (error) {
      setSnapshotsError(error instanceof Error ? error.message : String(error));
      setSnapshots([]);
    } finally {
      setSnapshotsLoading(false);
    }
  }, []);

  useEffect(() => {
    if (view === "collection") {
      void loadSnapshots();
    }
  }, [loadSnapshots, view]);

  const loadSourceList = useCallback(async () => {
    if (!sourceRootId) return;
    setSourceLoading(true);
    setSourceError(null);
    try {
      const response = await fetchWorkspaceList(sourcePath, sourceRootId);
      setSourceEntries(response.entries);
      setSourceTruncated(response.truncated);
      if (response.root_abs) {
        setSourceRootAbs((prev) =>
          prev[sourceRootId] === response.root_abs ? prev : { ...prev, [sourceRootId]: response.root_abs! },
        );
      }
    } catch (error) {
      setSourceError(error instanceof Error ? error.message : String(error));
      setSourceEntries([]);
      setSourceTruncated(false);
    } finally {
      setSourceLoading(false);
    }
  }, [sourcePath, sourceRootId]);

  useEffect(() => {
    if (view === "sources") {
      void loadSourceList();
    }
  }, [loadSourceList, view]);

  const openView = (next: LibraryView) => {
    if (next === "collection") navigate(basePath);
    if (next === "sources") navigate(`${basePath}/sources`);
    if (next === "source-search") navigate(`${basePath}/source-search`);
  };

  const uploadSelectedFiles = async (files: File[]) => {
    if (!files.length) return;
    setActionKey("upload");
    try {
      const created = await uploadLibraryFiles(files);
      toast(`Added ${created.length} files`, "ok");
      await loadCollection();
      openView("collection");
    } catch (error) {
      toast(error instanceof Error ? error.message : String(error), "err");
    } finally {
      setActionKey(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const importFromSource = async (root: string, path: string) => {
    const key = `import:${root}:${path}`;
    setActionKey(key);
    try {
      const record = await importLibrarySourceFile({ root, path });
      toast(`Imported ${record.display_name}`, "ok");
      await loadCollection();
    } catch (error) {
      toast(error instanceof Error ? error.message : String(error), "err");
    } finally {
      setActionKey(null);
    }
  };

  const createSnapshot = async () => {
    setActionKey("snapshot:create");
    try {
      const snapshot = await createLibrarySnapshot();
      toast(`Library snapshot created ${snapshot.snapshot_id}`, "ok");
      await loadSnapshots();
    } catch (error) {
      toast(error instanceof Error ? error.message : String(error), "err");
    } finally {
      setActionKey(null);
    }
  };

  const restoreSnapshot = async (snapshotId: string) => {
    if (!window.confirm("Restoring a snapshot will overwrite the current library index, files, extracted content, and trash state. Continue?")) {
      return;
    }
    setActionKey(`snapshot:restore:${snapshotId}`);
    try {
      await restoreLibrarySnapshot(snapshotId);
      toast(`Library snapshot restored ${snapshotId}`, "ok");
      await Promise.all([loadCollection(), loadSnapshots()]);
    } catch (error) {
      toast(error instanceof Error ? error.message : String(error), "err");
    } finally {
      setActionKey(null);
    }
  };

  const removeSnapshot = async (snapshotId: string) => {
    if (!window.confirm("After deleting this snapshot, it cannot be used to restore the library. Continue?")) {
      return;
    }
    setActionKey(`snapshot:delete:${snapshotId}`);
    try {
      await deleteLibrarySnapshot(snapshotId);
      toast(`Library snapshot deleted ${snapshotId}`, "ok");
      await loadSnapshots();
    } catch (error) {
      toast(error instanceof Error ? error.message : String(error), "err");
    } finally {
      setActionKey(null);
    }
  };

  const triggerDownload = async (file: LibraryRecord) => {
    const key = `download:${file.file_id}`;
    setActionKey(key);
    try {
      const blob = await downloadLibraryFile(file.file_id);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = file.filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch (error) {
      toast(error instanceof Error ? error.message : String(error), "err");
    } finally {
      setActionKey(null);
    }
  };

  const toggleExpanded = async (fileId: string) => {
    if (expandedFileId === fileId) {
      setExpandedFileId(null);
      setExpandedContent("");
      return;
    }
    setExpandedFileId(fileId);
    setContentLoading(true);
    try {
      const content = await fetchLibraryFileContent(fileId);
      setExpandedContent(content);
    } catch (error) {
      setExpandedContent(error instanceof Error ? error.message : String(error));
    } finally {
      setContentLoading(false);
    }
  };

  const mutateFile = async (
    kind: "archive" | "unarchive" | "delete",
    file: LibraryRecord,
  ) => {
    setActionKey(`${kind}:${file.file_id}`);
    try {
      if (kind === "archive") await archiveLibraryFile(file.file_id);
      if (kind === "unarchive") await unarchiveLibraryFile(file.file_id);
      if (kind === "delete") await deleteLibraryFile(file.file_id);
      toast(
        kind === "archive"
          ? `Archived ${file.display_name}`
          : kind === "unarchive"
            ? `Restored ${file.display_name}`
            : `Soft-deleted ${file.display_name}`,
        "ok",
      );
      await loadCollection();
    } catch (error) {
      toast(error instanceof Error ? error.message : String(error), "err");
    } finally {
      setActionKey(null);
    }
  };

  const editTags = async (file: LibraryRecord) => {
    const next = window.prompt("Enter tags separated by commas. Leave blank to clear tags.", file.tags.join(", "));
    if (next === null) return;
    setActionKey(`tags:${file.file_id}`);
    try {
      const updated = await updateLibraryFileMetadata(file.file_id, { tags: next });
      toast(
        updated.tags.length > 0
          ? `Updated ${updated.display_name} tags`
          : `Cleared ${updated.display_name} tags`,
        "ok",
      );
      await loadCollection();
    } catch (error) {
      toast(error instanceof Error ? error.message : String(error), "err");
    } finally {
      setActionKey(null);
    }
  };

  const runSourceSearch = async () => {
    const trimmed = sourceSearchQuery.trim();
    if (!trimmed) {
      setSourceSearchError("请输入搜索描述或关键词");
      return;
    }
    setSourceSearchLoading(true);
    setSourceSearchError(null);
    setSourceSearchRan(true);
    try {
      const result = await runWorkspaceSemanticSearch(trimmed, sourceSearchRootId, {
        scope: "path",
        semanticLiteral: false,
      });
      setSourceSearchHits(result.hits);
      setSourceSearchScanned(result.scanned);
      setSourceSearchTruncated(result.truncated);
      if (result.semanticWarning === "no_llm") {
        setSourceSearchError(
          "未配置大模型，仅做了文件名/路径关键词粗筛。请在 serve 配置 API 密钥后重启，或使用 File Hub → Search 页开启完整语义搜索。",
        );
      }
    } catch (error) {
      setSourceSearchError(error instanceof Error ? error.message : String(error));
      setSourceSearchHits([]);
      setSourceSearchScanned(0);
      setSourceSearchTruncated(false);
    } finally {
      setSourceSearchLoading(false);
    }
  };

  const sourceRootMeta = sourceRoots.find((root) => root.id === sourceRootId);
  const sourceSearchRootMeta = sourceRoots.find((root) => root.id === sourceSearchRootId);
  const sourceCrumbs = sourcePath ? sourcePath.split("/").filter(Boolean) : [];

  return (
    <div className={embedded ? "space-y-6" : "mx-auto max-w-6xl space-y-6"}>
      <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        {!embedded ? (
          <div>
            <h1 className="text-2xl font-bold text-ink dark:text-white">UniFlo Library</h1>
          </div>
        ) : (
          <div>
            <p className="text-sm font-semibold text-ink dark:text-white">UniFlo Library</p>
          </div>
        )}
        <div className="flex flex-wrap gap-2 rounded-2xl border border-surface-border bg-surface-card/70 p-2 dark:bg-ink">
          <TabButton active={view === "collection"} label="Library" onClick={() => openView("collection")} />
          <TabButton active={view === "sources"} label="Import Sources" onClick={() => openView("sources")} />
          <TabButton active={view === "source-search"} label="Source Search" onClick={() => openView("source-search")} />
        </div>
      </div>

      {view === "collection" && (
        <section className="space-y-5">
          <div className="rounded-2xl border border-surface-border bg-white p-4 shadow-sm dark:bg-ink">
            <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
              <div>
                <p className="font-semibold text-ink dark:text-white">Library Snapshots</p>
                <p className="mt-1 text-sm text-ink-muted">
                  Snapshots save the current library index, files, extracted content, and trash state. Create one before large cleanups so you can restore later.
                </p>
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  className="rounded-xl border border-surface-border px-3 py-2 text-sm font-medium text-ink-muted hover:border-brand hover:text-brand"
                  onClick={() => void loadSnapshots()}
                  disabled={snapshotsLoading || actionKey !== null}
                >
                  Refresh snapshots
                </button>
                <button
                  type="button"
                  className="btn-brand !py-2"
                  onClick={() => void createSnapshot()}
                  disabled={actionKey !== null}
                >
                  {actionKey === "snapshot:create" ? "Creating..." : "Create snapshot"}
                </button>
              </div>
            </div>

            {snapshotsError ? <p className="mt-3 text-sm text-danger">{snapshotsError}</p> : null}

            <div className="mt-4 space-y-3">
              {snapshotsLoading && snapshots.length === 0 ? (
                <p className="text-sm text-ink-muted">Loading snapshots...</p>
              ) : snapshots.length === 0 ? (
                <p className="text-sm text-ink-muted">No library snapshots yet.</p>
              ) : (
                snapshots.slice(0, 5).map((snapshot) => (
                  <article
                    key={snapshot.snapshot_id}
                    className="rounded-xl border border-surface-border bg-surface-card/40 p-4"
                  >
                    <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
                      <div className="min-w-0 flex-1">
                        <p className="font-medium text-ink dark:text-slate-100">{snapshot.snapshot_id}</p>
                        <p className="mt-1 text-xs text-ink-muted">
                          {formatTime(snapshot.created_at)} · {snapshot.record_count} records · active{" "}
                          {snapshot.active_count} / archived {snapshot.archived_count} / deleted{" "}
                          {snapshot.deleted_count}
                        </p>
                        {snapshot.restored_at ? (
                          <p className="mt-1 text-xs text-ink-muted">
                            Last restored: {formatTime(snapshot.restored_at)}
                          </p>
                        ) : null}
                      </div>
                      <div className="flex flex-wrap gap-2">
                        <button
                          type="button"
                          disabled={actionKey !== null}
                          className="rounded-lg border border-surface-border px-3 py-2 text-sm font-medium text-ink-muted hover:border-brand hover:text-brand"
                          onClick={() => void restoreSnapshot(snapshot.snapshot_id)}
                        >
                          {actionKey === `snapshot:restore:${snapshot.snapshot_id}` ? "Restoring..." : "Restore this snapshot"}
                        </button>
                        <button
                          type="button"
                          disabled={actionKey !== null}
                          className="rounded-lg border border-danger/30 px-3 py-2 text-sm font-medium text-danger hover:bg-danger/5"
                          onClick={() => void removeSnapshot(snapshot.snapshot_id)}
                        >
                          {actionKey === `snapshot:delete:${snapshot.snapshot_id}` ? "Deleting..." : "Delete snapshot"}
                        </button>
                      </div>
                    </div>
                  </article>
                ))
              )}
            </div>
          </div>

          <div className="rounded-2xl border border-surface-border bg-white p-4 shadow-sm dark:bg-ink">
            <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
              <div className="flex min-w-0 flex-1 items-center gap-2 rounded-full border border-surface-border bg-surface-card/60 px-3 py-2">
                <span className="text-ink-muted">⌕</span>
                <input
                  value={collectionQuery}
                  onChange={(event) => setCollectionQuery(event.target.value)}
                  onKeyDown={(event) => event.key === "Enter" && void loadCollection()}
                  placeholder="Use spaces for multiple terms; metadata allows minor typos; extracted text is searchable"
                  className="min-w-0 flex-1 bg-transparent text-sm outline-none dark:text-white"
                />
                <button
                  type="button"
                  className="text-sm font-medium text-brand hover:underline"
                  onClick={() => void loadCollection()}
                >
                  Search
                </button>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() => setIncludeArchived((value) => !value)}
                  className={[
                    "rounded-full px-3 py-1.5 text-xs font-semibold transition",
                    includeArchived
                      ? "bg-brand text-white"
                      : "border border-surface-border bg-surface-card text-ink-muted",
                  ].join(" ")}
                >
                  {includeArchived ? "Include archived" : "Hide archived"}
                </button>
                <button
                  type="button"
                  onClick={() => setIncludeDeleted((value) => !value)}
                  className={[
                    "rounded-full px-3 py-1.5 text-xs font-semibold transition",
                    includeDeleted
                      ? "bg-brand text-white"
                      : "border border-surface-border bg-surface-card text-ink-muted",
                  ].join(" ")}
                >
                  {includeDeleted ? "Include deleted" : "Hide deleted"}
                </button>
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  disabled={actionKey === "upload"}
                  className="btn-brand !py-2"
                >
                  {actionKey === "upload" ? "Uploading..." : "Upload to library"}
                </button>
                <input
                  ref={fileInputRef}
                  type="file"
                  multiple
                  className="hidden"
                  onChange={(event) => void uploadSelectedFiles(Array.from(event.target.files ?? []))}
                />
              </div>
            </div>
          </div>

          {collectionError ? (
            <p className="rounded-xl border border-danger/30 bg-danger/5 px-4 py-3 text-sm text-danger">
              {collectionError}
            </p>
          ) : null}

          {collectionLoading ? (
            <div className="rounded-2xl border border-surface-border bg-white px-6 py-12 text-center text-sm text-ink-muted dark:bg-ink">
              Loading library...
            </div>
          ) : groupedCollectionItems.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-surface-border bg-surface-card/30 px-6 py-12 text-center text-sm text-ink-muted">
              No matching library files. Upload directly or use Import Sources to copy local files into the library.
            </div>
          ) : (
            <div className="space-y-6">
              {groupedCollectionItems.map((group) => (
                <section key={group.dayKey} className="space-y-3">
                  <div className="flex items-center gap-3">
                    <div className="h-px flex-1 bg-surface-border" />
                    <p className="shrink-0 text-xs font-semibold uppercase tracking-[0.18em] text-ink-muted">
                      {group.label} · {group.items.length}
                    </p>
                    <div className="h-px flex-1 bg-surface-border" />
                  </div>

                  <div className="space-y-4">
                    {group.items.map((file) => {
                      const busy =
                        actionKey === `download:${file.file_id}` ||
                        actionKey === `archive:${file.file_id}` ||
                        actionKey === `unarchive:${file.file_id}` ||
                        actionKey === `delete:${file.file_id}` ||
                        actionKey === `tags:${file.file_id}`;
                      return (
                        <article
                          key={file.file_id}
                          className="rounded-2xl border border-surface-border bg-white p-5 shadow-sm dark:bg-ink"
                        >
                          <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
                            <div className="min-w-0 flex-1">
                              <div className="flex flex-wrap items-center gap-2">
                                <h2 className="truncate text-lg font-semibold text-ink dark:text-white">
                                  {file.display_name}
                                </h2>
                                <span className="rounded-full bg-surface-card px-2.5 py-1 text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
                                  {file.status}
                                </span>
                                {file.category ? (
                                  <span className="rounded-full bg-brand/10 px-2.5 py-1 text-[11px] font-semibold text-brand">
                                    {file.category}
                                  </span>
                                ) : null}
                              </div>
                              <p className="mt-1 text-sm text-ink-muted">
                                {file.filename} · {file.mime} · {formatBytes(file.size)}
                              </p>
                              <p className="mt-1 text-xs text-ink-muted">
                                added {formatTime(file.created_at)} · Updated {formatTime(file.updated_at)}
                              </p>
                              {file.source ? (
                                <p className="mt-2 break-all text-xs text-ink-muted">Source: {file.source}</p>
                              ) : null}
                              {file.deleted_at ? (
                                <p className="mt-2 text-xs text-danger">
                                  Soft-deleted, scheduled purge: {formatTime(file.purge_after)}
                                </p>
                              ) : null}
                              <div className="mt-3 flex flex-wrap items-center gap-2">
                                {file.tags.length > 0 ? (
                                  file.tags.map((tag) => (
                                    <span
                                      key={tag}
                                      className="rounded-full border border-surface-border bg-surface-card px-2.5 py-1 text-[11px] font-medium text-ink-muted"
                                    >
                                      {tag}
                                    </span>
                                  ))
                                ) : (
                                  <span className="text-xs text-ink-muted">No tags</span>
                                )}
                              </div>
                              {(file.snippet || file.preview) && (
                                <p className="mt-3 whitespace-pre-wrap text-sm leading-6 text-ink dark:text-slate-100">
                                  {(file.snippet || file.preview).slice(0, 320)}
                                </p>
                              )}
                            </div>

                            <div className="flex shrink-0 flex-wrap gap-2">
                              {onSelectLibraryFile ? (
                                <button
                                  type="button"
                                  disabled={busy}
                                  className="rounded-lg border border-brand/30 px-3 py-2 text-sm font-medium text-brand hover:bg-brand/5"
                                  onClick={() => onSelectLibraryFile(file)}
                                >
                                  Select
                                </button>
                              ) : null}
                              <button
                                type="button"
                                className="rounded-lg border border-surface-border px-3 py-2 text-sm font-medium text-ink-muted hover:border-brand hover:text-brand"
                                onClick={() => void toggleExpanded(file.file_id)}
                              >
                                {expandedFileId === file.file_id ? "Collapse content" : "View content"}
                              </button>
                              <button
                                type="button"
                                disabled={busy}
                                className="rounded-lg border border-surface-border px-3 py-2 text-sm font-medium text-ink-muted hover:border-brand hover:text-brand"
                                onClick={() => void triggerDownload(file)}
                              >
                                {actionKey === `download:${file.file_id}` ? "Downloading..." : "Download original"}
                              </button>
                              {file.status !== "deleted" ? (
                                <button
                                  type="button"
                                  disabled={busy}
                                  className="rounded-lg border border-surface-border px-3 py-2 text-sm font-medium text-ink-muted hover:border-brand hover:text-brand"
                                  onClick={() => void editTags(file)}
                                >
                                  {actionKey === `tags:${file.file_id}` ? "Saving..." : "Edit tags"}
                                </button>
                              ) : null}
                              {file.status === "active" ? (
                                <button
                                  type="button"
                                  disabled={busy}
                                  className="rounded-lg border border-surface-border px-3 py-2 text-sm font-medium text-ink-muted hover:border-brand hover:text-brand"
                                  onClick={() => void mutateFile("archive", file)}
                                >
                                  Archive
                                </button>
                              ) : null}
                              {file.status === "archived" ? (
                                <button
                                  type="button"
                                  disabled={busy}
                                  className="rounded-lg border border-surface-border px-3 py-2 text-sm font-medium text-ink-muted hover:border-brand hover:text-brand"
                                  onClick={() => void mutateFile("unarchive", file)}
                                >
                                  Restore
                                </button>
                              ) : null}
                              {file.status !== "deleted" ? (
                                <button
                                  type="button"
                                  disabled={busy}
                                  className="rounded-lg border border-danger/30 px-3 py-2 text-sm font-medium text-danger hover:bg-danger/5"
                                  onClick={() => void mutateFile("delete", file)}
                                >
                                  Soft Delete
                                </button>
                              ) : null}
                            </div>
                          </div>

                          {expandedFileId === file.file_id ? (
                            <div className="mt-4 rounded-xl border border-surface-border bg-surface-card/40 p-4">
                              <p className="mb-2 text-xs font-semibold text-ink-muted">Extracted content</p>
                              <pre className="max-h-80 overflow-auto whitespace-pre-wrap text-sm leading-6 text-ink dark:text-slate-100">
                                {contentLoading ? "Loading content..." : expandedContent || "(empty content)"}
                              </pre>
                            </div>
                          ) : null}
                        </article>
                      );
                    })}
                  </div>
                </section>
              ))}
            </div>
          )}
        </section>
      )}

      {view === "sources" && (
        <section className="space-y-5">
          <div className="rounded-2xl border border-surface-border bg-white p-4 shadow-sm dark:bg-ink">
            <p className="text-sm text-ink-muted">
              Only allowed import roots are shown here: workspace, home, and extra mounted roots. Media and data roots are not shown as user document sources.
            </p>
          </div>

          <div className="rounded-2xl border border-surface-border bg-white p-4 shadow-sm dark:bg-ink">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
              <label className="flex min-w-0 flex-1 flex-col gap-1">
                <span className="text-sm font-medium text-ink dark:text-slate-100">Source root</span>
                <select
                  value={sourceRootId}
                  onChange={(event) => persistSourceRoot(event.target.value)}
                  className="rounded-xl border border-surface-border bg-white px-3 py-2 text-sm text-ink outline-none dark:bg-ink dark:text-slate-100"
                >
                  {rootsLoad === "pending" && sourceRoots.length === 0 ? (
                    <option value={sourceRootId}>Loading...</option>
                  ) : sourceRoots.length === 0 ? (
                    <option value="workspace">No available source roots</option>
                  ) : (
                    sourceRoots.map((root) => (
                      <option key={root.id} value={root.id}>
                        {root.label}
                      </option>
                    ))
                  )}
                </select>
              </label>
              <div className="flex gap-2">
                <button
                  type="button"
                  className="rounded-xl border border-surface-border px-3 py-2 text-sm font-medium text-ink-muted hover:border-brand hover:text-brand"
                  onClick={() => void refetchRoots()}
                >
                  Refresh source roots
                </button>
                <button
                  type="button"
                  className="rounded-xl border border-surface-border px-3 py-2 text-sm font-medium text-ink-muted hover:border-brand hover:text-brand"
                  onClick={() => void loadSourceList()}
                >
                  Refresh directory
                </button>
              </div>
            </div>

            <p className="mt-3 rounded-xl border border-surface-border bg-surface-card/70 px-4 py-3 text-sm text-ink-muted">
              <span className="block">{sourceRootMeta?.description ?? "Local source directory allowed by the server."}</span>
              <span className="mt-1 block break-all">
                Root path:{" "}
                <code className="text-ink dark:text-slate-100">
                  {sourceRootAbs[sourceRootId] ?? sourceRootMeta?.path ?? ""}
                </code>
              </span>
              {sourcePath ? (
                <span className="mt-1 block break-all">
                  Current directory: <code className="text-ink dark:text-slate-100">{sourcePath}</code>
                </span>
              ) : null}
            </p>

            <nav className="mt-3 flex flex-wrap items-center gap-1 text-sm">
              <button
                type="button"
                className="font-medium text-brand hover:underline"
                onClick={() => setSourcePath("")}
              >
                Root
              </button>
              {sourceCrumbs.map((crumb, index) => {
                const nextPath = sourceCrumbs.slice(0, index + 1).join("/");
                return (
                  <span key={nextPath} className="flex items-center gap-1">
                    <span className="text-ink-muted">/</span>
                    <button
                      type="button"
                      className="text-brand hover:underline"
                      onClick={() => setSourcePath(nextPath)}
                    >
                      {crumb}
                    </button>
                  </span>
                );
              })}
            </nav>
          </div>

          {sourceError ? (
            <p className="rounded-xl border border-danger/30 bg-danger/5 px-4 py-3 text-sm text-danger">
              {sourceError}
            </p>
          ) : null}

          <div className="overflow-hidden rounded-2xl border border-surface-border bg-white shadow-sm dark:bg-ink">
            {sourceLoading ? (
              <p className="px-4 py-10 text-center text-sm text-ink-muted">Loading directory...</p>
            ) : sourceEntries.length === 0 ? (
              <p className="px-4 py-10 text-center text-sm text-ink-muted">This directory is empty or temporarily unreadable.</p>
            ) : (
              <table className="w-full text-left text-sm">
                <thead className="border-b border-surface-border bg-surface-card/60 text-xs font-semibold text-ink-muted">
                  <tr>
                    <th className="px-4 py-3">Name</th>
                    <th className="px-4 py-3">Type</th>
                    <th className="px-4 py-3">Size</th>
                    <th className="px-4 py-3">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {sourcePath ? (
                    <tr className="border-b border-surface-border/70">
                      <td className="px-4 py-2" colSpan={4}>
                        <button
                          type="button"
                          className="text-brand hover:underline"
                          onClick={() => {
                            const parts = sourcePath.split("/").filter(Boolean);
                            parts.pop();
                            setSourcePath(parts.join("/"));
                          }}
                        >
                          Back to parent directory
                        </button>
                      </td>
                    </tr>
                  ) : null}
                  {sourceEntries.map((entry) => {
                    const relativePath = sourcePath ? `${sourcePath}/${entry.name}` : entry.name;
                    const key = `import:${sourceRootId}:${relativePath}`;
                    return (
                      <tr key={`${entry.type}:${entry.name}`} className="border-b border-surface-border/60 last:border-0">
                        <td className="px-4 py-3 font-medium text-ink dark:text-slate-100">
                          {entry.type === "dir" ? (
                            <button
                              type="button"
                              className="text-brand hover:underline"
                              onClick={() => setSourcePath(relativePath)}
                            >
                              [DIR] {entry.name}
                            </button>
                          ) : (
                            entry.name
                          )}
                        </td>
                        <td className="px-4 py-3 text-ink-muted">{entry.type === "dir" ? "Directory" : "File"}</td>
                        <td className="px-4 py-3 text-ink-muted">
                          {entry.type === "file" ? formatBytes(entry.size) : "-"}
                        </td>
                        <td className="px-4 py-3">
                          {entry.type === "file" ? (
                            <div className="flex flex-wrap gap-2">
                              {onSelectSourceFile ? (
                                <button
                                  type="button"
                                  className="rounded-lg border border-brand/30 px-3 py-1.5 text-xs font-semibold text-brand hover:bg-brand/5"
                                  onClick={() => onSelectSourceFile(entry, sourceRootId, relativePath)}
                                >
                                  Select
                                </button>
                              ) : null}
                              <button
                                type="button"
                                disabled={actionKey === key}
                                className="rounded-lg border border-surface-border px-3 py-1.5 text-xs font-semibold text-ink-muted hover:border-brand hover:text-brand"
                                onClick={() => void importFromSource(sourceRootId, relativePath)}
                              >
                                {actionKey === key ? "Importing..." : "Import to library"}
                              </button>
                            </div>
                          ) : (
                            <span className="text-xs text-ink-muted">-</span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
            {sourceTruncated ? (
              <p className="border-t border-surface-border px-4 py-2 text-xs text-ink-muted">
                This directory listing is truncated. Open subfolders to see more.
              </p>
            ) : null}
          </div>
        </section>
      )}

      {view === "source-search" && (
        <section className="space-y-5">
          <div className="rounded-2xl border border-surface-border bg-white p-4 shadow-sm dark:bg-ink">
            <p className="text-sm text-ink-muted">
              在允许的导入根目录内做<strong className="text-ink dark:text-slate-200">语义搜索</strong>：先用大模型把自然语言描述发散成可能出现在路径/文件名里的词并粗筛，再按文件头片段做 AI 排序（需 serve 已配置模型）。结果可导入资料库，不会移动原文件。
            </p>
          </div>

          <div className="rounded-2xl border border-surface-border bg-white p-4 shadow-sm dark:bg-ink">
            <div className="flex flex-col gap-3">
              <label className="flex flex-col gap-1">
                <span className="text-sm font-medium text-ink dark:text-slate-100">Search scope</span>
                <select
                  value={sourceSearchRootId}
                  onChange={(event) => persistSourceSearchRoot(event.target.value)}
                  className="rounded-xl border border-surface-border bg-white px-3 py-2 text-sm text-ink outline-none dark:bg-ink dark:text-slate-100"
                >
                  {rootsLoad === "pending" && sourceRoots.length === 0 ? (
                    <option value={sourceSearchRootId}>Loading...</option>
                  ) : sourceRoots.length === 0 ? (
                    <option value="workspace">No available source roots</option>
                  ) : (
                    sourceRoots.map((root) => (
                      <option key={root.id} value={root.id}>
                        {root.label}
                      </option>
                    ))
                  )}
                </select>
              </label>
              <p className="text-xs text-ink-muted">
                Current root path:{" "}
                <code className="text-ink dark:text-slate-100">{sourceSearchRootMeta?.path ?? ""}</code>
              </p>

              <div className="flex items-center gap-2 rounded-full border border-surface-border bg-surface-card/60 px-3 py-2">
                <span className="text-ink-muted">⌕</span>
                <input
                  value={sourceSearchQuery}
                  onChange={(event) => setSourceSearchQuery(event.target.value)}
                  onKeyDown={(event) => event.key === "Enter" && void runSourceSearch()}
                  placeholder="用自然语言描述，例如：上学期数据库笔记 pdf"
                  className="min-w-0 flex-1 bg-transparent text-sm outline-none dark:text-white"
                />
                <button
                  type="button"
                  className="text-sm font-medium text-brand hover:underline"
                  onClick={() => void runSourceSearch()}
                >
                  Search
                </button>
              </div>
            </div>
          </div>

          {sourceSearchError ? (
            <p className="rounded-xl border border-danger/30 bg-danger/5 px-4 py-3 text-sm text-danger">
              {sourceSearchError}
            </p>
          ) : null}

          <p className="text-sm text-ink-muted">
            {sourceSearchRan && !sourceSearchLoading
              ? `Found ${sourceSearchHits.length} files, scanned about ${sourceSearchScanned} files${sourceSearchTruncated ? " (scan limit reached)" : ""}`
              : "输入描述后搜索本地源目录（语义 + AI 排序）。"}
          </p>

          {sourceSearchLoading ? (
            <div className="rounded-2xl border border-surface-border bg-white px-6 py-12 text-center text-sm text-ink-muted shadow-sm dark:bg-ink">
              Searching source directories...
            </div>
          ) : sourceSearchRan && sourceSearchHits.length === 0 && !sourceSearchError ? (
            <div className="rounded-2xl border border-dashed border-surface-border bg-surface-card/30 px-6 py-12 text-center text-sm text-ink-muted">
              No results. Try shorter keywords or switch source roots.
            </div>
          ) : sourceSearchHits.length > 0 ? (
            <ul className="space-y-3">
              {sourceSearchHits.map((hit) => {
                const key = `import:${sourceSearchRootId}:${hit.path}`;
                return (
                  <li
                    key={hit.path}
                    className="rounded-2xl border border-surface-border bg-white p-4 shadow-sm dark:bg-ink"
                  >
                    <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
                      <div className="min-w-0 flex-1">
                        <p className="font-semibold text-ink dark:text-slate-100">{hit.name}</p>
                        <p className="mt-1 break-all text-sm text-ink-muted">{hit.path}</p>
                        <p className="mt-1 text-xs text-ink-muted">
                          {formatBytes(hit.size)} · Modified {formatTime(new Date(hit.mtime * 1000).toISOString())}
                        </p>
                      </div>
                      <div className="flex flex-wrap gap-2">
                        {onSelectSourceSearchHit ? (
                          <button
                            type="button"
                            className="rounded-lg border border-brand/30 px-3 py-2 text-sm font-medium text-brand hover:bg-brand/5"
                            onClick={() => onSelectSourceSearchHit(hit, sourceSearchRootId)}
                          >
                            Select
                          </button>
                        ) : null}
                        <button
                          type="button"
                          disabled={actionKey === key}
                          className="rounded-lg border border-surface-border px-3 py-2 text-sm font-medium text-ink-muted hover:border-brand hover:text-brand"
                          onClick={() => void importFromSource(sourceSearchRootId, hit.path)}
                        >
                          {actionKey === key ? "Importing..." : "Import to library"}
                        </button>
                      </div>
                    </div>
                  </li>
                );
              })}
            </ul>
          ) : null}
        </section>
      )}
    </div>
  );
}
