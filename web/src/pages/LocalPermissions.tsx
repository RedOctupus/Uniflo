import { useCallback, useEffect, useMemo, useState } from "react";
import {
  WorkspaceFolderScopePicker,
  type WorkspaceFolderScope,
} from "@/components/WorkspaceFolderScopePicker";
import { useChatSession } from "@/context/ChatSessionContext";
import { useSettingsOutlet } from "@/hooks/useSettingsOutlet";
import {
  createToolAccessGrant,
  deleteToolAccessGrant,
  fetchToolAccessGrants,
  fetchWorkspaceRoots,
  revokeToolAccessSessionGrants,
  type ToolAccessGrantKind,
  type ToolAccessSessionGrant,
  type WorkspaceRootInfo,
} from "@/lib/api";

const FILE_OPS = [
  ["copy", "复制"],
  ["move", "移动 / 重命名"],
  ["mkdir", "新建文件夹"],
  ["delete", "删除"],
  ["replace", "替换"],
  ["append", "追加"],
  ["save_as", "另存为"],
] as const;

const EXEC_OPS = [
  ["exec", "运行本地命令"],
  ["write", "写入文档"],
  ["copy", "复制到本地"],
  ["move", "移动 / 重命名"],
  ["delete", "删除"],
  ["mkdir", "创建目录"],
] as const;

const DEFAULT_FILE_OPS = FILE_OPS.map(([op]) => op);
const DEFAULT_EXEC_OPS = EXEC_OPS.map(([op]) => op);

function ShieldIcon({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={className} aria-hidden="true">
      <path
        fill="currentColor"
        d="M12 2.4 4.3 5.2v5.9c0 5.1 3.2 8.9 7.7 10.5 4.5-1.6 7.7-5.4 7.7-10.5V5.2L12 2.4Zm3.6 8-4.2 4.5-2.2-2.2 1.2-1.2 1 1 3-3.3 1.2 1.2Z"
      />
    </svg>
  );
}

function WarningIcon({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={className} aria-hidden="true">
      <path
        fill="currentColor"
        d="M12 2.6 1.9 20.1a1.4 1.4 0 0 0 1.2 2.1h17.8a1.4 1.4 0 0 0 1.2-2.1L12 2.6Zm1.1 15.6h-2.2v-2.1h2.2v2.1Zm0-4h-2.2V8h2.2v6.2Z"
      />
    </svg>
  );
}

