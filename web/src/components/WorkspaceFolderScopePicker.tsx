import { useEffect, useMemo, useRef, useState } from "react";

import {
  fetchWorkspaceList,
  fetchWorkspaceRoots,
  type WorkspaceEntry,
  type WorkspaceRootInfo,
} from "@/lib/api";

export type WorkspaceFolderScopeMode = "turn" | "session" | "default";

export type WorkspaceFolderScope = {
  rootId: string;
  subpath: string;
  mode: WorkspaceFolderScopeMode;
};

type Props = {
  open: boolean;
  value: WorkspaceFolderScope;
  onApply: (scope: WorkspaceFolderScope) => void;
  onClose: () => void;
  title?: string;
  subtitle?: string;
  kicker?: string;
  applyLabel?: string;
  showModeChoices?: boolean;
  excludeRootIds?: string[];
};

function normalizeSubpath(path: string): string {
  return path.replace(/\\/g, "/").split("/").filter(Boolean).join("/");
}

function joinSubpath(base: string, name: string): string {
  const b = normalizeSubpath(base);
  const n = normalizeSubpath(name);
  return b ? `${b}/${n}` : n;
}

function parentSubpath(path: string): string {
  const parts = normalizeSubpath(path).split("/").filter(Boolean);
  parts.pop();
  return parts.join("/");
}

function scopeLabel(root?: WorkspaceRootInfo, rootId?: string, subpath?: string): string {
  const base = root?.label || rootId || "workspace";
  const rel = normalizeSubpath(subpath || "");
  return rel ? `${base} / ${rel}` : base;
}

function parseErrorMessage(e: unknown): string {
  return e instanceof Error ? e.message : String(e);
}

