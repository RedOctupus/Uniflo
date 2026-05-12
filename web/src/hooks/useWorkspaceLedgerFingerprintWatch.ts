import { useEffect, useRef } from "react";
import { fetchWorkspaceLedger, type TaskWorkspaceRecord } from "@/lib/api";
import { CURRENT_TASK_WORKSPACE_KEY } from "@/lib/sessionTaskWorkspace";

type Fp = {
  updated_at: string;
  status: string;
  run_len: number;
  todo_total: number;
  todo_done_like: number;
  ctx_by_status: string;
  results: number;
  plan_steps: number;
  title: string;
  goal_len: number;
  locked_root_id: string;
};

function fpFromWorkspace(w: TaskWorkspaceRecord): Fp {
  const steps = w.execution_plan && typeof w.execution_plan === "object" ? (w.execution_plan as { steps?: unknown }).steps : undefined;
  const planSteps = Array.isArray(steps) ? steps.length : 0;
  const doneLike = w.todos.filter((t) =>
    ["done", "completed", "success"].includes(String(t.status || "").toLowerCase()),
  ).length;
  const ctxSig = [...w.context_refs]
    .map((c) => `${c.id}:${c.status}`)
    .sort()
    .join("|");

  return {
    updated_at: w.updated_at || "",
    status: w.status || "",
    run_len: w.run_ids?.length ?? 0,
    todo_total: w.todos?.length ?? 0,
    todo_done_like: doneLike,
    ctx_by_status: ctxSig,
    results: w.result_refs?.length ?? 0,
    plan_steps: planSteps,
    title: (w.title || "").slice(0, 200),
    goal_len: (w.goal || "").length,
    locked_root_id: w.locked_root_id || "",
  };
}

function diffFp(before: Fp, after: Fp): string[] {
  const lines: string[] = [];
  if (before.status !== after.status) lines.push(`状态 ${before.status} → ${after.status}`);
  if (before.run_len !== after.run_len)
    lines.push(`运行记录 ${before.run_len} → ${after.run_len} 条`);
  if (before.todo_total !== after.todo_total || before.todo_done_like !== after.todo_done_like) {
    lines.push(`待办 ${before.todo_done_like}/${before.todo_total} → ${after.todo_done_like}/${after.todo_total}`);
  }
  if (before.ctx_by_status !== after.ctx_by_status) lines.push("上下文引用有更新");
  if (before.results !== after.results) lines.push(`成果引用 ${before.results} → ${after.results}`);
  if (before.plan_steps !== after.plan_steps) lines.push(`计划步骤 ${before.plan_steps} → ${after.plan_steps}`);
  if (before.title !== after.title) lines.push("任务标题已更新");
  if (before.goal_len !== after.goal_len) lines.push("任务目标描述有调整");
  if (before.locked_root_id !== after.locked_root_id) lines.push("资料根目录锁定有变化");
  return lines;
}

export type WorkspaceLedgerNotice = {
  workspaceId: string;
  workspaceTitle: string;
  lines: string[];
};

/**
 * 轮询任务工作区台账：优先 `sessionTaskWorkspaceId`（当前对话绑定）；否则退回 localStorage 全局指针。
 * （跨标签：`storage` 后由外层重挂载或依赖变更驱动；本 hook 在 tick 内每次重读指针。）
 */
export function useWorkspaceLedgerFingerprintWatch(options: {
  enabled: boolean;
  pollMs?: number;
  onNotice: (payload: WorkspaceLedgerNotice) => void;
  /** 当前聊天会话绑定的任务工作区 id（会话策略 B） */
  sessionTaskWorkspaceId?: string | null;
}): void {
  const { enabled, pollMs = 5000, onNotice, sessionTaskWorkspaceId } = options;
  const prevRef = useRef<{ wsId: string; fp: Fp } | null>(null);
  const onNoticeRef = useRef(onNotice);
  const sessionTwRef = useRef(sessionTaskWorkspaceId);
  onNoticeRef.current = onNotice;
  sessionTwRef.current = sessionTaskWorkspaceId;

  useEffect(() => {
    if (!enabled) {
      prevRef.current = null;
      return;
    }
    let cancelled = false;

    const tick = async () => {
      let wid = "";
      const bound = typeof sessionTwRef.current === "string" ? sessionTwRef.current.trim() : "";
      if (bound) {
        wid = bound;
      } else {
        try {
          wid = localStorage.getItem(CURRENT_TASK_WORKSPACE_KEY)?.trim() ?? "";
        } catch {
          /* ignore */
        }
      }
      if (!wid) {
        prevRef.current = null;
        return;
      }
      const ledger = await fetchWorkspaceLedger(wid);
      if (cancelled || !ledger) return;
      const w = ledger.workspace;
      const next = fpFromWorkspace(w);
      const prev = prevRef.current;
      if (!prev || prev.wsId !== wid) {
        prevRef.current = { wsId: wid, fp: next };
        return;
      }
      const same =
        prev.fp.updated_at === next.updated_at &&
        prev.fp.status === next.status &&
        prev.fp.run_len === next.run_len &&
        prev.fp.todo_total === next.todo_total &&
        prev.fp.todo_done_like === next.todo_done_like &&
        prev.fp.ctx_by_status === next.ctx_by_status &&
        prev.fp.results === next.results &&
        prev.fp.plan_steps === next.plan_steps &&
        prev.fp.title === next.title &&
        prev.fp.goal_len === next.goal_len &&
        prev.fp.locked_root_id === next.locked_root_id;
      if (same) return;

      const lines = diffFp(prev.fp, next);
      prevRef.current = { wsId: wid, fp: next };
      if (lines.length === 0) {
        lines.push("任务台账已更新");
      }
      onNoticeRef.current({
        workspaceId: wid,
        workspaceTitle: (w.title || w.goal || wid).trim().slice(0, 120),
        lines,
      });
    };

    const id = window.setInterval(() => void tick(), pollMs);
    void tick();
    return () => {
      cancelled = true;
      window.clearInterval(id);
    };
  }, [enabled, pollMs, sessionTaskWorkspaceId]);
}