function joinPath(root: string, subpath: string): string {
  const cleanRoot = root.replace(/[\\/]+$/, "");
  const cleanSub = subpath.replace(/^[\\/]+/, "").replace(/\//g, root.includes("\\") ? "\\" : "/");
  return cleanSub ? `${cleanRoot}${root.includes("\\") ? "\\" : "/"}${cleanSub}` : cleanRoot;
}

function scopeLabel(scope: WorkspaceFolderScope, roots: WorkspaceRootInfo[]): string {
  const root = roots.find((item) => item.id === scope.rootId);
  const base = root?.label || scope.rootId;
  return scope.subpath ? `${base} / ${scope.subpath}` : base;
}

function pathForScope(scope: WorkspaceFolderScope, roots: WorkspaceRootInfo[]): string | null {
  const root = roots.find((item) => item.id === scope.rootId);
  if (!root?.path) return null;
  return joinPath(root.path, scope.subpath || "");
}

function formatDate(value?: string | null): string {
  if (!value) return "尚未使用";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString();
}

function kindLabel(kind: string): string {
  return kind === "local_exec" ? "本地命令" : "受控文件工具";
}

function operationLabels(ops: string[]): string {
  const all = [...FILE_OPS, ...EXEC_OPS];
  return ops
    .map((op) => all.find(([key]) => key === op)?.[1] || op)
    .filter(Boolean)
    .join("、");
}

function ToggleChip({
  checked,
  label,
  onChange,
  danger = false,
}: {
  checked: boolean;
  label: string;
  onChange: (next: boolean) => void;
  danger?: boolean;
}) {
  return (
    <button
      type="button"
      className={[
        "rounded-full border px-3 py-1.5 text-xs font-semibold transition hover:-translate-y-0.5 focus-visible:outline-none focus-visible:ring-2",
        checked
          ? danger
            ? "border-red-300 bg-red-500 text-white shadow-[0_10px_24px_rgba(239,68,68,0.24)] focus-visible:ring-red-300/40"
            : "border-brand/40 bg-brand text-white shadow-[0_10px_24px_rgba(43,60,178,0.22)] focus-visible:ring-brand/30"
          : danger
            ? "border-red-300/40 bg-red-500/8 text-red-900 hover:bg-red-500/12 focus-visible:ring-red-300/35 dark:text-red-100"
            : "border-warmBorder bg-white/58 text-caption hover:bg-white/80 focus-visible:ring-brand/25 dark:border-white/12 dark:bg-white/[0.06] dark:text-onDark/75",
      ].join(" ")}
      onClick={() => onChange(!checked)}
    >
      {label}
    </button>
  );
}

export function LocalPermissions() {
  const { toast } = useSettingsOutlet();
  const { sessionId } = useChatSession();
  const [roots, setRoots] = useState<WorkspaceRootInfo[]>([]);
  const [grants, setGrants] = useState<ToolAccessSessionGrant[]>([]);
  const [loading, setLoading] = useState(true);
  const [pickerTarget, setPickerTarget] = useState<ToolAccessGrantKind | null>(null);
  const [fileScope, setFileScope] = useState<WorkspaceFolderScope>({ rootId: "home", subpath: "", mode: "session" });
  const [execScope, setExecScope] = useState<WorkspaceFolderScope>({ rootId: "home", subpath: "", mode: "session" });
  const [fileOps, setFileOps] = useState<string[]>(DEFAULT_FILE_OPS);
  const [execOps, setExecOps] = useState<string[]>(DEFAULT_EXEC_OPS);
  const [execConfirmed, setExecConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);

  const refresh = useCallback(async () => {
    const items = await fetchToolAccessGrants(sessionId);
    setGrants(items);
  }, [sessionId]);

  useEffect(() => {
    let alive = true;
    void (async () => {
      setLoading(true);
      try {
        const [rootItems] = await Promise.all([fetchWorkspaceRoots(), refresh()]);
        if (!alive) return;
        setRoots(rootItems.filter((item) => item.available !== false && item.id !== "media" && item.id !== "data"));
      } catch (error) {
        if (alive) toast(error instanceof Error ? error.message : String(error), "err");
      } finally {
        if (alive) setLoading(false);
      }
    })();
    return () => {
      alive = false;
    };
  }, [refresh, toast]);

  const filePath = useMemo(() => pathForScope(fileScope, roots), [fileScope, roots]);
  const execPath = useMemo(() => pathForScope(execScope, roots), [execScope, roots]);

  const createGrant = useCallback(
    async (kind: ToolAccessGrantKind) => {
      const path = kind === "local_exec" ? execPath : filePath;
      const operations = kind === "local_exec" ? execOps : fileOps;
      if (!sessionId) {
        toast("当前没有可用会话，无法创建会话级授权。", "err");
        return;
      }
      if (!path) {
        toast("请选择一个可用的本地文件夹。", "err");
        return;
      }
      if (operations.length === 0) {
        toast("至少选择一种允许的操作。", "err");
        return;
      }
      if (kind === "local_exec" && !execConfirmed) {
        toast("请先确认你理解本地命令权限的风险。", "err");
        return;
      }
      setBusy(true);
      try {
        const grant = await createToolAccessGrant({
          kind,
          session_key: sessionId,
          roots: [path],
          operations,
        });
        if (!grant) {
          toast("创建授权失败，请检查登录状态或后端连接。", "err");
          return;
        }
        toast(kind === "local_exec" ? "已开启本会话本地命令权限。" : "已开启本会话受控文件权限。", "ok");
        await refresh();
      } finally {
        setBusy(false);
      }
    },
    [execConfirmed, execOps, execPath, fileOps, filePath, refresh, sessionId, toast],
  );

  const revokeGrant = useCallback(
    async (grantId: string) => {
      setBusy(true);
      try {
        const ok = await deleteToolAccessGrant(grantId);
        toast(ok ? "已撤销授权。" : "撤销授权失败。", ok ? "ok" : "err");
        await refresh();
      } finally {
        setBusy(false);
      }
    },
    [refresh, toast],
  );

  const revokeAll = useCallback(async () => {
    setBusy(true);
    try {
      const count = await revokeToolAccessSessionGrants(sessionId);
      toast(`已撤销 ${count} 条本会话授权。`, "ok");
      await refresh();
    } finally {
      setBusy(false);
    }
  }, [refresh, sessionId, toast]);

  const pickerValue = pickerTarget === "local_exec" ? execScope : fileScope;

  return (
    <div className="typeless-page space-y-5">
      <header className="typeless-shell px-5 py-5 md:px-7">
        <p className="typeless-kicker">Local Permissions</p>
        <h1 className="typeless-heading mt-2 text-[32px] md:text-[40px]">本地文件权限</h1>
        <p className="typeless-muted mt-3 max-w-3xl text-sm leading-6">
          这里管理当前会话内的临时授权。普通文件工具像“受控柜台”，会保留快照和审计；本地命令像“临时交出钥匙”，风险更高，所以独立管理。
        </p>
      </header>

      <div className="grid gap-5 xl:grid-cols-2">
        <section className="typeless-panel p-5 md:p-6">
          <div className="flex items-start gap-4">
            <div className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl border border-brand/20 bg-brand/10 text-brand shadow-[0_14px_30px_rgba(43,60,178,0.12)]">
              <ShieldIcon className="h-7 w-7" />
            </div>
            <div>
              <p className="typeless-kicker">Controlled File Tools</p>
              <h2 className="mt-1 text-xl font-semibold text-ink dark:text-white">允许受控文件工具修改本地文件</h2>
              <p className="typeless-muted mt-2 text-sm leading-6">
                用于整理、移动、复制、重命名、删除，或把 workspace 结果保存回本地。执行前仍会创建快照。
              </p>
            </div>
          </div>

          <div className="mt-5 rounded-[22px] border border-white/65 bg-[rgba(255,250,246,0.92)] p-4 shadow-[inset_0_1px_0_rgba(255,255,255,0.78)] dark:border-white/12 dark:bg-white/[0.06]">
            <p className="text-xs font-semibold uppercase tracking-[0.22em] text-caption dark:text-onDark/55">授权文件夹</p>
            <button
              type="button"
              className="mt-3 flex w-full items-center justify-between rounded-[17px] border border-white/70 bg-white/76 px-4 py-3 text-left text-sm text-ink shadow-[0_10px_22px_rgba(80,62,104,0.08)] transition hover:-translate-y-0.5 hover:border-brand/30 hover:bg-white dark:border-white/12 dark:bg-white/[0.08] dark:text-onDark"
              onClick={() => setPickerTarget("local_file_tools")}
            >
              <span>{scopeLabel(fileScope, roots)}</span>
              <span className="text-xs text-caption dark:text-onDark/60">{filePath || "选择文件夹"}</span>
            </button>
          </div>

          <div className="mt-4 flex flex-wrap gap-2">
            {FILE_OPS.map(([op, label]) => (
              <ToggleChip
                key={op}
                checked={fileOps.includes(op)}
                label={label}
                onChange={(next) => setFileOps((prev) => (next ? [...prev, op] : prev.filter((item) => item !== op)))}
              />
            ))}
          </div>

          <button
            type="button"
            disabled={busy || loading}
            className="btn-brand mt-5 disabled:cursor-not-allowed disabled:opacity-50"
            onClick={() => void createGrant("local_file_tools")}
          >
            本会话允许受控文件工具
          </button>
        </section>

        <section className="overflow-hidden rounded-[24px] border border-red-300/45 bg-[#190b0d]/95 text-red-50 shadow-[0_28px_80px_rgba(105,13,24,0.34)]">
          <div className="flex items-start gap-4 border-b border-red-300/25 bg-gradient-to-r from-red-950 via-[#2b0c12] to-[#10070a] p-5 md:p-6">
            <div className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl border border-red-300/45 bg-red-500/15 text-red-200 shadow-[0_0_28px_rgba(248,113,113,0.28)]">
              <WarningIcon className="h-7 w-7" />
            </div>
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-[0.32em] text-red-200/75">High Risk Local Commands</p>
              <h2 className="mt-1 text-xl font-semibold text-white">允许本地命令操作本地文档</h2>
              <p className="mt-2 text-sm leading-6 text-red-100/78">
                这会允许 Agent 在本会话内通过本地命令直接操作选定文件夹里的文件。它不等同于普通文件工具授权。
              </p>
            </div>
          </div>

          <div className="space-y-4 p-5 md:p-6">
            <button
              type="button"
              className="flex w-full items-center justify-between rounded-[17px] border border-red-300/25 bg-black/28 px-4 py-3 text-left text-sm text-red-50 transition hover:-translate-y-0.5 hover:bg-black/38"
              onClick={() => setPickerTarget("local_exec")}
            >
              <span>{scopeLabel(execScope, roots)}</span>
              <span className="text-xs text-red-100/58">{execPath || "选择文件夹"}</span>
            </button>

            <div className="flex flex-wrap gap-2">
              {EXEC_OPS.map(([op, label]) => (
                <ToggleChip
                  key={op}
                  danger
                  checked={execOps.includes(op)}
                  label={label}
                  onChange={(next) => setExecOps((prev) => (next ? [...prev, op] : prev.filter((item) => item !== op)))}
                />
              ))}
            </div>

            <label className="flex cursor-pointer items-start gap-3 rounded-2xl border border-red-300/25 bg-black/24 p-4 text-sm leading-6 text-red-50/88">
              <input
                type="checkbox"
                className="mt-1 h-4 w-4 accent-red-500"
                checked={execConfirmed}
                onChange={(event) => setExecConfirmed(event.target.checked)}
              />
              <span>我理解这可能让 Agent 通过本地命令直接操作我的文件；只在当前会话和选定文件夹内生效。</span>
            </label>

            <button
              type="button"
              disabled={busy || loading || !execConfirmed}
              className="rounded-full border border-red-400 bg-red-500 px-5 py-2.5 text-sm font-semibold text-white shadow-[0_14px_32px_rgba(239,68,68,0.35)] transition hover:bg-red-400 disabled:cursor-not-allowed disabled:opacity-45"
              onClick={() => void createGrant("local_exec")}
            >
              我理解风险，本会话允许
            </button>
          </div>
        </section>
      </div>

      <section className="typeless-panel p-5 md:p-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="typeless-kicker">Active Session Grants</p>
            <h2 className="mt-1 text-xl font-semibold text-ink dark:text-white">当前会话授权</h2>
          </div>
          <button
            type="button"
            disabled={busy || grants.length === 0}
            className="rounded-full border border-warmBorder bg-white/62 px-4 py-2 text-sm font-semibold text-caption transition hover:bg-white disabled:cursor-not-allowed disabled:opacity-50 dark:border-white/12 dark:bg-white/[0.06] dark:text-onDark/70"
            onClick={() => void revokeAll()}
          >
            撤销当前会话全部授权
          </button>
        </div>

        <div className="mt-4 grid gap-3">
          {grants.length === 0 ? (
            <p className="typeless-row px-4 py-5 text-sm text-caption dark:text-onDark/70">
              当前会话还没有本地文件授权。
            </p>
          ) : (
            grants.map((grant) => (
              <article key={grant.grant_id} className="typeless-row px-4 py-4">
                <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        className={[
                          "rounded-full px-3 py-1 text-xs font-semibold",
                          grant.kind === "local_exec"
                            ? "bg-red-500/12 text-red-800 dark:text-red-100"
                            : "bg-brand/10 text-brand",
                        ].join(" ")}
                      >
                        {kindLabel(grant.kind)}
                      </span>
                      <span className="text-xs text-caption dark:text-onDark/60">创建于 {formatDate(grant.created_at)}</span>
                      <span className="text-xs text-caption dark:text-onDark/60">最近使用 {formatDate(grant.last_used_at)}</span>
                    </div>
                    <div className="mt-3 space-y-2">
                      {grant.roots.map((root) => (
                        <code
                          key={root}
                          className="block rounded-2xl border border-warmBorder/70 bg-white/68 px-3 py-2 font-mono text-xs text-ink dark:border-white/10 dark:bg-black/20 dark:text-onDark"
                        >
                          {root}
                        </code>
                      ))}
                    </div>
                    <p className="typeless-muted mt-3 text-sm">允许操作：{operationLabels(grant.operations)}</p>
                  </div>
                  <button
                    type="button"
                    disabled={busy}
                    className="shrink-0 rounded-full border border-danger/30 bg-danger/5 px-4 py-2 text-sm font-semibold text-danger transition hover:bg-danger/10 disabled:cursor-not-allowed disabled:opacity-50"
                    onClick={() => void revokeGrant(grant.grant_id)}
                  >
                    撤销
                  </button>
                </div>
              </article>
            ))
          )}
        </div>
      </section>

      <WorkspaceFolderScopePicker
        open={pickerTarget !== null}
        value={pickerValue}
        kicker="Local permission scope"
        title="选择授权文件夹"
        subtitle="只为当前会话创建本地权限授权；不会改变对话页的文件夹搜索范围。"
        applyLabel="使用此文件夹"
        showModeChoices={false}
        excludeRootIds={["media", "data"]}
        onApply={(scope) => {
          if (pickerTarget === "local_exec") setExecScope({ ...scope, mode: "session" });
          else setFileScope({ ...scope, mode: "session" });
          setPickerTarget(null);
        }}
        onClose={() => setPickerTarget(null)}
      />
    </div>
  );
}
