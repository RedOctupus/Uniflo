/**
 * Pure helpers shared by Workspace 总览 & 主对话工作台镜像卡片，数值与语义保持一致。
 */

import type { TaskWorkspaceRecord, TaskWorkspaceResultRef, TaskWorkspaceTodo, WorkspaceLedger } from "@/lib/api";

function isRecord(x: unknown): x is Record<string, unknown> {
  return !!x && typeof x === "object";
}

export function ledgerTodoProgress(todos: TaskWorkspaceTodo[]): { done: number; total: number } {
  const total = todos.length;
  const done = todos.filter((todo) =>
    ["done", "completed", "success"].includes(String(todo.status || "").toLowerCase()),
  ).length;
  return { done, total };
}

export function ledgerPlanStepCount(workspace: TaskWorkspaceRecord): number {
  const raw = workspace.execution_plan?.steps;
  return Array.isArray(raw) ? raw.filter(isRecord).length : 0;
}

/** For run status chip (aligned with Workspace statusLabel subset). */
export function ledgerRunStatusLabel(raw: unknown): string {
  const s = String(raw ?? "").toLowerCase();
  const map: Record<string, string> = {
    draft: "草稿",
    active: "进行中",
    completed: "已完成",
    archived: "已归档",
    blocked: "受阻",
    running: "运行中",
    succeeded: "成功",
    failed: "失败",
    created: "已创建",
    done: "已完成",
    pending: "待处理",
    unknown: "未知",
  };
  return map[s] ?? (raw !== undefined && raw !== null && String(raw) !== "" ? String(raw) : "—");
}

export function compactLedgerId(id: string): string {
  if (id.length <= 14) return id;
  return `${id.slice(0, 8)}…${id.slice(-4)}`;
}

const LEGACY_GENERIC_RESULT_TITLES = new Set([
  "Draft result",
  "Run result",
  "Summary result",
  "Report result",
  "Email draft",
  "Proposal draft",
  "Notes",
]);

export function collapseMirrorWhitespace(s: string): string {
  return String(s ?? "")
    .replace(/\u00a0/g, " ")
    .replace(/[ \t\r\f\v]+/g, " ")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

const RESULT_PREVIEW_MAX = 96;

function clipMirrorLine(raw: string): string {
  const t = raw.trim();
  if (t.length <= RESULT_PREVIEW_MAX) return t;
  return `${t.slice(0, RESULT_PREVIEW_MAX - 1)}…`;
}

export function ledgerResultPreviewLine(result: TaskWorkspaceResultRef): string {
  const title = String(result.title ?? "").trim();
  const desc = String(result.description ?? "").trim();
  let line = "";
  if (title && !LEGACY_GENERIC_RESULT_TITLES.has(title)) line = title;
  else if (desc) {
    const firstLine = desc.split(/\r?\n/).find((l) => l.trim());
    line = (firstLine ?? desc).trim();
  } else line = title || result.ref_id;
  return clipMirrorLine(line);
}

/** Same rules as Workspace 总览：去重视图。 */
export function dedupeLedgerResultRefsMirror(refs: TaskWorkspaceResultRef[]): TaskWorkspaceResultRef[] {
  const seenRun = new Set<string>();
  const seenLabel = new Set<string>();
  const out: TaskWorkspaceResultRef[] = [];
  for (let i = refs.length - 1; i >= 0; i--) {
    const r = refs[i];
    const sid = String(r.metadata?.source_run_id ?? "").trim();
    const preview = collapseMirrorWhitespace(ledgerResultPreviewLine(r)).toLowerCase();
    if (sid) {
      if (seenRun.has(sid)) continue;
      seenRun.add(sid);
    } else if (preview) {
      if (seenLabel.has(preview)) continue;
      seenLabel.add(preview);
    }
    out.push(r);
  }
  out.reverse();
  return out;
}

export function ledgerNextStepLines(ledger: WorkspaceLedger): string[] {
  const recommended = ledger.recommended_context_refs.length;
  const progress = ledgerTodoProgress(ledger.todos);
  const steps = ledgerPlanStepCount(ledger.workspace);
  const lines: string[] = [];
  if (recommended > 0) lines.push(`在「上下文」页确认或隐藏 ${recommended} 条推荐。`);
  if (steps > 0) lines.push(`检查 ${steps} 个计划步骤。`);
  if (progress.total > progress.done) lines.push(`推进 ${progress.total - progress.done} 个未完成 todo。`);
  if (recommended === 0 && progress.total === progress.done) {
    lines.push("当前没有阻塞项，可以继续在对话中执行或归档。");
  }
  return lines.length > 0 ? lines : ["打开工作台查看详情。"];
}
