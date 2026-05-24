import { useCallback, useEffect, useRef, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { Toggle } from "@/components/Toggle";
import { useAppState } from "@/context/AppState";
import type { SettingsOutletContext } from "@/hooks/useSettingsOutlet";
import {
  applyDesktopOrganizePlan,
  deleteDesktopOrganizeSnapshot,
  deleteToolAccessSnapshot,
  fetchDesktopOrganizeSnapshots,
  fetchDesktopOrganizeStatus,
  fetchToolAccessSnapshot,
  fetchToolAccessSnapshots,
  restoreDesktopOrganizeSnapshot,
  restoreToolAccessSnapshot,
  streamDesktopOrganizePlan,
  type DesktopOrganizePlan,
  type DesktopOrganizeStatus,
  type DesktopSnapshotRecord,
  type ToolAccessSnapshot,
  type ToolAccessSnapshotOperation,
} from "@/lib/api";

function formatTime(raw: string | null | undefined): string {
  if (!raw) return "-";
  const value = new Date(raw);
  if (Number.isNaN(value.getTime())) return raw;
  return value.toLocaleString();
}

function describeOperation(plan: DesktopOrganizePlan["operations"][number]): string {
  if (plan.op === "mkdir") return `创建文件夹 ${plan.path ?? ""}`;
  if (plan.op === "rename") return `重命名 ${plan.source ?? ""} -> ${plan.destination ?? ""}`;
  return `移动 ${plan.source ?? ""} -> ${plan.destination ?? ""}`;
}

function labelLocalAction(action: string | undefined): string {
  if (action === "mkdir") return "创建文件夹";
  if (action === "move") return "移动";
  if (action === "rename") return "重命名";
  if (action === "copy") return "复制";
  if (action === "delete") return "删除";
  if (action === "replace") return "替换";
  return action || "操作";
}

function folderSnapshotTitle(snapshot: ToolAccessSnapshot | null | undefined): string {
  return snapshot?.folder_root || "多个本地路径";
}

function formatSnapshotMeta(raw: Record<string, unknown> | null | undefined): string {
  if (!raw) return "未记录";
  if (raw.exists === false) return "整理前不存在";
  const kind = raw.is_dir ? "文件夹" : "文件";
  const size = typeof raw.size === "number" && !raw.is_dir ? `，${raw.size} bytes` : "";
  return `整理前为${kind}${size}`;
}

function previewPath(path: string | null | undefined): string {
  if (!path) return "未记录";
  return path;
}

function conflictText(conflict: unknown): string {
  if (conflict && typeof conflict === "object") {
    const data = conflict as Record<string, unknown>;
    const path = typeof data.path === "string" ? data.path : "未知路径";
    const reason = typeof data.reason === "string" ? data.reason : "发生冲突";
    return `${path}：${reason}`;
  }
  return String(conflict);
}

function isAbortError(e: unknown): boolean {
  if (typeof DOMException !== "undefined" && e instanceof DOMException && e.name === "AbortError") {
    return true;
  }
  return e instanceof Error && e.name === "AbortError";
}

export function Organize({
  toast: toastProp,
  embedded = false,
}: {
  toast?: (m: string, t?: "ok" | "err" | "info") => void;
  embedded?: boolean;
}) {
  const outlet = useOutletContext<SettingsOutletContext | null>();
  const toast = toastProp ?? outlet?.toast ?? (() => {});
  const { organizeRules, setOrganizeRule } = useAppState();
  const [status, setStatus] = useState<DesktopOrganizeStatus | null>(null);
  const [statusError, setStatusError] = useState<string | null>(null);
  const [statusLoading, setStatusLoading] = useState(true);
  const [plan, setPlan] = useState<DesktopOrganizePlan | null>(null);
  const [snapshots, setSnapshots] = useState<DesktopSnapshotRecord[]>([]);
  const [folderSnapshots, setFolderSnapshots] = useState<ToolAccessSnapshot[]>([]);
  const [selectedFolderSnapshot, setSelectedFolderSnapshot] = useState<ToolAccessSnapshot | null>(null);
  const [folderSnapshotConflicts, setFolderSnapshotConflicts] = useState<unknown[] | null>(null);
  const [busyKey, setBusyKey] = useState<string | null>(null);
  const [planGenProgress, setPlanGenProgress] = useState("");
  const [planGenThinking, setPlanGenThinking] = useState("");
  const [planGenRaw, setPlanGenRaw] = useState("");
  const [planGenStreamPulse, setPlanGenStreamPulse] = useState(0);
  const planAbortRef = useRef<AbortController | null>(null);
  /** 仅用户点击「中断生成」时为 true，用于区分「新开一轮」触发的 abort */
  const planCancelRequestedRef = useRef(false);

  const loadStatus = useCallback(async () => {
    setStatusLoading(true);
    setStatusError(null);
    try {
      const [statusPayload, snapshotsPayload, toolSnapshotsPayload] = await Promise.all([
        fetchDesktopOrganizeStatus(),
        fetchDesktopOrganizeSnapshots(),
        fetchToolAccessSnapshots(),
      ]);
      setStatus(statusPayload);
      setSnapshots(snapshotsPayload.data);
      setFolderSnapshots(
        toolSnapshotsPayload.filter((snapshot) => (
          snapshot.tool_name === "file_manage" && snapshot.is_folder_organize !== false
        )),
      );
    } catch (error) {
      setStatusError(error instanceof Error ? error.message : String(error));
      setStatus(null);
      setSnapshots([]);
      setFolderSnapshots([]);
    } finally {
      setStatusLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadStatus();
  }, [loadStatus]);

  const generatePlan = useCallback(async () => {
    planCancelRequestedRef.current = false;
    planAbortRef.current?.abort();
    const ac = new AbortController();
    planAbortRef.current = ac;
    setBusyKey("plan");
    setPlanGenProgress("");
    setPlanGenThinking("");
    setPlanGenRaw("");
    setPlanGenStreamPulse(0);
    const RAW_CAP = 120_000;
    let receivedDone = false;
    try {
      for await (const ev of streamDesktopOrganizePlan(organizeRules, { signal: ac.signal })) {
        if (ev.type === "progress") {
          setPlanGenProgress((p) => (p ? `${p}\n${ev.text}` : ev.text));
        } else if (ev.type === "delta") {
          setPlanGenRaw((r) => {
            const next = r + ev.text;
            return next.length > RAW_CAP ? next.slice(-RAW_CAP) : next;
          });
          setPlanGenStreamPulse((n) => n + 1);
        } else if (ev.type === "thinking") {
          setPlanGenThinking((t) => t + ev.text);
          setPlanGenStreamPulse((n) => n + 1);
        } else if (ev.type === "done") {
          receivedDone = true;
          setPlan(ev.plan);
          toast("已生成桌面整理计划", "ok");
        } else if (ev.type === "error") {
          throw new Error(ev.message);
        }
      }
      if (!receivedDone) {
        if (ac.signal.aborted) {
          if (planCancelRequestedRef.current) {
            toast("已取消生成", "info");
          }
          return;
        }
        throw new Error(
          "未收到计划完成事件。若刚升级过前端，请重启 uniflo serve；仍失败则可能是代理缓冲或中断了 SSE，可重试一次。",
        );
      }
    } catch (error) {
      if (isAbortError(error)) {
        if (planCancelRequestedRef.current) {
          toast("已取消生成", "info");
        }
      } else {
        toast(error instanceof Error ? error.message : String(error), "err");
      }
    } finally {
      planCancelRequestedRef.current = false;
      if (planAbortRef.current === ac) planAbortRef.current = null;
      setBusyKey(null);
      if (receivedDone) {
        setPlanGenProgress("");
        setPlanGenThinking("");
        setPlanGenRaw("");
      }
    }
  }, [organizeRules, toast]);

  const applyPlan = useCallback(async () => {
    if (!plan) return;
    if (!window.confirm("执行前会先创建快照，然后按计划移动桌面文件。确认继续？")) {
      return;
    }
    setBusyKey("apply");
    try {
      const result = await applyDesktopOrganizePlan(plan.plan_id);
      setPlan(result.plan);
      await loadStatus();
      toast(result.already_applied ? "该计划已经执行过" : "桌面整理已执行，并已创建快照", "ok");
    } catch (error) {
      toast(error instanceof Error ? error.message : String(error), "err");
    } finally {
      setBusyKey(null);
    }
  }, [loadStatus, plan, toast]);

  const restoreSnapshot = useCallback(
    async (snapshotId: string) => {
      if (!window.confirm("将按整理前快照撤回系统执行过的桌面整理动作。确认继续？")) {
        return;
      }
      setBusyKey(`restore:${snapshotId}`);
      try {
        const result = await restoreDesktopOrganizeSnapshot(snapshotId);
        setPlan(result.plan);
        await loadStatus();
        toast("已按快照撤回桌面整理", "ok");
      } catch (error) {
        toast(error instanceof Error ? error.message : String(error), "err");
      } finally {
        setBusyKey(null);
      }
    },
    [loadStatus, toast],
  );

  const removeSnapshot = useCallback(
    async (snapshotId: string) => {
      if (!window.confirm("删除桌面整理快照后将无法再用它撤回本次整理。确认继续？")) {
        return;
      }
      setBusyKey(`delete:${snapshotId}`);
      try {
        const result = await deleteDesktopOrganizeSnapshot(snapshotId);
        if (result.plan) {
          setPlan(result.plan);
        }
        await loadStatus();
        toast(`已删除桌面快照 ${snapshotId}`, "ok");
      } catch (error) {
        toast(error instanceof Error ? error.message : String(error), "err");
      } finally {
        setBusyKey(null);
      }
    },
    [loadStatus, toast],
  );

  const openFolderSnapshot = useCallback(
    async (snapshotId: string) => {
      setBusyKey(`folder-detail:${snapshotId}`);
      setFolderSnapshotConflicts(null);
      try {
        const detail = await fetchToolAccessSnapshot(snapshotId);
        if (!detail) {
          toast("未找到文件夹整理快照详情", "err");
          return;
        }
        setSelectedFolderSnapshot(detail);
      } catch (error) {
        toast(error instanceof Error ? error.message : String(error), "err");
      } finally {
        setBusyKey(null);
      }
    },
    [toast],
  );

  const restoreFolderSnapshot = useCallback(
    async (snapshotId: string) => {
      if (!window.confirm("将尝试按整理前快照撤回本地文件夹整理动作；如文件后续被手动改动，会返回冲突。确认继续？")) {
        return;
      }
      setBusyKey(`folder-restore:${snapshotId}`);
      setFolderSnapshotConflicts(null);
      try {
        const result = await restoreToolAccessSnapshot(snapshotId);
        if (!result.ok) {
          if (result.conflicts?.length) {
            setFolderSnapshotConflicts(result.conflicts);
            toast("恢复遇到冲突，请在详情中查看", "err");
          } else {
            toast("恢复文件夹整理快照失败", "err");
          }
          return;
        }
        await loadStatus();
        const detail = await fetchToolAccessSnapshot(snapshotId);
        if (detail) setSelectedFolderSnapshot(detail);
        toast("已按快照撤回文件夹整理", "ok");
      } catch (error) {
        toast(error instanceof Error ? error.message : String(error), "err");
      } finally {
        setBusyKey(null);
      }
    },
    [loadStatus, toast],
  );

  const removeFolderSnapshot = useCallback(
    async (snapshotId: string) => {
      if (!window.confirm("删除后不能再用该快照撤回本次文件夹整理。确认继续？")) {
        return;
      }
      setBusyKey(`folder-delete:${snapshotId}`);
      try {
        const ok = await deleteToolAccessSnapshot(snapshotId);
        if (!ok) {
          toast("删除文件夹整理快照失败", "err");
          return;
        }
        await loadStatus();
        setFolderSnapshotConflicts(null);
        if (selectedFolderSnapshot?.snapshot_id === snapshotId) {
          setSelectedFolderSnapshot(null);
        }
        toast(`已删除文件夹整理快照 ${snapshotId}`, "ok");
      } catch (error) {
        toast(error instanceof Error ? error.message : String(error), "err");
      } finally {
        setBusyKey(null);
      }
    },
    [loadStatus, selectedFolderSnapshot?.snapshot_id, toast],
  );

  const latestSnapshot = snapshots[0] ?? status?.last_snapshot ?? null;

  return (
    <div className={embedded ? "space-y-6" : "mx-auto max-w-5xl space-y-6"}>
      {!embedded ? (
        <div className="flex flex-col gap-2">
          <h1 className="text-2xl font-bold text-ink dark:text-white">UniFlo Organize</h1>
        </div>
      ) : (
        <div className="flex flex-col gap-1">
          <p className="text-sm font-semibold text-ink dark:text-white">Organize</p>
          <p className="text-sm text-ink-muted">
            Desktop and local-folder organize snapshots live here so file cleanup can be planned, applied, and rolled back from File Hub.
          </p>
        </div>
      )}

      <div className="rounded-2xl border border-surface-border bg-white p-5 shadow-sm dark:bg-ink">
        {statusLoading ? (
          <p className="text-sm text-ink-muted">正在读取桌面状态...</p>
        ) : statusError ? (
          <p className="text-sm text-danger">{statusError}</p>
        ) : !status?.available ? (
          <p className="text-sm text-danger">{status?.reason ?? "当前机器无法解析系统桌面目录。"}</p>
        ) : (
          <div className="grid gap-3 md:grid-cols-3">
            <div className="rounded-xl border border-surface-border bg-surface-card/50 p-4">
              <p className="text-xs font-semibold text-ink-muted">桌面目录</p>
              <p className="mt-2 break-all text-sm text-ink dark:text-slate-100">{status.desktop_root}</p>
            </div>
            <div className="rounded-xl border border-surface-border bg-surface-card/50 p-4">
              <p className="text-xs font-semibold text-ink-muted">顶层项目数</p>
              <p className="mt-2 text-lg font-semibold text-ink dark:text-slate-100">{status.top_level_count}</p>
              {status.top_level_truncated ? (
                <p className="mt-1 text-xs text-ink-muted">计划输入已按上限截断。</p>
              ) : null}
            </div>
            <div className="rounded-xl border border-surface-border bg-surface-card/50 p-4">
              <p className="text-xs font-semibold text-ink-muted">最近快照</p>
              <p className="mt-2 text-sm text-ink dark:text-slate-100">
                {latestSnapshot ? formatTime(latestSnapshot.created_at) : "暂无"}
              </p>
              {latestSnapshot ? (
                <p className="mt-1 text-xs text-ink-muted">{latestSnapshot.snapshot_id}</p>
              ) : null}
            </div>
          </div>
        )}
      </div>

      <div className="rounded-2xl border border-surface-border bg-white p-5 shadow-sm dark:bg-ink">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="font-semibold text-ink dark:text-white">整理规则</p>
            <p className="mt-1 text-sm text-ink-muted">这些规则会传给整理计划生成器。</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              className="rounded-xl border border-surface-border px-3 py-2 text-sm font-medium text-ink-muted hover:border-brand hover:text-brand"
              onClick={() => void loadStatus()}
              disabled={statusLoading || busyKey !== null}
            >
              刷新状态
            </button>
            <button
              type="button"
              className="btn-brand !py-2"
              onClick={() => void generatePlan()}
              disabled={!status?.available || busyKey !== null}
            >
              {busyKey === "plan" ? "生成中..." : "生成整理计划"}
            </button>
            {busyKey === "plan" ? (
              <button
                type="button"
                className="rounded-xl border border-warmBorder px-3 py-2 text-sm font-medium text-ink-muted transition hover:border-danger/50 hover:text-danger dark:border-night-border dark:text-onDark/70"
                onClick={() => {
                  planCancelRequestedRef.current = true;
                  planAbortRef.current?.abort();
                }}
              >
                中断生成
              </button>
            ) : null}
            <button
              type="button"
              className="rounded-xl border border-brand/40 px-3 py-2 text-sm font-semibold text-brand hover:bg-brand/5"
              onClick={() => void applyPlan()}
              disabled={!plan || busyKey !== null}
            >
              {busyKey === "apply" ? "执行中..." : "执行整理并创建快照"}
            </button>
          </div>
        </div>

        {busyKey === "plan" ? (
          <div className="mt-5 rounded-2xl border border-brand/30 bg-brand/[0.04] p-4 dark:border-brand/35 dark:bg-brand/[0.07]">
            <p className="text-xs font-semibold text-brand dark:text-brand">模型正在生成整理计划</p>
            <p className="mt-1 text-[11px] text-ink-muted">
              下方三块均可展开。多数 OpenAI 兼容模型<strong className="font-medium text-ink dark:text-onDark">不会单独流式返回「思考」</strong>
              ，推理内容往往已叠在「模型输出」的 JSON 里；只有网关转发 <code className="text-[10px]">uniflo_thinking</code>{" "}
              的推理模型才会在本页「思考过程」中出现文字。
            </p>
            <div className="mt-3 space-y-2">
              <details open className="rounded-lg border border-surface-border/80 bg-white/80 dark:bg-night-soft">
                <summary className="cursor-pointer select-none px-2.5 py-1.5 text-[11px] font-medium text-ink-muted hover:text-ink dark:text-onDark/65 dark:hover:text-onDark">
                  执行进度
                </summary>
                {planGenProgress.trim() ? (
                  <pre className="max-h-28 overflow-auto whitespace-pre-wrap break-words px-2.5 pb-2 font-mono text-[11px] leading-relaxed text-ink-muted dark:text-onDark/70">
                    {planGenProgress}
                  </pre>
                ) : (
                  <p className="px-2.5 pb-2 text-[11px] leading-relaxed text-ink-muted dark:text-onDark/65">
                    等待服务端进度…
                  </p>
                )}
              </details>
              <details open className="rounded-lg border border-surface-border/80 bg-white/80 dark:bg-night-soft">
                <summary className="cursor-pointer select-none px-2.5 py-1.5 text-[11px] font-medium text-ink-muted hover:text-ink dark:text-onDark/65 dark:hover:text-onDark">
                  思考过程（推理链）
                </summary>
                {planGenThinking.trim() ? (
                  <pre className="max-h-36 overflow-auto whitespace-pre-wrap break-all px-2.5 pb-2 font-mono text-[11px] leading-relaxed text-ink-muted dark:text-onDark/70">
                    {planGenThinking}
                  </pre>
                ) : (
                  <p className="px-2.5 pb-2 text-[11px] leading-relaxed text-ink-muted dark:text-onDark/65">
                    当前流中尚未收到单独的思考片段。若你使用的是普通聊天模型，这是正常现象——请直接查看下一项「模型输出」里逐字累积的 JSON，即模型在组织桌面计划时的可见输出。
                  </p>
                )}
              </details>
              {planGenRaw ? (
                <details open className="rounded-lg border border-surface-border/80 bg-white/80 dark:bg-night-soft">
                  <summary className="cursor-pointer select-none px-2.5 py-1.5 text-[11px] font-medium text-ink-muted hover:text-ink dark:text-onDark/65 dark:hover:text-onDark">
                    模型输出（JSON 流片段）
                    <span
                      key={`pulse-${planGenStreamPulse}`}
                      className="ml-1 inline-block h-3 w-0.5 animate-pulse bg-brand/70 align-middle"
                      aria-hidden
                    />
                  </summary>
                  <pre className="max-h-48 overflow-auto whitespace-pre-wrap break-all px-2.5 pb-2 font-mono text-[10px] leading-snug text-ink-muted dark:text-onDark/60">
                    {planGenRaw}
                  </pre>
                </details>
              ) : (
                <p className="text-[11px] text-ink-muted">等待首包…若长时间无输出，请检查本机 API 与模型可用性。</p>
              )}
            </div>
          </div>
        ) : null}

        <div className="mt-5 space-y-3">
          <div className="flex items-center justify-between gap-4 rounded-2xl border border-surface-border bg-surface-card/40 p-4">
            <div>
              <p className="font-medium text-ink dark:text-white">按内容主题</p>
              <p className="text-xs text-ink-muted">优先把同类文件整理到相近的桌面文件夹。</p>
            </div>
            <Toggle
              checked={organizeRules.byTopic}
              onChange={(value) => setOrganizeRule("byTopic", value)}
              ariaLabel="按内容主题"
            />
          </div>
          <div className="flex items-center justify-between gap-4 rounded-2xl border border-surface-border bg-surface-card/40 p-4">
            <div>
              <p className="font-medium text-ink dark:text-white">按时间归档</p>
              <p className="text-xs text-ink-muted">更偏向按年份或月份建立归档文件夹。</p>
            </div>
            <Toggle
              checked={organizeRules.byTime}
              onChange={(value) => setOrganizeRule("byTime", value)}
              ariaLabel="按时间归档"
            />
          </div>
          <div className="flex items-center justify-between gap-4 rounded-2xl border border-surface-border bg-surface-card/40 p-4">
            <div>
              <p className="font-medium text-ink dark:text-white">自动标签</p>
              <p className="text-xs text-ink-muted">倾向在计划摘要里保留归类理由和标签线索。</p>
            </div>
            <Toggle
              checked={organizeRules.autoTag}
              onChange={(value) => setOrganizeRule("autoTag", value)}
              ariaLabel="自动标签"
            />
          </div>
        </div>
      </div>

      {plan ? (
        <div className="rounded-2xl border border-surface-border bg-white p-5 shadow-sm dark:bg-ink">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <p className="text-xs font-semibold text-ink-muted">当前整理计划</p>
              <h2 className="mt-2 text-lg font-semibold text-ink dark:text-white">{plan.summary}</h2>
              <p className="mt-2 text-xs text-ink-muted">
                计划 ID: {plan.plan_id} · 创建于 {formatTime(plan.created_at)}
              </p>
            </div>
            <span className="rounded-full bg-surface-card px-3 py-1 text-xs font-semibold text-ink-muted">
              {plan.status === "applied" ? "已执行" : "待执行"}
            </span>
          </div>

          <div className="mt-4 grid gap-3 md:grid-cols-2">
            <div className="rounded-xl border border-surface-border bg-surface-card/40 p-4">
              <p className="text-xs font-semibold text-ink-muted">桌面顶层对象</p>
              <p className="mt-2 text-sm text-ink dark:text-slate-100">
                {plan.entry_names.length > 0 ? plan.entry_names.join("、") : "（无）"}
              </p>
            </div>
            <div className="rounded-xl border border-surface-border bg-surface-card/40 p-4">
              <p className="text-xs font-semibold text-ink-muted">操作数量</p>
              <p className="mt-2 text-lg font-semibold text-ink dark:text-slate-100">{plan.operations.length}</p>
            </div>
          </div>

          <ol className="mt-4 space-y-3">
            {plan.operations.map((operation, index) => (
              <li
                key={`${plan.plan_id}:${index}`}
                className="rounded-xl border border-surface-border bg-surface-card/30 p-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-medium text-ink dark:text-slate-100">
                    {index + 1}. {describeOperation(operation)}
                  </p>
                  <span className="rounded-full bg-white px-2 py-1 text-xs font-semibold text-ink-muted dark:bg-ink">
                    {operation.op}
                  </span>
                </div>
                {operation.reason ? <p className="mt-2 text-sm text-ink-muted">{operation.reason}</p> : null}
              </li>
            ))}
          </ol>
        </div>
      ) : null}

      <div className="rounded-2xl border border-surface-border bg-white p-5 shadow-sm dark:bg-ink">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="font-semibold text-ink dark:text-white">快照与撤回</p>
            <p className="mt-1 text-sm text-ink-muted">
              左侧是桌面整理快照，右侧是授权后的本地文件夹整理快照。撤回时只回滚系统自己执行过的动作。
            </p>
          </div>
          {latestSnapshot ? (
            <button
              type="button"
              className="rounded-xl border border-brand/40 px-3 py-2 text-sm font-semibold text-brand hover:bg-brand/5"
              disabled={busyKey !== null}
              onClick={() => void restoreSnapshot(latestSnapshot.snapshot_id)}
            >
              {busyKey === `restore:${latestSnapshot.snapshot_id}` ? "撤回中..." : "快速撤回最近桌面整理"}
            </button>
          ) : null}
        </div>

        <div className="mt-4 grid gap-4 lg:grid-cols-2">
          <section className="rounded-2xl border border-surface-border bg-surface-card/30 p-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="font-semibold text-ink dark:text-white">桌面整理快照</p>
                <p className="mt-1 text-xs text-ink-muted">来自 Desktop Organize 执行前自动创建的快照。</p>
              </div>
              <span className="rounded-full bg-white px-2 py-1 text-xs font-semibold text-ink-muted dark:bg-night-soft">
                {snapshots.length}
              </span>
            </div>
            {snapshots.length === 0 ? (
              <p className="mt-4 rounded-xl border border-dashed border-surface-border p-4 text-sm text-ink-muted">
                还没有桌面整理快照。
              </p>
            ) : (
              <div className="mt-4 space-y-3">
                {snapshots.map((snapshot) => (
                  <article
                    key={snapshot.snapshot_id}
                    className="rounded-xl border border-surface-border bg-white/70 p-4 dark:bg-night-soft"
                  >
                    <div className="min-w-0">
                      <p className="font-medium text-ink dark:text-slate-100">{snapshot.summary}</p>
                      <p className="mt-1 text-xs text-ink-muted">
                        {snapshot.snapshot_id} · {formatTime(snapshot.created_at)} · {snapshot.operation_count} 个操作
                      </p>
                      {snapshot.restored_at ? (
                        <p className="mt-1 text-xs text-ink-muted">
                          最近恢复时间：{formatTime(snapshot.restored_at)}
                        </p>
                      ) : null}
                    </div>
                    <div className="mt-3 flex flex-wrap gap-2">
                      <button
                        type="button"
                        className="rounded-lg border border-surface-border px-3 py-2 text-sm font-medium text-ink-muted hover:border-brand hover:text-brand"
                        disabled={busyKey !== null}
                        onClick={() => void restoreSnapshot(snapshot.snapshot_id)}
                      >
                        {busyKey === `restore:${snapshot.snapshot_id}` ? "恢复中..." : "按此快照撤回"}
                      </button>
                      <button
                        type="button"
                        className="rounded-lg border border-danger/30 px-3 py-2 text-sm font-medium text-danger hover:bg-danger/5"
                        disabled={busyKey !== null}
                        onClick={() => void removeSnapshot(snapshot.snapshot_id)}
                      >
                        {busyKey === `delete:${snapshot.snapshot_id}` ? "删除中..." : "删除快照"}
                      </button>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>

          <section className="rounded-2xl border border-surface-border bg-surface-card/30 p-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="font-semibold text-ink dark:text-white">文件夹整理快照</p>
                <p className="mt-1 text-xs text-ink-muted">只显示 file_manage 产生的移动、复制、重命名、删除等整理快照。</p>
              </div>
              <span className="rounded-full bg-white px-2 py-1 text-xs font-semibold text-ink-muted dark:bg-night-soft">
                {folderSnapshots.length}
              </span>
            </div>
            {folderSnapshots.length === 0 ? (
              <p className="mt-4 rounded-xl border border-dashed border-surface-border p-4 text-sm text-ink-muted">
                还没有文件夹整理快照。授权整理本地文件夹后会出现在这里。
              </p>
            ) : (
              <div className="mt-4 space-y-3">
                {folderSnapshots.map((snapshot) => (
                  <article
                    key={snapshot.snapshot_id}
                    className="rounded-xl border border-surface-border bg-white/70 p-4 dark:bg-night-soft"
                  >
                    <div className="min-w-0">
                      <p className="break-all font-medium text-ink dark:text-slate-100">
                        {folderSnapshotTitle(snapshot)}
                      </p>
                      <p className="mt-1 text-xs text-ink-muted">
                        {snapshot.snapshot_id} · {formatTime(snapshot.created_at)} · {snapshot.operation_count ?? 0} 个操作
                      </p>
                      {snapshot.actions?.length ? (
                        <div className="mt-2 flex flex-wrap gap-1.5">
                          {snapshot.actions.map((action) => (
                            <span
                              key={`${snapshot.snapshot_id}:${action}`}
                              className="rounded-full bg-brand/8 px-2 py-0.5 text-[11px] font-semibold text-brand"
                            >
                              {labelLocalAction(action)}
                            </span>
                          ))}
                        </div>
                      ) : null}
                      {snapshot.preview_paths?.length ? (
                        <p className="mt-2 line-clamp-2 break-all text-xs text-ink-muted">
                          {snapshot.preview_paths.slice(0, 3).join("  ·  ")}
                        </p>
                      ) : null}
                      {snapshot.restored_at ? (
                        <p className="mt-1 text-xs text-ink-muted">
                          最近恢复时间：{formatTime(snapshot.restored_at)}
                        </p>
                      ) : null}
                    </div>
                    <div className="mt-3 flex flex-wrap gap-2">
                      <button
                        type="button"
                        className="rounded-lg border border-surface-border px-3 py-2 text-sm font-medium text-ink-muted hover:border-brand hover:text-brand"
                        disabled={busyKey !== null}
                        onClick={() => void openFolderSnapshot(snapshot.snapshot_id)}
                      >
                        {busyKey === `folder-detail:${snapshot.snapshot_id}` ? "读取中..." : "查看详情"}
                      </button>
                      <button
                        type="button"
                        className="rounded-lg border border-surface-border px-3 py-2 text-sm font-medium text-ink-muted hover:border-brand hover:text-brand"
                        disabled={busyKey !== null}
                        onClick={() => void restoreFolderSnapshot(snapshot.snapshot_id)}
                      >
                        {busyKey === `folder-restore:${snapshot.snapshot_id}` ? "恢复中..." : "按此快照撤回"}
                      </button>
                      <button
                        type="button"
                        className="rounded-lg border border-danger/30 px-3 py-2 text-sm font-medium text-danger hover:bg-danger/5"
                        disabled={busyKey !== null}
                        onClick={() => void removeFolderSnapshot(snapshot.snapshot_id)}
                      >
                        {busyKey === `folder-delete:${snapshot.snapshot_id}` ? "删除中..." : "删除快照"}
                      </button>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>
        </div>
      </div>

      {selectedFolderSnapshot ? (
        <div
          className="fixed inset-0 z-50 flex justify-end bg-[#231b2d]/34 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
        >
          <button
            type="button"
            className="absolute inset-0 cursor-default"
            aria-label="关闭文件夹整理快照详情"
            onClick={() => {
              setSelectedFolderSnapshot(null);
              setFolderSnapshotConflicts(null);
            }}
          />
          <aside className="relative h-full w-full max-w-xl overflow-y-auto border-l border-white/50 bg-[rgba(255,250,246,0.94)] p-6 shadow-[0_18px_60px_rgba(35,27,45,0.28)] dark:border-white/10 dark:bg-[rgba(28,25,23,0.94)]">
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.24em] text-ink-muted">Folder Snapshot</p>
                <h2 className="mt-2 text-xl font-bold text-ink dark:text-white">文件夹整理快照详情</h2>
              </div>
              <button
                type="button"
                className="rounded-full border border-surface-border px-3 py-1.5 text-sm text-ink-muted hover:border-brand hover:text-brand"
                onClick={() => {
                  setSelectedFolderSnapshot(null);
                  setFolderSnapshotConflicts(null);
                }}
              >
                关闭
              </button>
            </div>

            <div className="mt-5 rounded-2xl border border-surface-border bg-white/70 p-4 dark:bg-night-soft">
              <p className="text-xs font-semibold text-ink-muted">整理过的文件夹</p>
              <p className="mt-2 break-all text-sm font-medium text-ink dark:text-slate-100">
                {folderSnapshotTitle(selectedFolderSnapshot)}
              </p>
              <p className="mt-2 text-xs text-ink-muted">
                {selectedFolderSnapshot.snapshot_id} · {formatTime(selectedFolderSnapshot.created_at)} ·{" "}
                {selectedFolderSnapshot.operation_count ?? selectedFolderSnapshot.operations?.length ?? 0} 个操作
              </p>
              {selectedFolderSnapshot.restored_at ? (
                <p className="mt-1 text-xs text-ink-muted">
                  最近恢复时间：{formatTime(selectedFolderSnapshot.restored_at)}
                </p>
              ) : null}
            </div>

            {folderSnapshotConflicts?.length ? (
              <div className="mt-4 rounded-2xl border border-danger/30 bg-danger/5 p-4">
                <p className="font-semibold text-danger">恢复遇到冲突</p>
                <p className="mt-1 text-sm text-ink-muted">这些路径在整理后发生过变化，系统不会强行覆盖。</p>
                <ul className="mt-3 space-y-2 text-sm text-danger">
                  {folderSnapshotConflicts.map((conflict, index) => (
                    <li key={`conflict:${index}`} className="break-all rounded-lg bg-white/70 p-2 dark:bg-night-soft">
                      {conflictText(conflict)}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}

            <div className="mt-5 space-y-3">
              <p className="font-semibold text-ink dark:text-white">整理前快照</p>
              {selectedFolderSnapshot.operations?.length ? (
                selectedFolderSnapshot.operations.map((operation: ToolAccessSnapshotOperation, index) => (
                  <article
                    key={`${selectedFolderSnapshot.snapshot_id}:op:${index}`}
                    className="rounded-2xl border border-surface-border bg-white/70 p-4 dark:bg-night-soft"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="font-medium text-ink dark:text-slate-100">
                        {index + 1}. {labelLocalAction(operation.action)}
                      </p>
                      <span className="rounded-full bg-brand/8 px-2 py-0.5 text-xs font-semibold text-brand">
                        {operation.action || "operation"}
                      </span>
                    </div>
                    <div className="mt-3 space-y-2 text-xs text-ink-muted">
                      <p className="break-all">
                        <span className="font-semibold text-ink dark:text-slate-200">整理前路径：</span>
                        {previewPath(operation.source)}
                      </p>
                      {operation.dest ? (
                        <p className="break-all">
                          <span className="font-semibold text-ink dark:text-slate-200">整理后路径：</span>
                          {previewPath(operation.dest)}
                        </p>
                      ) : null}
                      <p>{formatSnapshotMeta(operation.source_before)}</p>
                      {operation.dest_before ? <p>目标位置：{formatSnapshotMeta(operation.dest_before)}</p> : null}
                    </div>
                  </article>
                ))
              ) : (
                <p className="rounded-xl border border-dashed border-surface-border p-4 text-sm text-ink-muted">
                  这个快照没有可展示的操作详情。
                </p>
              )}
            </div>

            <div className="sticky bottom-0 mt-6 flex flex-wrap justify-end gap-2 border-t border-surface-border bg-[rgba(255,250,246,0.94)] py-4 dark:bg-[rgba(28,25,23,0.94)]">
              <button
                type="button"
                className="rounded-xl border border-surface-border px-4 py-2 text-sm font-medium text-ink-muted hover:border-brand hover:text-brand"
                onClick={() => {
                  setSelectedFolderSnapshot(null);
                  setFolderSnapshotConflicts(null);
                }}
              >
                关闭
              </button>
              <button
                type="button"
                className="rounded-xl border border-danger/30 px-4 py-2 text-sm font-medium text-danger hover:bg-danger/5"
                disabled={busyKey !== null}
                onClick={() => void removeFolderSnapshot(selectedFolderSnapshot.snapshot_id)}
              >
                {busyKey === `folder-delete:${selectedFolderSnapshot.snapshot_id}` ? "删除中..." : "删除快照"}
              </button>
              <button
                type="button"
                className="btn-brand !py-2"
                disabled={busyKey !== null}
                onClick={() => void restoreFolderSnapshot(selectedFolderSnapshot.snapshot_id)}
              >
                {busyKey === `folder-restore:${selectedFolderSnapshot.snapshot_id}` ? "恢复中..." : "按此快照撤回"}
              </button>
            </div>
          </aside>
        </div>
      ) : null}
    </div>
  );
}