export function WorkspaceFolderScopePicker({
  open,
  value,
  onApply,
  onClose,
  title = "选择文件夹搜索范围",
  subtitle = "只限制 read_file、list_dir、glob、grep；不会改变任务工作区和附件。",
  kicker = "Folder scope",
  applyLabel = "使用此范围",
  showModeChoices = true,
  excludeRootIds = [],
}: Props) {
  const panelRef = useRef<HTMLDivElement>(null);
  const rootPickerRef = useRef<HTMLDivElement>(null);
  const [rendered, setRendered] = useState(open);
  const [closing, setClosing] = useState(false);
  const [roots, setRoots] = useState<WorkspaceRootInfo[]>([]);
  const [rootMenuOpen, setRootMenuOpen] = useState(false);
  const [draftRootId, setDraftRootId] = useState(value.rootId || "workspace");
  const [draftSubpath, setDraftSubpath] = useState(normalizeSubpath(value.subpath || ""));
  const [draftMode, setDraftMode] = useState<WorkspaceFolderScopeMode>(value.mode || "session");
  const [entries, setEntries] = useState<WorkspaceEntry[]>([]);
  const [loadingRoots, setLoadingRoots] = useState(false);
  const [loadingEntries, setLoadingEntries] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const excludeRootIdsKey = excludeRootIds.join("\0");

  useEffect(() => {
    if (open) {
      setRendered(true);
      setClosing(false);
      return;
    }
    if (!rendered) return;
    setClosing(true);
    setRootMenuOpen(false);
    const timer = window.setTimeout(() => {
      setRendered(false);
      setClosing(false);
    }, 180);
    return () => window.clearTimeout(timer);
  }, [open, rendered]);

  useEffect(() => {
    if (!open) return;
    setDraftRootId(value.rootId || "workspace");
    setDraftSubpath(normalizeSubpath(value.subpath || ""));
    setDraftMode(value.mode || "session");
    setRootMenuOpen(false);
  }, [open, value.rootId, value.subpath, value.mode]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      if (rootMenuOpen) {
        setRootMenuOpen(false);
        return;
      }
      onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    const timer = window.setTimeout(() => panelRef.current?.focus(), 0);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      window.clearTimeout(timer);
    };
  }, [open, rootMenuOpen, onClose]);

  useEffect(() => {
    if (!open || !rootMenuOpen) return;
    const onMouseDown = (e: MouseEvent) => {
      if (!rootPickerRef.current?.contains(e.target as Node)) setRootMenuOpen(false);
    };
    window.addEventListener("mousedown", onMouseDown);
    return () => window.removeEventListener("mousedown", onMouseDown);
  }, [open, rootMenuOpen]);

  useEffect(() => {
    if (!open) return;
    let alive = true;
    setLoadingRoots(true);
    fetchWorkspaceRoots()
      .then((items) => {
        if (!alive) return;
        const excluded = new Set(excludeRootIdsKey.split("\0").filter(Boolean));
        setRoots(items.filter((item) => item.available !== false && !excluded.has(item.id)));
      })
      .catch((e) => {
        if (!alive) return;
        setRoots([]);
        setError(parseErrorMessage(e));
      })
      .finally(() => {
        if (alive) setLoadingRoots(false);
      });
    return () => {
      alive = false;
    };
  }, [excludeRootIdsKey, open]);

  useEffect(() => {
    if (!open) return;
    let alive = true;
    setLoadingEntries(true);
    setError(null);
    fetchWorkspaceList(draftSubpath, draftRootId)
      .then((res) => {
        if (!alive) return;
        setEntries(res.entries);
      })
      .catch((e) => {
        if (!alive) return;
        setEntries([]);
        setError(parseErrorMessage(e));
      })
      .finally(() => {
        if (alive) setLoadingEntries(false);
      });
    return () => {
      alive = false;
    };
  }, [open, draftRootId, draftSubpath]);

  const activeRoot = useMemo(
    () => roots.find((root) => root.id === draftRootId),
    [roots, draftRootId],
  );
  const directoryEntries = useMemo(
    () =>
      entries
        .filter((entry) => entry.type === "dir")
        .sort((a, b) => a.name.localeCompare(b.name, "zh-Hans-CN")),
    [entries],
  );
  const rootChoices = roots.length
    ? roots
    : [{ id: "workspace", label: "AI 默认工作区", description: "Workspace", path: "" }];
  const crumbParts = normalizeSubpath(draftSubpath).split("/").filter(Boolean);
  const panelStateClass = closing ? "is-closing" : "";

  if (!rendered) return null;

  return (
    <div
      className={`scope-picker-backdrop ${panelStateClass} fixed inset-0 z-[70] flex items-end justify-center bg-[#231b2d]/34 p-3 backdrop-blur-[3px] sm:items-center dark:bg-black/62`}
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
      role="presentation"
    >
      <div
        ref={panelRef}
        tabIndex={-1}
        className={`scope-picker-panel ${panelStateClass} w-full max-w-[640px] rounded-[24px] border border-white/60 bg-[linear-gradient(145deg,rgba(255,250,246,0.96),rgba(247,232,225,0.92))] p-4 text-charcoal shadow-[0_24px_70px_rgba(80,62,104,0.22),inset_0_1px_0_rgba(255,255,255,0.82)] outline-none backdrop-blur-xl dark:border-white/14 dark:bg-[linear-gradient(145deg,rgba(35,31,27,0.96),rgba(24,22,20,0.92))] dark:text-onDark dark:shadow-[0_24px_72px_rgba(0,0,0,0.48),inset_0_1px_0_rgba(255,255,255,0.08)] sm:p-5`}
        role="dialog"
        aria-modal="true"
        aria-label={title}
      >
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="text-xs uppercase tracking-[0.22em] text-caption dark:text-onDark/58">
              {kicker}
            </p>
            <h2 className="mt-1 text-lg font-semibold text-charcoal dark:text-onDark">
              {title}
            </h2>
            <p className="mt-1 text-xs text-caption dark:text-onDark/64">
              {subtitle}
            </p>
          </div>
          <button
            type="button"
            className="rounded-full border border-charcoal/18 bg-white/72 px-3 py-1 text-sm text-caption shadow-[inset_0_1px_0_rgba(255,255,255,0.74)] transition hover:bg-white/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/35 dark:border-white/12 dark:bg-white/[0.08] dark:text-onDark/72 dark:hover:bg-white/[0.12]"
            onClick={onClose}
          >
            关闭
          </button>
        </div>

        <div className="mt-4 grid gap-3 sm:grid-cols-[minmax(0,1fr)_auto]">
          <div className="relative block" ref={rootPickerRef}>
            <span className="text-xs text-caption dark:text-onDark/60">Root</span>
            <button
              type="button"
              className="mt-1 flex w-full items-center justify-between gap-3 rounded-[17px] border border-white/70 bg-white/78 px-4 py-2.5 text-left text-sm text-charcoal shadow-[0_10px_22px_rgba(80,62,104,0.08),inset_0_1px_0_rgba(255,255,255,0.9)] outline-none transition hover:-translate-y-0.5 hover:border-brand/30 hover:bg-white/92 focus-visible:ring-2 focus-visible:ring-brand/25 dark:border-white/14 dark:bg-white/[0.09] dark:text-onDark dark:hover:bg-white/[0.13]"
              aria-haspopup="listbox"
              aria-expanded={rootMenuOpen}
              aria-controls="workspace-root-scope-listbox"
              disabled={loadingRoots}
              onClick={() => setRootMenuOpen((v) => !v)}
            >
              <span className="min-w-0">
                <span className="block truncate font-medium">
                  {activeRoot?.label || draftRootId || "workspace"}
                </span>
                <span className="mt-0.5 block truncate text-xs text-caption dark:text-onDark/58">
                  {draftRootId}
                </span>
              </span>
              <span
                className={[
                  "grid h-7 w-7 shrink-0 place-items-center rounded-full border border-charcoal/12 bg-white/70 text-charcoal/70 transition dark:border-white/10 dark:bg-white/[0.08] dark:text-onDark/70",
                  rootMenuOpen ? "rotate-180" : "",
                ].join(" ")}
                aria-hidden="true"
              >
               ⌄
              </span>
            </button>

            {rootMenuOpen ? (
              <div
                id="workspace-root-scope-listbox"
                role="listbox"
                className="scope-picker-root-menu absolute left-0 right-0 top-[calc(100%+8px)] z-20 max-h-64 overflow-y-auto rounded-[18px] border border-white/70 bg-[rgba(255,250,246,0.98)] p-2 shadow-[0_20px_50px_rgba(80,62,104,0.18),inset_0_1px_0_rgba(255,255,255,0.9)] backdrop-blur-xl dark:border-white/14 dark:bg-[rgba(32,29,26,0.98)] dark:shadow-[0_22px_56px_rgba(0,0,0,0.44)]"
              >
                {rootChoices.map((root) => {
                  const selected = root.id === draftRootId;
                  return (
                    <button
                      key={root.id}
                      type="button"
                      role="option"
                      aria-selected={selected}
                      className={[
                        "flex w-full items-start justify-between gap-3 rounded-[14px] px-3 py-2 text-left transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/30",
                        selected
                          ? "bg-brand text-white shadow-[0_10px_24px_rgba(40,51,191,0.20)]"
                          : "text-charcoal hover:-translate-y-0.5 hover:bg-white/78 hover:shadow-[0_8px_20px_rgba(80,62,104,0.10)] dark:text-onDark dark:hover:bg-white/[0.08]",
                      ].join(" ")}
                      onClick={() => {
                        setDraftRootId(root.id);
                        setDraftSubpath("");
                        setRootMenuOpen(false);
                      }}
                    >
                      <span className="min-w-0">
                        <span className="block truncate text-sm font-medium">{root.label}</span>
                        <span
                          className={[
                            "mt-0.5 block truncate text-xs",
                            selected ? "text-white/74" : "text-caption dark:text-onDark/56",
                          ].join(" ")}
                        >
                          {root.id}
                        </span>
                      </span>
                      {selected ? <span className="text-sm text-white/82">已选</span> : null}
                    </button>
                  );
                })}
              </div>
            ) : null}
          </div>

          <div className="rounded-[18px] border border-white/64 bg-white/62 px-3 py-2 text-xs text-caption shadow-[inset_0_1px_0_rgba(255,255,255,0.72)] dark:border-white/12 dark:bg-white/[0.07] dark:text-onDark/62">
            <div className="font-medium text-charcoal dark:text-onDark">当前范围</div>
            <div className="mt-1 max-w-[260px] truncate text-charcoal/78 dark:text-onDark/72">
              {scopeLabel(activeRoot, draftRootId, draftSubpath)}
            </div>
          </div>
        </div>

        <div className="mt-3 rounded-[20px] border border-white/64 bg-white/58 p-3 shadow-[inset_0_1px_0_rgba(255,255,255,0.74)] dark:border-white/12 dark:bg-white/[0.065]">
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <button
              type="button"
              className="rounded-full border border-charcoal/18 bg-white/72 px-3 py-1 text-xs text-caption transition hover:bg-white/92 disabled:opacity-45 dark:border-white/12 dark:bg-white/[0.08] dark:text-onDark/68 dark:hover:bg-white/[0.12]"
              onClick={() => setDraftSubpath("")}
              disabled={!draftSubpath}
            >
              根目录
            </button>
            {crumbParts.map((part, index) => {
              const path = crumbParts.slice(0, index + 1).join("/");
              return (
                <button
                  key={path}
                  type="button"
                  className="rounded-full border border-charcoal/14 bg-white/62 px-3 py-1 text-xs text-caption transition hover:bg-white/88 dark:border-white/10 dark:bg-white/[0.07] dark:text-onDark/64"
                  onClick={() => setDraftSubpath(path)}
                >
                  {part}
                </button>
              );
            })}
            <button
              type="button"
              className="ml-auto rounded-full border border-charcoal/18 bg-white/72 px-3 py-1 text-xs text-caption transition hover:bg-white/92 disabled:opacity-45 dark:border-white/12 dark:bg-white/[0.08] dark:text-onDark/68 dark:hover:bg-white/[0.12]"
              onClick={() => setDraftSubpath(parentSubpath(draftSubpath))}
              disabled={!draftSubpath}
            >
              返回上级
            </button>
          </div>

          <div className="mt-3 max-h-[280px] space-y-2 overflow-y-auto rounded-[17px] bg-white/42 p-2 pr-1 dark:bg-black/12">
            {loadingEntries ? (
              <div className="rounded-[16px] border border-white/58 bg-white/68 px-3 py-3 text-sm text-caption dark:border-white/10 dark:bg-white/[0.08] dark:text-onDark/60">
                正在读取目录...
              </div>
            ) : error ? (
              <div className="rounded-[16px] border border-red-200/70 bg-red-50/90 px-3 py-3 text-sm text-red-700 dark:border-red-400/20 dark:bg-red-500/12 dark:text-red-200">
                {error}
              </div>
            ) : directoryEntries.length === 0 ? (
              <div className="rounded-[16px] border border-white/58 bg-white/68 px-3 py-3 text-sm text-caption dark:border-white/10 dark:bg-white/[0.08] dark:text-onDark/60">
                当前目录没有可继续进入的子文件夹。
              </div>
            ) : (
              directoryEntries.map((entry) => (
                <button
                  key={entry.name}
                  type="button"
                  className="typeless-row flex w-full items-center justify-between rounded-[16px] border border-white/68 bg-white/56 px-3 py-2 text-left text-sm text-charcoal shadow-[0_8px_18px_rgba(80,62,104,0.06)] transition hover:-translate-y-0.5 hover:border-brand/30 hover:bg-white/86 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/30 dark:border-white/12 dark:bg-white/[0.075] dark:text-onDark dark:hover:bg-white/[0.12]"
                  onClick={() => setDraftSubpath(joinSubpath(draftSubpath, entry.name))}
                >
                  <span className="truncate">{entry.name}</span>
                  <span className="ml-3 text-xs text-caption dark:text-onDark/50">进入</span>
                </button>
              ))
            )}
          </div>
        </div>

        {showModeChoices ? (
        <div className="mt-4 grid gap-2 sm:grid-cols-3">
          {([
            ["turn", "仅本轮", "发送后恢复会话范围"],
            ["session", "当前会话", "本会话持续使用"],
            ["default", "设为默认", "写入本机默认范围"],
          ] as const).map(([mode, label, hint]) => (
            <button
              key={mode}
              type="button"
              className={[
                "rounded-[16px] border px-3 py-2 text-left shadow-[inset_0_1px_0_rgba(255,255,255,0.62)] transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/35",
                draftMode === mode
                  ? "border-transparent bg-brand text-white shadow-[0_10px_24px_rgba(40,51,191,0.22)]"
                  : "border-white/62 bg-white/52 text-charcoal hover:bg-white/80 dark:border-white/12 dark:bg-white/[0.07] dark:text-onDark dark:hover:bg-white/[0.11]",
              ].join(" ")}
              onClick={() => setDraftMode(mode)}
            >
              <div className="text-sm font-medium">{label}</div>
              <div
                className={
                  draftMode === mode
                    ? "mt-0.5 text-xs text-white/76"
                    : "mt-0.5 text-xs text-caption dark:text-onDark/58"
                }
              >
                {hint}
              </div>
            </button>
          ))}
        </div>
        ) : null}

        <div className="mt-4 flex flex-col-reverse gap-2 sm:flex-row sm:items-center sm:justify-between">
          {showModeChoices ? (
            <button
              type="button"
              className="rounded-full border border-charcoal/18 bg-white/62 px-4 py-2 text-sm text-caption transition hover:bg-white/88 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/35 dark:border-white/12 dark:bg-white/[0.07] dark:text-onDark/68 dark:hover:bg-white/[0.11]"
              onClick={() => {
                onApply({ rootId: "workspace", subpath: "", mode: draftMode });
                onClose();
              }}
            >
              清除范围
            </button>
          ) : (
            <span />
          )}
          <div className="flex gap-2 sm:justify-end">
            <button
              type="button"
              className="rounded-full border border-charcoal/18 bg-white/62 px-4 py-2 text-sm text-caption transition hover:bg-white/88 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/35 dark:border-white/12 dark:bg-white/[0.07] dark:text-onDark/68 dark:hover:bg-white/[0.11]"
              onClick={onClose}
            >
              取消
            </button>
            <button
              type="button"
              className="rounded-full bg-brand px-4 py-2 text-sm font-medium text-white shadow-[0_12px_26px_rgba(40,51,191,0.24)] transition hover:brightness-105 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/35 disabled:opacity-55"
              disabled={Boolean(error)}
              onClick={() => {
                onApply({
                  rootId: draftRootId || "workspace",
                  subpath: normalizeSubpath(draftSubpath),
                  mode: draftMode,
                });
                onClose();
              }}
            >
              {applyLabel}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
