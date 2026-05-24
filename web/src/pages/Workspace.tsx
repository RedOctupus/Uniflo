import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  addWorkspaceFileContext,
  confirmWorkspacePlan,
  confirmWorkspaceContext,
  deletePlanStep,
  createTaskWorkspace,
  createWorkspaceRoot,
  deleteTaskWorkspace,
  deleteWorkspaceRoot,
  fetchModelId,
  fetchTaskWorkspaces,
  fetchWorkspaceLedger,
  fetchWorkspaceList,
  appendPlanStep,
  fetchWorkspaceUndoHistory,
  generateTaskWorkspaceTitle,
  generateWorkspacePlan,
  lockWorkspaceRoot,
  rejectWorkspaceContext,
  runPlanStep,
  undoWorkspace,
  unlockWorkspaceRoot,
  patchTaskWorkspace,
  updatePlanStep,
  updateWorkspaceTodo,
  deleteWorkspaceTodo,
  uploadWorkspaceContextFiles,
  type TaskWorkspaceContextRef,
  type TaskWorkspaceRecord,
  type TaskWorkspaceTodo,
  type WorkspaceEntry,
  type WorkspaceLedger,
  type WorkspaceRootInfo,
} from "@/lib/api";
import type { WorkspaceUndoHistoryItem } from "@/lib/api";
import { useWorkspaceRoots } from "@/hooks/useWorkspaceRoots";
import { FALLBACK_BUILTIN_ROOTS } from "@/lib/workspaceRootsFallback";
import { StorageFileBrowser } from "@/pages/Storage";
import { WorkflowPanel } from "@/pages/WorkflowStudio";
import { WorkspaceChatPanel } from "@/components/WorkspaceChatPanel";
import { BrandLogoAnimated } from "@/components/BrandLogo";
import { CURRENT_TASK_WORKSPACE_KEY } from "@/lib/sessionTaskWorkspace";
import {
  ledgerLatestRunCaption,
  dedupeLedgerResultRefsMirror,
  ledgerNextStepLines,
  ledgerResultPreviewLine,
  ledgerRunStatusLabel,
  ledgerTodoProgress,
} from "@/lib/workspaceLedgerMirrorUtils";

type WorkspaceTab = "overview" | "context" | "workflow" | "runs" | "files";

const TABS: Array<{ id: WorkspaceTab; label: string }> = [
  { id: "overview", label: "Overview" },
  { id: "workflow", label: "Studio" },
  { id: "context", label: "Context" },
  { id: "files", label: "Files" },
];

/** 与 AI Home 主对话栏同一套：外层磨砂 + 内层低对比暖色描边（避免「铁框白板」） */
const WS_PAGE_SHELL = "typeless-shell";
const WS_CARD_PAD = "p-4";
const WS_CARD = `typeless-panel ${WS_CARD_PAD}`;
const WS_ASIDE = "typeless-panel p-3";
const WS_CARD_LOOSE = "typeless-panel p-8";
const WORKSPACE_TASKS_COLLAPSED_KEY = "uniflo.workspaceTasksCollapsed";
/** 任务列表单行卡片（无内边距，由内部 button 负责 padding） */
const WS_LIST_ROW_IDLE = "typeless-row p-0 overflow-hidden";

function loadCurrentWorkspaceId(): string {
  try {
    return localStorage.getItem(CURRENT_TASK_WORKSPACE_KEY) || "";
  } catch {
    return "";
  }
}

function loadWorkspaceTasksCollapsed(): boolean {
  try {
    return localStorage.getItem(WORKSPACE_TASKS_COLLAPSED_KEY) === "true";
  } catch {
    return false;
  }
}

function persistWorkspaceTasksCollapsed(collapsed: boolean): void {
  try {
    localStorage.setItem(WORKSPACE_TASKS_COLLAPSED_KEY, collapsed ? "true" : "false");
  } catch {
    // ignore unavailable storage
  }
}

function persistCurrentWorkspaceId(id: string) {
  try {
    if (id) localStorage.setItem(CURRENT_TASK_WORKSPACE_KEY, id);
    else localStorage.removeItem(CURRENT_TASK_WORKSPACE_KEY);
  } catch {
    /* ignore */
  }
}

function formatDate(value?: string | number | null): string {
  if (!value) return "—";
  const date = typeof value === "number" ? new Date(value * 1000) : new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString("en-US", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "Asia/Shanghai",
  });
}

function formatUndoAt(iso: string | null): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString("en-US", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    timeZone: "Asia/Shanghai",
  });
}


function statusClass(status: string): string {
  if (status === "completed")
    return "border-success/30 bg-success/10 text-success dark:border-success/30 dark:bg-success/10 dark:text-success";
  if (status === "archived")
    return "border-warmBorder bg-[rgba(255,250,246,0.26)] text-ink-muted dark:border-night-border dark:bg-night-soft dark:text-onDark/65";
  if (status === "blocked" || status === "failed")
    return "border-danger/30 bg-danger/10 text-danger dark:border-danger/30 dark:bg-danger/10 dark:text-danger";
  if (status === "draft")
    return "border-warn/30 bg-warn/15 text-ink dark:border-warn/30 dark:bg-warn/15 dark:text-onDark";
  return "border-[#24368f]/30 bg-[#2436bd]/10 text-[#24368f] dark:border-[#24368f]/30 dark:bg-[#2436bd]/10 dark:text-[#24368f]";
}

function statusLabel(status: string): string {
  const map: Record<string, string> = {
    draft: "Draft",
    active: "In Progress",
    completed: "Completed",
    archived: "Archived",
    blocked: "Blocked",
    running: "Running",
    succeeded: "Succeeded",
    failed: "Failed",
    created: "Created",
    done: "Done",
    pending: "Pending",
    unknown: "Unknown",
  };
  return map[status] ?? status;
}

/** 运行轨迹事件 → 面向用户的短标题（中文） */
const TRACE_STEP_TITLES: Record<string, string> = {
  run_created: "Run started",
  agent_started: "Assistant reasoning started",
  run_succeeded: "Run completed successfully",
  run_failed: "Run encountered an issue",
  tool_calls_planned: "Tool calls planned",
  tool_calls_finished: "Tool calls finished",
  asset_search_prioritized: "Asset search prioritized",
  skill_read_planned: "Skill guide queued",
  workflow_planned: "Workflow planned",
  workflow_app_rendered: "Workflow UI rendered",
  workflow_run_created: "Workflow run created",
  workflow_step_started: "Workflow step started",
  workflow_step_completed: "Workflow step completed",
  workflow_step_failed: "Workflow step failed",
  workflow_step_blocked: "Workflow step blocked",
  workflow_step_waiting_user: "Waiting for user input",
  workflow_run_completed: "Workflow completed",
  workspace_created: "Task workspace created",
  workspace_run_attached: "Run attached to task",
  workspace_context_resolved: "Task context loaded",
  context_added: "Context added",
};

/** 工具/能力内部名 → 简短中文 */
const TOOL_FRIENDLY: Record<string, string> = {
  assets: "Asset search",
  workflow: "Workflow",
  read_file: "Read file",
  write_file: "Write file",
  exec: "Run command",
  my: "Custom skill",
  ask_user: "Ask user",
  grep: "Content search",
  list_dir: "List directory",
  glob: "Pattern file search",
  search: "Search",
  summarize: "Summarize",
  web_fetch: "Fetch webpage",
  web_search: "Web search",
};

function humanizeIdentifier(raw: string): string {
  if (!raw) return raw;
  return raw
    .replace(/_/g, " ")
    .replace(/([a-z])([A-Z])/g, "$1 $2")
    .trim();
}

function friendlyToolLabel(name: string): string {
  const n = name.trim();
  return TOOL_FRIENDLY[n] ?? humanizeIdentifier(n);
}

function tracePlannedToolNames(data: Record<string, unknown>): string[] {
  const raw = data.tool_calls;
  if (!Array.isArray(raw)) return [];
  const names: string[] = [];
  for (const item of raw) {
    if (!isRecord(item)) continue;
    const name = item.name;
    if (typeof name === "string" && name && !names.includes(name)) names.push(name);
  }
  return names;
}

function traceEventSubtitle(
  type: string,
  data: unknown,
  rootLabel?: string,
): string | null {
  if (!isRecord(data)) return rootLabel ?? null;

  if (type === "tool_calls_planned") {
    const labels = tracePlannedToolNames(data).map(friendlyToolLabel);
    if (labels.length) return labels.join(", ");

    return null;
  }

  if (type === "asset_search_prioritized") {
    const namesRaw = data.deferred_tool_names;
    if (Array.isArray(namesRaw) && namesRaw.length > 0) {
      const labels = namesRaw.map((n) => friendlyToolLabel(String(n)));
      return `Next up: ${labels.join(", ")}`;
    }
    const count = data.deferred_tool_count;
    if (typeof count === "number" && count > 0) return `${count} more step(s) queued`;
    return null;
  }

  if (type === "workspace_context_resolved") {
    const refs = data.context_refs;
    if (Array.isArray(refs)) return `${refs.length} reference(s)`;
    return null;
  }

  if (type === "skill_read_planned") {
    const args = data.arguments;
    if (isRecord(args) && typeof args.path === "string") {
      const short = args.path.replace(/^.*[/\\]skills[/\\]/i, "").replace(/^\//, "");
      return short || args.path;
    }
    return null;
  }

  if (type === "workspace_created" && typeof data.status === "string") {
    return data.status === "draft" ? "Draft task" : null;
  }

  if (type === "run_failed" && typeof data.error === "string" && data.error) {
    return data.error.length > 120 ? `${data.error.slice(0, 117)}…` : data.error;
  }

  if (type === "tool_calls_finished") {
    const results = data.tool_results;
    if (Array.isArray(results) && results.length > 0) return `${results.length} item(s) in this run`;
    return null;
  }

  if (type === "workflow_planned") {
    if (typeof data.title === "string" && data.title.trim()) return data.title.trim();
    if (typeof data.goal === "string" && data.goal.trim()) return data.goal.trim();
    return null;
  }

  if (type === "workflow_app_rendered") {
    if (typeof data.name === "string" && data.name.trim()) return data.name.trim();
    if (typeof data.path === "string" && data.path.trim()) return data.path.trim();
    return null;
  }

  if (type.startsWith("workflow_step_")) {
    const name = typeof data.name === "string" ? data.name.trim() : "";
    const stepId = typeof data.step_id === "string" ? data.step_id.trim() : "";
    const err = typeof data.error === "string" ? data.error.trim() : "";
    return err ? `${stepId || name} · ${err}` : name || stepId || null;
  }

  if (type === "workflow_run_created" || type === "workflow_run_completed") {
    if (typeof data.plan_id === "string" && data.plan_id.trim()) return data.plan_id.trim();
    if (typeof data.final_output === "string" && data.final_output.trim()) return data.final_output.slice(0, 120);
    return null;
  }

  return rootLabel ?? null;
}

function friendlyTraceTitle(type: string | undefined): string {
  const t = type ?? "unknown";
  return TRACE_STEP_TITLES[t] ?? humanizeIdentifier(t);
}

/** 任务列表行的展示文案：标题为空时用 goal / workspace id 兜底；进入编辑时初始值须与此一致，否则会变成「点开是空的、松开又变回 id」 */
function workspaceListLabel(w: TaskWorkspaceRecord): string {
  const title = String(w.title ?? "").trim();
  if (title) return title;
  const goal = String(w.goal ?? "").trim();
  if (goal) return goal;
  return w.id;
}

/** 运行卡片上用于替代「运行编号」的可读上下文：任务名 +（可选）目标，避免复述同一句用户提问 */
function runCardTaskContext(workspace: TaskWorkspaceRecord, runInput: string): { taskName?: string; taskGoal?: string } {
  const input = runInput.trim();
  const title = String(workspace.title || "").trim();
  const goal = String(workspace.goal || "").trim();

  const taskName = title || undefined;
  let taskGoal: string | undefined;
  if (!goal || goal === input) return { taskName, taskGoal };

  const goalHead = goal.length > 48 ? `${goal.slice(0, 45)}…` : goal;
  const inputHead = input.length > 48 ? `${input.slice(0, 45)}…` : input;
  if (goalHead === inputHead) return { taskName, taskGoal };
  if (input.includes(goal.slice(0, Math.min(goal.length, 24)))) return { taskName, taskGoal };

  taskGoal = goal;
  return { taskName, taskGoal };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function contextMeta(ref: TaskWorkspaceContextRef): Record<string, unknown> {
  const resolved = isRecord(ref.resolved) ? ref.resolved : {};
  return { ...resolved, ...(ref.metadata ?? {}) };
}

function contextEntryLabel(value: unknown): string {
  if (value === "directory") return "Folder";
  if (value === "file") return "File";
  return "";
}

/** 上下文引用类型 → 列表上的中文标签 */
function contextKindLabel(kind: string): string {
  const m: Record<string, string> = {
    run: "Run history",
    memory: "Memory",
    asset: "Asset",
    library: "Library file",
  };
  return m[kind] ?? humanizeIdentifier(kind);
}

function contextRefStatusLabel(status: string): string {
  const m: Record<string, string> = {
    recommended: "Pending",
    confirmed: "Adopted",
    rejected: "Ignored",
  };
  return m[status] ?? status;
}

function contextRefStatusChipClass(status: string): string {
  if (status === "confirmed")
    return "border-success/30 bg-success/10 text-success dark:border-success/30 dark:bg-success/10 dark:text-success";
  if (status === "rejected")
    return "border-ink-muted/25 bg-[rgba(255,250,246,0.26)] text-ink-muted dark:border-night-border dark:bg-night-soft dark:text-onDark/60";
  return "border-warn/35 bg-warn/10 text-ink dark:border-warn/35 dark:bg-warn/10 dark:text-onDark";
}

function localizeContextTitle(kind: string, title: string | null | undefined): string {
  const t = (title || "").trim();
  if (kind === "memory") {
    const lower = t.toLowerCase();
    if (lower === "long-term memory") return "Long-term Memory";
    if (lower === "user preferences") return "User Preferences";
    if (lower === "assistant stance") return "Assistant Stance";
    if (lower === "recent history") return "Recent History";
  }
  if (!t) {
    if (kind === "run") return "Previous Assistant Reply";
    if (kind === "memory") return "Memory Snippet";
    if (kind === "asset") return "Asset Entry";
    if (kind === "library") return "Library File";
    return "Context";
  }
  return t;
}

function contextCardHint(kind: string): string {
  if (kind === "run") return "From a previous assistant reply. Click Adopt to include it in this run.";
  if (kind === "memory") return "Excerpt from local memory files. Adopted items are injected into this run context.";
  if (kind === "asset") return "File or directory inside the workspace. Adopted items are injected as context assets.";
  if (kind === "library") return "Long-term Library file. Adopted items keep their file_id and source metadata for later runs.";
  return "Adopted items will be included in this run context.";
}

function collapseContextWhitespace(s: string): string {
  return s.replace(/\s+/g, " ").trim();
}

function formatStepLastRunAt(iso: string | null | undefined): string {
  const raw = (iso ?? "").trim();
  if (!raw) return "";
  const d = new Date(raw);
  if (Number.isNaN(d.getTime())) return raw;
  return d.toLocaleString("en-US", {
    dateStyle: "short",
    timeStyle: "short",
    timeZone: "Asia/Shanghai",
  });
}

/** 列表卡片上的短预览（单行语义，避免整段模型输出糊在脸上） */
function contextDescriptionPreview(raw: string | null | undefined, maxLen: number): string {
  if (!raw) return "";
  const one = collapseContextWhitespace(raw);
  if (one.length <= maxLen) return one;
  return `${one.slice(0, maxLen - 1)}…`;
}

function planSteps(workspace: TaskWorkspaceRecord | null): Array<Record<string, unknown>> {
  const raw = workspace?.execution_plan?.steps;
  return Array.isArray(raw) ? raw.filter(isRecord) : [];
}

/** 供 AI 总结任务名：拼接目标、计划、待办与近期运行输入（与对话总结标题同源思路） */
function buildWorkspaceTitleTranscript(
  workspace: TaskWorkspaceRecord,
  ledger: WorkspaceLedger | null,
  selectedId: string,
): string {
  const lw = ledger && ledger.workspace.id === selectedId ? ledger : null;
  const chunks: string[] = [];
  const g = String(workspace.goal ?? "").trim();
  const u = String(workspace.user_input ?? "").trim();
  if (g) chunks.push(`【任务目标】\n${g}`);
  if (u && u !== g) chunks.push(`【用户输入】\n${u}`);
  const steps = planSteps(workspace);
  if (steps.length) {
    const lines = steps.slice(0, 24).map((s, i) => {
      const name = String(s.name ?? s.id ?? "").trim() || `步骤${i + 1}`;
      const eo = String(s.expected_output ?? "").trim();
      const head = eo.length > 200 ? `${eo.slice(0, 197)}…` : eo;
      return head ? `- ${name}（${head}）` : `- ${name}`;
    });
    chunks.push(`【执行计划】\n${lines.join("\n")}`);
  }
  const todos = lw?.todos ?? workspace.todos;
  if (todos.length) {
    const lines = todos
      .slice(0, 32)
      .map((t) => `- ${String(t.title ?? "").trim()}`)
      .filter((line) => line.length > 2);
    if (lines.length) chunks.push(`【待办】\n${lines.join("\n")}`);
  }
  if (lw?.runs?.length) {
    const runLines: string[] = [];
    for (const item of lw.runs.slice(0, 4)) {
      const run = item.run;
      if (!run) continue;
      const inp = typeof run.input === "string" ? run.input.trim() : "";
      if (!inp) continue;
      runLines.push(`- ${inp.length > 360 ? `${inp.slice(0, 357)}…` : inp}`);
    }
    if (runLines.length) chunks.push(`【近期运行输入节选】\n${runLines.join("\n")}`);
  }
  return chunks.join("\n\n").slice(0, 8000);
}

type PlanChecklistItem = { id: string; title: string; done: boolean };

function stepChecklist(step: Record<string, unknown>): PlanChecklistItem[] {
  const raw = step.checklist;
  if (!Array.isArray(raw)) return [];
  const out: PlanChecklistItem[] = [];
  for (let i = 0; i < raw.length; i++) {
    const item = raw[i];
    if (typeof item === "string") {
      const title = item.trim();
      if (title) out.push({ id: `chk_inline_${i}`, title, done: false });
      continue;
    }
    if (!isRecord(item)) continue;
    const id = String(item.id ?? "").trim();
    const title = String(item.title ?? item.text ?? "").trim();
    if (!id || !title) continue;
    out.push({ id, title, done: Boolean(item.done) });
  }
  return out;
}

/** 无 linked_checklist_ids 时视为该步骤全部细项；显式 [] 表示未勾选任何细项映射 */
function todoLinkedChecklist(todo: TaskWorkspaceTodo, step: Record<string, unknown> | undefined): PlanChecklistItem[] {
  const all = step ? stepChecklist(step) : [];
  const raw = (todo.metadata as Record<string, unknown>)?.linked_checklist_ids;
  if (!all.length) return [];
  if (!Array.isArray(raw)) return all;
  if (raw.length === 0) return [];
  const set = new Set(raw.map(String));
  return all.filter((c) => set.has(c.id));
}

function todoDoneStatus(status: string | undefined): boolean {
  return ["done", "completed", "success"].includes(status || "");
}

function primaryTodoForPlanStep(stepId: string, todosByStep: Map<string, TaskWorkspaceTodo[]>): TaskWorkspaceTodo | undefined {
  return todosByStep.get(stepId)?.[0];
}

function workspaceTodosWithoutPlanStep(workspace: TaskWorkspaceRecord): TaskWorkspaceTodo[] {
  return workspace.todos.filter((todo) => {
    const sid = String((todo.metadata as Record<string, unknown>)?.step_id ?? "").trim();
    return !sid;
  });
}

function buildTodosByStepMap(ws: TaskWorkspaceRecord): Map<string, TaskWorkspaceTodo[]> {
  const map = new Map<string, TaskWorkspaceTodo[]>();
  for (const todo of ws.todos) {
    const sid = String((todo.metadata as Record<string, unknown>)?.step_id ?? "__none__");
    if (!map.has(sid)) map.set(sid, []);
    map.get(sid)!.push(todo);
  }
  return map;
}

function WorkspaceEmptyState({ onCreate }: { onCreate: () => void }) {
  return (
    <div className="particle-readable-surface flex min-h-[420px] flex-col items-center justify-center rounded-panel border border-dashed border-warmBorder/70 px-6 text-center dark:border-warmBorder/40">
      <p className="text-base font-semibold text-ink dark:text-onDark">No task workspace yet</p>
      <p className="mt-2 max-w-md text-sm text-ink-muted dark:text-onDark/75">
        After you create a task workspace, the system will suggest context, plans, and todos. Run history and results will also be aggregated here.
      </p>
      <button type="button" className="btn-brand mt-5" onClick={onCreate}>
        New Task
      </button>
    </div>
  );
}

function CreateWorkspacePanel({
  busy,
  onCancel,
  onCreate,
}: {
  busy: boolean;
  onCancel: () => void;
  onCreate: (payload: { title?: string; goal: string }) => void;
}) {
  const [title, setTitle] = useState("");
  const [goal, setGoal] = useState("");

  return (
    <div className={WS_CARD}>
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-base font-semibold text-ink dark:text-onDark">Create Task Workspace</h2>
        <button type="button" className="text-sm text-ink-muted hover:text-ink" onClick={onCancel}>
          Cancel
        </button>
      </div>
      <div className="mt-4 space-y-3">
        <label className="block">
          <span className="text-xs font-medium text-ink-muted">Title</span>
          <input
            className="mt-1 w-full rounded-lg border border-warmBorder bg-[rgba(255,251,246,0.76)] px-3 py-2 text-sm text-ink outline-none focus:border-[#24368f] dark:bg-night-soft dark:text-onDark"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Client proposal prep"
          />
        </label>
        <label className="block">
          <span className="text-xs font-medium text-ink-muted">Goal</span>
          <textarea
            className="mt-1 min-h-24 w-full rounded-lg border border-warmBorder bg-[rgba(255,251,246,0.76)] px-3 py-2 text-sm text-ink outline-none focus:border-[#24368f] dark:bg-night-soft dark:text-onDark"
            value={goal}
            onChange={(e) => setGoal(e.target.value)}
            placeholder="Prepare the next client proposal based on meeting notes and client materials."
          />
        </label>
      </div>
      <button
        type="button"
        className="btn-brand mt-4 w-full"
        disabled={busy || !goal.trim()}
        onClick={() => onCreate({ title: title.trim() || undefined, goal: goal.trim() })}
      >
        {busy ? "Creating..." : "Create and discover context"}
      </button>
    </div>
  );
}

function WorkspaceList({
  workspaces,
  selectedId,
  onSelect,
  onDelete,
  deletingId,
  onRename,
}: {
  workspaces: TaskWorkspaceRecord[];
  selectedId: string;
  onSelect: (id: string) => void;
  onDelete: (id: string) => void;
  deletingId: string | null;
  onRename?: (id: string, newTitle: string) => void;
}) {
  return (
    <div className="space-y-2">
      {workspaces.map((workspace) => {
        const active = workspace.id === selectedId;
        const progress = ledgerTodoProgress(workspace.todos);
        const deleting = deletingId === workspace.id;
        return (
          <WorkspaceCard
            key={workspace.id}
            workspace={workspace}
            active={active}
            progress={progress}
            deleting={deleting}
            onSelect={() => onSelect(workspace.id)}
            onDelete={() => onDelete(workspace.id)}
            onRename={onRename ? (t) => onRename(workspace.id, t) : undefined}
          />
        );
      })}
    </div>
  );
}

function WorkspaceCard({
  workspace,
  active,
  progress,
  deleting,
  onSelect,
  onDelete,
  onRename,
}: {
  workspace: TaskWorkspaceRecord;
  active: boolean;
  progress: { done: number; total: number };
  deleting: boolean;
  onSelect: () => void;
  onDelete: () => void;
  onRename?: (newTitle: string) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);
  const [history, setHistory] = useState<string[]>([]);
  const [histIdx, setHistIdx] = useState(-1);

  useEffect(() => {
    if (editing) { inputRef.current?.select(); setHistIdx(-1); }
  }, [editing]);

  const startRename = (e: React.MouseEvent) => {
    e.stopPropagation();
    setDraft(workspaceListLabel(workspace));
    setEditing(true);
    setHistIdx(-1);
  };

  const saveRename = async () => {
    const val = draft.trim();
    if (!val || !onRename) { setEditing(false); return; }
    try {
      await onRename(val);
      setHistory((prev) => [val, ...prev.filter((t) => t !== val)].slice(0, 20));
      setHistIdx(-1);
    } finally {
      setEditing(false);
    }
  };

  return (
    <div
      className={[
        "flex min-w-0 transition",
        active
          ? "typeless-tab-active flex min-w-0 overflow-hidden p-0"
          : WS_LIST_ROW_IDLE,
      ].join(" ")}
    >
      <button
        type="button"
        onClick={() => { if (!editing) onSelect(); }}
        className="min-w-0 flex-1 px-3 py-3 text-left"
      >
        <div className="flex items-center justify-between gap-2">
          {editing ? (
            <input
              ref={inputRef}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => {
                if (e.nativeEvent.isComposing) return;
                if (e.key === "Enter") { e.preventDefault(); void saveRename(); }
                else if (e.key === "Escape") setEditing(false);
                else if (e.key === "ArrowUp") {
                  if (history.length === 0) return;
                  const next = Math.min(histIdx + 1, history.length - 1);
                  setHistIdx(next);
                  setDraft(history[next]);
                  e.preventDefault();
                } else if (e.key === "ArrowDown") {
                  if (histIdx <= 0) { setHistIdx(-1); setDraft(workspaceListLabel(workspace)); return; }
                  const next = histIdx - 1;
                  setHistIdx(next);
                  setDraft(history[next]);
                  e.preventDefault();
                }
              }}
              onBlur={saveRename}
              className="min-w-0 truncate text-sm font-semibold text-ink dark:text-onDark bg-transparent border-b border-[#24368f]/50 focus:outline-none focus:ring-0 px-0.5"
              onClick={(e) => e.stopPropagation()}
            />
          ) : (
            <div className="group/title min-w-0 flex items-center gap-1">
              <span
                className="min-w-0 truncate text-sm font-semibold text-ink dark:text-onDark cursor-pointer hover:underline decoration-[#24368f]/50"
                onClick={startRename}
                title="Click to edit task name"
              >
                {workspaceListLabel(workspace)}
              </span>
              {onRename && (
                <button
                  type="button"
                  onClick={startRename}
                  className="opacity-0 group-hover/title:opacity-100 shrink-0 p-0.5 rounded hover:bg-warmBorder/50 transition-opacity"
                  title="Edit task name"
                >
                  <svg className="w-3 h-3 text-ink-muted" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                    <path strokeLinecap="round" strokeLinejoin="round" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                  </svg>
                </button>
              )}
            </div>
          )}
          <span className={`shrink-0 rounded-full border px-2 py-0.5 text-[11px] ${statusClass(workspace.status)}`}>
            {statusLabel(workspace.status)}
          </span>
        </div>
        <p className="mt-1 line-clamp-2 text-xs text-ink-muted">{workspace.goal}</p>
        <p className="mt-2 text-[11px] text-ink-muted">
          {progress.done}/{progress.total} todos · {workspace.run_ids.length} runs · {formatDate(workspace.updated_at)}
        </p>
      </button>
      <div className="flex shrink-0 flex-col justify-center border-l border-warmBorder/50 pr-2 pl-1 dark:border-warmBorder/15">
        <button
          type="button"
          disabled={deleting}
          title="Delete this task"
          onClick={onDelete}
          className="rounded-md px-2 py-1 text-[11px] font-medium text-danger hover:bg-danger/10 disabled:opacity-40 dark:text-danger"
        >
          {deleting ? "..." : "Delete"}
        </button>
      </div>
    </div>
  );
}

function OverviewPanel({
  ledger,
  onPatchGoal,
}: {
  ledger: WorkspaceLedger;
  onPatchGoal: (newGoal: string) => Promise<void>;
}) {
  const workspace = ledger.workspace;
  const progress = ledgerTodoProgress(ledger.todos);
  const latestRun = ledger.runs[0]?.run;
  const recommended = ledger.recommended_context_refs.length;
  const confirmed = ledger.confirmed_context_refs.length;
  const overviewResultRefs = useMemo(
    () => dedupeLedgerResultRefsMirror(ledger.result_refs),
    [ledger.result_refs],
  );
  const nextOverviewLines = useMemo(() => ledgerNextStepLines(ledger), [ledger]);

  const displayGoal = (workspace.user_input || workspace.goal || "").trim();
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(displayGoal);
  const [saving, setSaving] = useState(false);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (!editing) setDraft((workspace.user_input || workspace.goal || "").trim());
  }, [workspace.user_input, workspace.goal, editing]);

  const startEdit = () => {
    setDraft((workspace.user_input || workspace.goal || "").trim());
    setEditing(true);
    setTimeout(() => textareaRef.current?.focus(), 0);
  };

  const cancelEdit = () => setEditing(false);

  const saveEdit = async () => {
    const val = draft.trim();
    if (!val) return;
    setSaving(true);
    try {
      await onPatchGoal(val);
      setEditing(false);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="grid gap-4 lg:grid-cols-4">
      <section className={`${WS_CARD} lg:col-span-4`}>
        {editing ? (
          <div className="flex flex-col gap-2">
            <textarea
              ref={textareaRef}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              rows={4}
              className="w-full resize-y rounded-md border border-[#24368f]/50 bg-transparent px-3 py-2 text-sm leading-6 text-ink focus:outline-none focus:ring-2 focus:ring-[#24368f]/40 dark:text-onDark"
            />
            <div className="flex gap-2">
              <button
                type="button"
                disabled={saving || !draft.trim()}
                onClick={() => void saveEdit()}
                className="rounded-md bg-[#2436bd] px-3 py-1 text-xs font-medium text-white disabled:opacity-50"
              >
                {saving ? "Saving..." : "Save"}
              </button>
              <button
                type="button"
                onClick={cancelEdit}
                className="rounded-md border border-warmBorder px-3 py-1 text-xs text-ink-muted dark:border-night-border dark:text-onDark/60"
              >
                Cancel
              </button>
            </div>
          </div>
        ) : (
          <div className="group relative">
            <p className="max-w-3xl text-sm leading-6 text-ink-muted dark:text-onDark/70">
              {displayGoal || <span className="italic opacity-50">No task description yet</span>}
            </p>
            <button
              type="button"
              onClick={startEdit}
              className="mt-2 text-xs text-[#24368f] opacity-0 transition group-hover:opacity-100"
            >
              Edit
            </button>
          </div>
        )}
      </section>
      <MetricCard label="Pending References" value={String(recommended)} hint="Items waiting in suggested list" />
      <MetricCard label="Adopted Context" value={String(confirmed)} hint="Will be provided to the model" />
      <MetricCard label="Todos" value={`${progress.done}/${progress.total}`} hint="Completed / Total" />
      <MetricCard
        label="Latest Run"
        value={latestRun?.status ? ledgerRunStatusLabel(latestRun.status) : "—"}
        hint={ledgerLatestRunCaption(ledger)}
      />
      <section className={`${WS_CARD} lg:col-span-2`}>
        <h3 className="text-sm font-semibold text-ink dark:text-onDark">Next Steps</h3>
        <div className="mt-3 space-y-2 text-sm text-ink-muted">
          {nextOverviewLines.map((line, i) => (
            <p key={i}>{line}</p>
          ))}
        </div>
      </section>
      <section className={`${WS_CARD} lg:col-span-2`}>
        <h3 className="text-sm font-semibold text-ink dark:text-onDark">Results</h3>
        <div className="mt-3 space-y-2">
          {overviewResultRefs.length === 0 ? (
            <p className="text-sm text-ink-muted">No result references yet.</p>
          ) : (
            overviewResultRefs.slice(0, 4).map((result) => (
              <p key={result.id} className="truncate text-sm text-ink-muted">
                {ledgerResultPreviewLine(result)}
              </p>
            ))
          )}
        </div>
      </section>
    </div>
  );
}

function MetricCard({ label, value, hint }: { label: string; value: string; hint: string }) {
  return (
    <section className={WS_CARD}>
      <p className="text-xs font-medium text-ink-muted">{label}</p>
      <p className="mt-2 text-2xl font-bold text-ink dark:text-onDark">{value}</p>
      <p className="mt-1 text-xs text-ink-muted">{hint}</p>
    </section>
  );
}

function ContextPanel({
  ledger,
  busyRefId,
  onConfirm,
  onReject,
  onContextAdded,
  onOpenFiles,
  toast,
}: {
  ledger: WorkspaceLedger;
  busyRefId: string | null;
  onConfirm: (id: string) => void;
  onReject: (id: string) => void;
  onContextAdded: () => void;
  onOpenFiles: () => void;
  toast: (m: string, t?: "ok" | "err" | "info") => void;
}) {
  const rejected = ledger.workspace.context_refs.filter((ref) => ref.status === "rejected");
  return (
    <div className="space-y-4">
      <AddContextPanel
        workspaceId={ledger.workspace.id}
        lockedRootId={ledger.workspace.locked_root_id ?? undefined}
        onContextAdded={onContextAdded}
        onOpenFiles={onOpenFiles}
        onRootLocked={onContextAdded}
        toast={toast}
      />
      <div className="grid gap-4 xl:grid-cols-2">
        <ContextGroup
          title="Suggested"
          sectionHint="Candidates auto-matched from your task description (for example previous assistant replies or memory excerpts). Adopt only entries useful for the current task."
          emptyHint="No pending items. New suggestions may appear after creating or refreshing the workspace."
          refs={ledger.recommended_context_refs}
          busyRefId={busyRefId}
          onConfirm={onConfirm}
          onReject={onReject}
        />
        <ContextGroup
          title="Confirmed"
          sectionHint="Entries included in current context. Long-term memory files (MEMORY / USER / SOUL) sync here as Adopted whenever the workspace chat opens. If an entry is not applicable, choose Ignore on the card and it will not be auto-added again."
          emptyHint="No suggested items adopted yet. Click Adopt from the Suggested list."
          refs={ledger.confirmed_context_refs}
          busyRefId={busyRefId}
          onConfirm={onConfirm}
          onReject={onReject}
        />
        <ContextGroup
          title="Ignored"
          sectionHint="Entries marked as not needed are listed here for later review; you can still re-adopt them."
          emptyHint="No ignored entries."
          refs={rejected}
          busyRefId={busyRefId}
          onConfirm={onConfirm}
          onReject={onReject}
        />
      </div>
    </div>
  );
}

function AddContextPanel({
  workspaceId,
  lockedRootId,
  onContextAdded,
  onOpenFiles,
  onRootLocked,
  toast,
}: {
  workspaceId: string;
  lockedRootId?: string;
  onContextAdded: () => void;
  onOpenFiles: () => void;
  onRootLocked: () => void;
  toast: (m: string, t?: "ok" | "err" | "info") => void;
}) {
  const { roots, rootsLoad, refetchRoots } = useWorkspaceRoots();
  const [rootId, setRootId] = useState(lockedRootId ?? "workspace");
  const [manualPath, setManualPath] = useState("");
  const [customLabel, setCustomLabel] = useState("");
  const [customPath, setCustomPath] = useState("");
  const [showCustomRoot, setShowCustomRoot] = useState(false);
  const [showDirectoryPicker, setShowDirectoryPicker] = useState(false);
  const [showUnlockConfirm, setShowUnlockConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [rootBusy, setRootBusy] = useState(false);
  const [lockBusy, setLockBusy] = useState(false);
  const [deletingRootId, setDeletingRootId] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const browseRoots = useMemo<WorkspaceRootInfo[]>(() => {
    const available = roots.filter((root) => (root.source ?? "builtin") === "builtin" || root.available !== false);
    return available.length > 0 ? available : rootsLoad === "pending" ? [] : FALLBACK_BUILTIN_ROOTS;
  }, [roots, rootsLoad]);
  const selectedRoot = browseRoots.find((root) => root.id === rootId);
  const normalizedManualPath = manualPath.trim().replaceAll("\\", "/").replace(/^\/+/, "");
  const previewPath = selectedRoot?.path
    ? [selectedRoot.path.replace(/\/+$/, ""), normalizedManualPath].filter(Boolean).join("/")
    : "";

  useEffect(() => {
    if (lockedRootId) {
      setRootId(lockedRootId);
      return;
    }
    if (!browseRoots.length) return;
    if (browseRoots.some((root) => root.id === rootId)) return;
    setRootId(browseRoots[0]!.id);
  }, [browseRoots, rootId, lockedRootId]);

  const doLockRoot = async () => {
    setLockBusy(true);
    try {
      await lockWorkspaceRoot(workspaceId, rootId);
      onRootLocked();
      toast(`Asset root locked: ${selectedRoot?.label ?? rootId}`, "ok");
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
    } finally {
      setLockBusy(false);
    }
  };

  const doUnlockRoot = async () => {
    setLockBusy(true);
    try {
      await unlockWorkspaceRoot(workspaceId);
      setShowUnlockConfirm(false);
      onRootLocked();
      toast("Asset root unlocked", "ok");
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
    } finally {
      setLockBusy(false);
    }
  };

  const addManualPath = async () => {
    const path = manualPath.trim();
    if (!path) {
      toast("Please enter a relative path to add to context", "info");
      return;
    }
    setBusy(true);
    try {
      await addWorkspaceFileContext(workspaceId, { root: rootId, paths: [path], status: "confirmed" });
      setManualPath("");
      onContextAdded();
      toast("Context added", "ok");
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
    } finally {
      setBusy(false);
    }
  };

  const uploadFiles = async (files: FileList | null) => {
    const selected = Array.from(files ?? []);
    if (selected.length === 0) return;
    setBusy(true);
    try {
      await uploadWorkspaceContextFiles(workspaceId, selected, "confirmed");
      if (fileInputRef.current) fileInputRef.current.value = "";
      onContextAdded();
      toast(`Uploaded and added ${selected.length} file(s)`, "ok");
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
    } finally {
      setBusy(false);
    }
  };

  const addCustomRoot = async () => {
    const path = customPath.trim();
    if (!path) {
      toast("Please enter the local absolute path of the asset root", "info");
      return;
    }
    setRootBusy(true);
    try {
      const root = await createWorkspaceRoot({
        label: customLabel.trim() || undefined,
        path,
      });
      setRootId(root.id);
      setCustomLabel("");
      setCustomPath("");
      setShowCustomRoot(false);
      refetchRoots();
      toast("Asset root added", "ok");
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
    } finally {
      setRootBusy(false);
    }
  };

  const removeCustomRoot = async (id: string) => {
    setDeletingRootId(id);
    try {
      await deleteWorkspaceRoot(id);
      if (rootId === id) setRootId("workspace");
      refetchRoots();
      toast("Asset root removed", "ok");
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
    } finally {
      setDeletingRootId(null);
    }
  };

  return (
    <section className="rounded-lg border border-[#24368f]/20 bg-[rgba(255,250,246,0.26)] p-4 dark:bg-night-soft">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h3 className="text-sm font-semibold text-ink dark:text-onDark">Add Context</h3>
          <p className="mt-1 text-xs leading-5 text-ink-muted">
            You can upload files, or provide a file/folder path under the selected asset root. Folders are added as directory references and are not auto-expanded in v1.
          </p>
        </div>
        <button
          type="button"
          className="rounded-lg border border-[#24368f]/30 bg-[rgba(255,250,246,0.34)] px-3 py-2 text-sm font-semibold text-[#24368f] disabled:opacity-50 panel-night"
          disabled={busy}
          onClick={() => fileInputRef.current?.click()}
        >
          Upload Files
        </button>
      </div>
      <input
        ref={fileInputRef}
        type="file"
        multiple
        className="hidden"
        onChange={(event) => void uploadFiles(event.currentTarget.files)}
      />
      <div
        className={`mt-4 rounded-lg border px-3 py-2 text-xs leading-5 ${
          lockedRootId
            ? "border-[#24368f]/40 bg-[#2436bd]/5 dark:bg-[#2436bd]/10"
            : "border-warmBorder bg-[rgba(255,251,246,0.76)] dark:bg-night-soft"
        }`}
      >
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0 flex-1 text-ink-muted">
            <p>
              Relative paths are resolved from the selected asset root:
              <span className="ml-1 font-semibold text-ink dark:text-onDark">
                {selectedRoot?.label ?? rootId}
              </span>
              {lockedRootId && (
                <span className="ml-2 inline-flex items-center rounded-full bg-[#2436bd]/20 px-2 py-0.5 text-[11px] font-semibold text-[#24368f]">
                  Locked
                </span>
              )}
            </p>
            {selectedRoot?.path ? (
              <p className="mt-1">
                Current root path:
                <code className="ml-1 break-all text-ink dark:text-onDark">{selectedRoot.path}</code>
              </p>
            ) : (
              <p className="mt-1">Current root path is still loading. If the roots API fails, refresh it from the Files page.</p>
            )}
          </div>
          {lockedRootId ? (
            <button
              type="button"
              className="shrink-0 rounded-lg border border-[#24368f]/30 bg-[rgba(255,250,246,0.34)] px-2.5 py-1 text-xs font-semibold text-[#24368f] disabled:opacity-50 panel-night"
              disabled={lockBusy}
              onClick={() => setShowUnlockConfirm(true)}
            >
              Unlock
            </button>
          ) : (
            <button
              type="button"
              className="shrink-0 rounded-lg border border-warmBorder bg-[rgba(255,251,246,0.76)] px-2.5 py-1 text-xs font-semibold text-ink-muted hover:border-[#24368f]/40 hover:text-[#24368f] disabled:opacity-50 panel-night"
              disabled={lockBusy}
              onClick={() => void doLockRoot()}
            >
              {lockBusy ? "Processing..." : "Lock"}
            </button>
          )}
        </div>
      </div>
      <div className="mt-4 grid gap-3 lg:grid-cols-[220px_minmax(0,1fr)_auto]">
        {/* 外层不用 label：内含删除按钮会与 <label> 默认激活行为冲突 */}
        <div className="block">
          <span className="text-xs font-medium text-ink-muted">Asset root</span>
          <div
            className={`mt-1 flex max-h-48 flex-col gap-1 overflow-y-auto rounded-lg border border-warmBorder bg-[rgba(255,251,246,0.76)] px-2 py-1.5 dark:bg-night-soft ${
              lockedRootId ? "pointer-events-none opacity-60" : ""
            }`}
          >
            {browseRoots.length === 0 ? (
              <span className="px-2 py-1.5 text-sm text-ink-muted">Loading...</span>
            ) : (
              browseRoots.map((root) => {
                const isCustom = (root.source ?? "builtin") === "custom";
                const isSelected = root.id === rootId;
                const isDeleting = deletingRootId === root.id;
                return (
                  <div
                    key={root.id}
                    className={`flex items-center gap-1 rounded-md px-2 py-1.5 text-sm transition-colors ${
                      isSelected
                        ? "bg-[rgba(255,250,246,0.30)] font-medium text-[#24368f] dark:bg-night"
                        : "cursor-pointer text-ink hover:bg-[rgba(255,250,246,0.30)] dark:text-onDark dark:hover:bg-night-soft"
                    } ${isDeleting ? "opacity-50" : ""}`}
                    onClick={() => !isDeleting && setRootId(root.id)}
                  >
                    <span className="min-w-0 flex-1 truncate">
                      {root.label}
                      {isCustom && <span className="ml-1 text-[11px] text-ink-muted">({root.id})</span>}
                    </span>
                    {isCustom ? (
                      <button
                        type="button"
                        className="shrink-0 rounded p-0.5 text-ink-muted opacity-0 transition-opacity hover:bg-red-100 hover:text-red-600 group-hover:opacity-100 [&:hover]:opacity-100"
                        style={{ opacity: isSelected || isCustom ? 1 : 0 }}
                        disabled={isDeleting}
                        onClick={(e) => {
                          e.stopPropagation();
                          void removeCustomRoot(root.id);
                        }}
                        title={`Delete "${root.label}"`}
                      >
                        {isDeleting ? "…" : "✕"}
                      </button>
                    ) : null}
                  </div>
                );
              })
            )}
          </div>
        </div>
        <label className="block">
          <span className="text-xs font-medium text-ink-muted">Relative file/folder path</span>
          <input
            value={manualPath}
            onChange={(event) => setManualPath(event.target.value)}
            placeholder="docs/brief.md or customer-files/"
            className="mt-1 w-full rounded-lg border border-warmBorder bg-[rgba(255,251,246,0.76)] px-3 py-2 text-sm text-ink outline-none focus:border-[#24368f] dark:bg-night-soft dark:text-onDark"
          />
          <span className="mt-1 block text-[11px] text-ink-muted">
            Example: <code>docs/brief.md</code> or <code>customer-files/</code>
          </span>
          <span className="mt-1 block text-[11px] text-ink-muted">
            Will be added:
            <code className="break-all text-ink dark:text-onDark">
              {previewPath || "Select an asset root and enter a relative path to preview the full location"}
            </code>
          </span>
        </label>
        <button
          type="button"
          className="self-end rounded-lg bg-[#2436bd] px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
          disabled={busy || !manualPath.trim()}
          onClick={() => void addManualPath()}
        >
          Add to Context
        </button>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-[#24368f]/10 pt-3">
        <span className="text-xs text-ink-muted">Not sure how to fill the path?</span>
        <button
          type="button"
          className="rounded-lg border border-[#24368f]/30 bg-[rgba(255,250,246,0.34)] px-3 py-1.5 text-xs font-semibold text-[#24368f] panel-night"
          onClick={onOpenFiles}
        >
          Pick file/folder from Files page
        </button>
        <button
          type="button"
          className="rounded-lg border border-warmBorder bg-[rgba(255,251,246,0.76)] px-3 py-1.5 text-xs font-semibold text-ink-muted hover:border-[#24368f]/40 hover:text-[#24368f] panel-night"
          onClick={() => setShowCustomRoot((value) => !value)}
        >
          Add custom asset root
        </button>
      </div>
      {showCustomRoot ? (
        <div className="mt-3 rounded-lg border border-warmBorder bg-[rgba(255,251,246,0.76)] p-3 panel-night">
          <p className="text-xs leading-5 text-ink-muted">
            This defines an "asset root". Relative paths, file browsing, and context insertion will all resolve from this directory.
          </p>
          <div className="mt-3 grid gap-3 md:grid-cols-[220px_minmax(0,1fr)_auto]">
            <label className="block">
              <span className="text-xs font-medium text-ink-muted">Display name</span>
              <input
                value={customLabel}
                onChange={(event) => setCustomLabel(event.target.value)}
                placeholder="Client materials / Current project"
                className="mt-1 w-full rounded-lg border border-warmBorder bg-[rgba(255,251,246,0.76)] px-3 py-2 text-sm text-ink outline-none focus:border-[#24368f] dark:bg-night-soft dark:text-onDark"
              />
            </label>
            <label className="block">
              <span className="text-xs font-medium text-ink-muted">Local absolute directory path</span>
              <div className="mt-1 flex gap-2">
                <input
                  value={customPath}
                  onChange={(event) => setCustomPath(event.target.value)}
                  placeholder="/Users/me/Documents/customer-files"
                  className="min-w-0 flex-1 rounded-lg border border-warmBorder bg-[rgba(255,251,246,0.76)] px-3 py-2 text-sm text-ink outline-none focus:border-[#24368f] dark:bg-night-soft dark:text-onDark"
                />
                <button
                  type="button"
                  className="shrink-0 rounded-lg border border-[#24368f]/30 bg-[rgba(255,250,246,0.34)] px-3 py-2 text-sm font-semibold text-[#24368f] dark:bg-night-soft"
                  onClick={() => setShowDirectoryPicker(true)}
                >
                  Browse
                </button>
              </div>
            </label>
            <button
              type="button"
              className="self-end rounded-lg bg-[#2436bd] px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
              disabled={rootBusy || !customPath.trim()}
              onClick={() => void addCustomRoot()}
            >
              {rootBusy ? "Adding..." : "Add Directory"}
            </button>
          </div>
        </div>
      ) : null}
      {showDirectoryPicker ? (
        <DirectoryPickerDialog
          roots={browseRoots}
          onCancel={() => setShowDirectoryPicker(false)}
          onSelect={(payload) => {
            setCustomPath(payload.absPath);
            if (!customLabel.trim()) setCustomLabel(payload.label);
            setShowDirectoryPicker(false);
          }}
        />
      ) : null}
      {showUnlockConfirm ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 dark:bg-black/60">
          <div className="w-80 rounded-xl border border-warmBorder bg-[rgba(255,251,246,0.76)] p-5 shadow-xl panel-night dark:border-goldNight-muted/35">
            <h3 className="text-sm font-semibold text-ink dark:text-onDark">Confirm unlock asset root</h3>
            <p className="mt-2 text-xs leading-5 text-ink-muted">
              After unlocking, you can switch the asset root. This action can be reverted.
            </p>
            <div className="mt-4 flex justify-end gap-2">
              <button
                type="button"
                className="rounded-lg border border-warmBorder bg-[rgba(255,251,246,0.76)] px-3 py-1.5 text-sm font-semibold text-ink-muted hover:border-[#24368f]/40 dark:bg-night-soft"
                onClick={() => setShowUnlockConfirm(false)}
              >
                Cancel
              </button>
              <button
                type="button"
                className="rounded-lg bg-[#2436bd] px-3 py-1.5 text-sm font-semibold text-white disabled:opacity-50"
                disabled={lockBusy}
                onClick={() => void doUnlockRoot()}
              >
                {lockBusy ? "Processing..." : "Confirm Unlock"}
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </section>
  );
}

function DirectoryPickerDialog({
  roots,
  onCancel,
  onSelect,
}: {
  roots: WorkspaceRootInfo[];
  onCancel: () => void;
  onSelect: (payload: { absPath: string; label: string }) => void;
}) {
  const initialRoot = roots.find((root) => root.id === "home")?.id ?? roots[0]?.id ?? "workspace";
  const [rootId, setRootId] = useState(initialRoot);
  const [relPath, setRelPath] = useState("");
  const [entries, setEntries] = useState<WorkspaceEntry[]>([]);
  const [rootAbsById, setRootAbsById] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const selectedRoot = roots.find((root) => root.id === rootId);
  const rootAbs = rootAbsById[rootId] ?? selectedRoot?.path ?? "";
  const currentAbs = rootAbs ? [rootAbs.replace(/\/+$/, ""), relPath].filter(Boolean).join("/") : "";
  const folders = entries.filter((entry) => entry.type === "dir");
  const crumbs = relPath ? relPath.split("/").filter(Boolean) : [];

  const loadList = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchWorkspaceList(relPath, rootId);
      setEntries(res.entries);
      if (res.root_abs) {
        setRootAbsById((prev) => (prev[rootId] === res.root_abs ? prev : { ...prev, [rootId]: res.root_abs! }));
      }
    } catch (e) {
      setEntries([]);
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, [relPath, rootId]);

  useEffect(() => {
    void loadList();
  }, [loadList]);

  const parentPath = () => {
    const parts = relPath.split("/").filter(Boolean);
    parts.pop();
    return parts.join("/");
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 p-4">
      <section className="flex max-h-[82vh] w-full max-w-3xl flex-col rounded-2xl border border-warmBorder bg-[rgba(255,251,246,0.76)] p-4 shadow-xl panel-night">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <h3 className="text-base font-semibold text-ink dark:text-onDark">Select Asset Directory</h3>
            <p className="mt-1 text-xs text-ink-muted">Browse from allowed roots and choose a folder as the new asset root.</p>
          </div>
          <button type="button" className="text-sm font-semibold text-ink-muted hover:text-ink" onClick={onCancel}>
            Close
          </button>
        </div>

        <div className="mt-4 grid gap-3 sm:grid-cols-[220px_minmax(0,1fr)]">
          <label className="block">
            <span className="text-xs font-medium text-ink-muted">Start location</span>
            <select
              value={rootId}
              onChange={(event) => {
                setRootId(event.target.value);
                setRelPath("");
              }}
              className="mt-1 w-full rounded-lg border border-warmBorder bg-[rgba(255,251,246,0.76)] px-3 py-2 text-sm text-ink outline-none focus:border-[#24368f] dark:bg-night-soft dark:text-onDark"
            >
              {roots.map((root) => (
                <option key={root.id} value={root.id}>
                  {root.label} ({root.id})
                </option>
              ))}
            </select>
          </label>
          <div className="rounded-lg border border-warmBorder bg-[rgba(255,250,246,0.26)] px-3 py-2 text-xs leading-5 text-ink-muted dark:bg-night-soft">
            Current directory:
            <code className="ml-1 break-all text-ink dark:text-onDark">{currentAbs || "/"}</code>
          </div>
        </div>

        <nav className="mt-3 flex flex-wrap items-center gap-1 text-sm">
          <button type="button" className="font-medium text-[#24368f] hover:underline" onClick={() => setRelPath("")}>
            Root
          </button>
          {crumbs.map((crumb, index) => {
            const path = crumbs.slice(0, index + 1).join("/");
            return (
              <span key={path} className="flex items-center gap-1">
                <span className="text-ink-muted">/</span>
                <button type="button" className="text-[#24368f] hover:underline" onClick={() => setRelPath(path)}>
                  {crumb}
                </button>
              </span>
            );
          })}
        </nav>

        <div className="mt-3 min-h-0 flex-1 overflow-y-auto rounded-xl border border-warmBorder bg-[rgba(255,251,246,0.76)] dark:bg-night-soft">
          {loading ? (
            <p className="px-4 py-8 text-center text-sm text-ink-muted">Loading directories...</p>
          ) : error ? (
            <p className="px-4 py-8 text-center text-sm text-danger">{error}</p>
          ) : (
            <div className="divide-y divide-warmBorder/70">
              {relPath ? (
                <button
                  type="button"
                  className="block w-full px-4 py-3 text-left text-sm font-medium text-[#24368f] hover:bg-[rgba(255,250,246,0.30)] dark:hover:bg-night-soft"
                  onClick={() => setRelPath(parentPath())}
                >
                  ↑ Parent directory
                </button>
              ) : null}
              {folders.length === 0 ? (
                <p className="px-4 py-8 text-center text-sm text-ink-muted">No folders available in the current directory.</p>
              ) : (
                folders.map((folder) => {
                  const nextPath = relPath ? `${relPath}/${folder.name}` : folder.name;
                  return (
                    <button
                      key={folder.name}
                      type="button"
                      className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left text-sm hover:bg-[rgba(255,250,246,0.30)] dark:hover:bg-night-soft"
                      onClick={() => setRelPath(nextPath)}
                    >
                      <span className="min-w-0 truncate font-medium text-ink dark:text-onDark">📁 {folder.name}</span>
                      <span className="text-xs text-ink-muted">Open</span>
                    </button>
                  );
                })
              )}
            </div>
          )}
        </div>

        <div className="mt-4 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-xs text-ink-muted">This selects the currently browsed directory, not a specific file in the list.</p>
          <div className="flex gap-2">
            <button type="button" className="rounded-lg border border-warmBorder px-4 py-2 text-sm font-semibold text-ink-muted" onClick={onCancel}>
              Cancel
            </button>
            <button
              type="button"
              className="rounded-lg bg-[#2436bd] px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
              disabled={!currentAbs}
              onClick={() =>
                onSelect({
                  absPath: currentAbs,
                  label: crumbs[crumbs.length - 1] ?? selectedRoot?.label ?? "Asset Directory",
                })
              }
            >
              Select Current Directory
            </button>
          </div>
        </div>
      </section>
    </div>
  );
}

function ContextGroup({
  title,
  sectionHint,
  emptyHint,
  refs,
  busyRefId,
  onConfirm,
  onReject,
}: {
  title: string;
  sectionHint?: string;
  emptyHint?: string;
  refs: TaskWorkspaceContextRef[];
  busyRefId: string | null;
  onConfirm: (id: string) => void;
  onReject: (id: string) => void;
}) {
  const empty = emptyHint ?? "None.";
  return (
    <section className={WS_CARD}>
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-sm font-semibold text-ink dark:text-onDark">{title}</h3>
        <span className="shrink-0 rounded-full bg-[rgba(255,250,246,0.26)] px-2 py-0.5 text-xs tabular-nums text-ink-muted dark:bg-night-soft dark:text-onDark/60">{refs.length}</span>
      </div>
      {sectionHint ? (
        <p className="mt-2 text-xs leading-relaxed text-ink-muted">{sectionHint}</p>
      ) : null}
      <div className="mt-3 space-y-3">
        {refs.length === 0 ? (
          <p className="text-sm text-ink-muted">{empty}</p>
        ) : (
          refs.map((ref) => {
            const meta = contextMeta(ref);
            const entryLabel = contextEntryLabel(meta.entry_type);
            const storageRoot = typeof meta.storage_root === "string" ? meta.storage_root : "";
            const relPath = typeof meta.rel_path === "string" ? meta.rel_path : "";
            const snippetRaw = typeof meta.snippet === "string" ? meta.snippet.trim() : "";
            const descRaw = (ref.description || "").trim();
            const bodySource = snippetRaw || descRaw;
            const bodyNorm = collapseContextWhitespace(bodySource);
            const preview = contextDescriptionPreview(bodySource, 200);
            const showExpand =
              bodyNorm.length > 160 || (descRaw.includes("\n") && descRaw.replace(/\n/g, "").length > 80);
            const displayTitle = localizeContextTitle(ref.kind, ref.title);
            return (
              <article
                key={ref.id}
                className="rounded-xl border border-warmBorder/80 bg-[rgba(255,250,246,0.26)] p-3.5 dark:bg-night-soft"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-full bg-[rgba(255,250,246,0.34)] px-2 py-0.5 text-[11px] font-semibold text-ink shadow-sm panel-night dark:text-onDark">
                    {contextKindLabel(ref.kind)}
                  </span>
                  {entryLabel ? (
                    <span className="rounded-full bg-[rgba(255,250,246,0.30)] px-2 py-0.5 text-[11px] font-medium text-ink-muted panel-night">
                      {entryLabel}
                    </span>
                  ) : null}
                  {storageRoot ? (
                    <span className="rounded-full bg-[rgba(255,250,246,0.30)] px-2 py-0.5 text-[11px] font-medium text-ink-muted panel-night">
                      {storageRoot}
                    </span>
                  ) : null}
                  <span className={`rounded-full border px-2 py-0.5 text-[11px] font-medium ${contextRefStatusChipClass(ref.status)}`}>
                    {contextRefStatusLabel(ref.status)}
                  </span>
                </div>
                <p className="mt-2.5 text-sm font-semibold leading-snug text-ink dark:text-onDark">{displayTitle}</p>
                <p className="mt-1 text-xs leading-relaxed text-ink-muted">{contextCardHint(ref.kind)}</p>
                {relPath ? (
                  <p className="mt-2 break-all font-mono text-[11px] text-ink-muted">{relPath}</p>
                ) : null}
                {preview ? (
                  <p className="mt-2 line-clamp-2 text-xs leading-relaxed text-ink dark:text-onDark/90">{preview}</p>
                ) : null}
                {showExpand && bodySource ? (
                  <details className="group mt-2 rounded-lg border border-warmBorder/60 bg-[rgba(255,250,246,0.34)] panel-night">
                    <summary className="cursor-pointer select-none px-2 py-1.5 text-[11px] font-medium text-[#24368f] hover:underline group-open:no-underline">
                      View full excerpt
                    </summary>
                    <div className="max-h-48 overflow-y-auto whitespace-pre-wrap break-words px-2 pb-2 font-mono text-[11px] leading-relaxed text-ink-muted">
                      {descRaw || snippetRaw || bodySource}
                    </div>
                  </details>
                ) : null}
                <details className="mt-2">
                  <summary className="cursor-pointer list-none text-[11px] text-ink-muted marker:content-none [&::-webkit-details-marker]:hidden">
                    <span className="border-b border-dotted border-ink-muted/40 hover:text-ink">Technical IDs (optional)</span>
                  </summary>
                  <p className="mt-1.5 break-all font-mono text-[10px] text-ink-muted/80">{ref.ref_id}</p>
                  <p className="mt-0.5 font-mono text-[10px] text-ink-muted/80 opacity-70">Entry ID: {ref.id}</p>
                </details>
                <div className="mt-3 flex flex-wrap gap-2">
                  <button
                    type="button"
                    disabled={busyRefId === ref.id || ref.status === "confirmed"}
                    onClick={() => onConfirm(ref.id)}
                    className="rounded-lg border border-success/35 bg-success/5 px-3 py-1.5 text-xs font-semibold text-success hover:bg-success/10 disabled:opacity-40"
                  >
                    Adopt
                  </button>
                  <button
                    type="button"
                    disabled={busyRefId === ref.id || ref.status === "rejected"}
                    onClick={() => onReject(ref.id)}
                    className="rounded-lg border border-warmBorder px-3 py-1.5 text-xs font-semibold text-ink-muted hover:border-danger/30 hover:text-danger disabled:opacity-40"
                  >
                    Ignore
                  </button>
                </div>
              </article>
            );
          })
        )}
      </div>
    </section>
  );
}

function PlanPanel({
  workspace,
  onToggleTodo,
  onDeleteTodo,
  onStartEditTodo,
  onSaveEditTodo,
  onCancelEditTodo,
  busyTodoId,
  editingTodoId,
  editTitle,
  setEditTitle,
  generatingPlan,
  onGeneratePlan,
  onRefresh,
  toast,
  variant = "page",
  activeStepId,
  onFocusPlanStep,
}: {
  workspace: TaskWorkspaceRecord;
  onToggleTodo: (todo: TaskWorkspaceTodo) => void;
  onDeleteTodo: (todoId: string) => void;
  onStartEditTodo: (todo: TaskWorkspaceTodo) => void;
  onSaveEditTodo: (todo: TaskWorkspaceTodo) => void;
  onCancelEditTodo: () => void;
  busyTodoId: string | null;
  editingTodoId: string | null;
  editTitle: string;
  setEditTitle: (v: string) => void;
  generatingPlan: boolean;
  onGeneratePlan: () => void;
  onRefresh: () => Promise<void>;
  toast: (m: string, t?: "ok" | "err" | "info") => void;
  variant?: "page" | "canvasLayer";
  activeStepId?: string;
  onFocusPlanStep?: (step: { id: string; title: string }) => void;
}) {
  const [expandedStepIds, setExpandedStepIds] = useState<Set<string>>(new Set());
  const [editingStepId, setEditingStepId] = useState<string | null>(null);
  const [editValues, setEditValues] = useState<Record<string, string>>({});
  const [savingStepId, setSavingStepId] = useState<string | null>(null);
  const [runningStepId, setRunningStepId] = useState<string | null>(null);
  const [expandedTodoIds, setExpandedTodoIds] = useState<Set<string>>(new Set());
  const [addingSubFor, setAddingSubFor] = useState<string | null>(null);
  const [newSubText, setNewSubText] = useState("");
  const [newChecklistLine, setNewChecklistLine] = useState<Record<string, string>>({});
  const [patchingChecklistStepId, setPatchingChecklistStepId] = useState<string | null>(null);
  const [clearingRunStepId, setClearingRunStepId] = useState<string | null>(null);
  const [linkingTodoId, setLinkingTodoId] = useState<string | null>(null);
  const [draftLinkIds, setDraftLinkIds] = useState<Set<string>>(() => new Set());
  const [deletingStepId, setDeletingStepId] = useState<string | null>(null);
  const [newManualStepName, setNewManualStepName] = useState("");
  const [appendingStep, setAppendingStep] = useState(false);
  const [runningWholePlan, setRunningWholePlan] = useState(false);
  const [confirmingPlan, setConfirmingPlan] = useState(false);

  const steps = planSteps(workspace);
  const planStatus = String(workspace.execution_plan?.status ?? "draft");
  const planConfirmed = planStatus === "confirmed";
  const workflowRunId = String((workspace.metadata as Record<string, unknown> | undefined)?.workflow_run_id ?? "");

  const stepIdsKey = useMemo(() => {
    const raw = workspace.execution_plan?.steps;
    if (!Array.isArray(raw)) return "";
    return raw.map((s, i) => (isRecord(s) ? String(s.id ?? i) : `${i}`)).join(",");
  }, [workspace.execution_plan]);

  useEffect(() => {
    setExpandedStepIds(new Set());
    setExpandedTodoIds(new Set());
    setLinkingTodoId(null);
    setDraftLinkIds(new Set());
  }, [workspace.id]);

  useEffect(() => {
    if (!stepIdsKey) return;
    const first = stepIdsKey.split(",")[0];
    if (!first) return;
    setExpandedStepIds((prev) => (prev.size === 0 ? new Set([first]) : prev));
  }, [workspace.id, stepIdsKey]);

  const todosByStep = useMemo(() => {
    const map = new Map<string, TaskWorkspaceTodo[]>();
    for (const todo of workspace.todos) {
      const sid = String((todo.metadata as Record<string, unknown>)?.step_id ?? "__none__");
      if (!map.has(sid)) map.set(sid, []);
      map.get(sid)!.push(todo);
    }
    return map;
  }, [workspace.todos]);

  const toggleStep = (stepId: string) =>
    setExpandedStepIds((prev) => {
      const next = new Set(prev);
      if (next.has(stepId)) { next.delete(stepId); if (editingStepId === stepId) setEditingStepId(null); }
      else next.add(stepId);
      return next;
    });

  const startEdit = (step: Record<string, unknown>) => {
    const id = String(step.id ?? "");
    setEditingStepId(id);
    setEditValues({ name: String(step.name ?? ""), expected_output: String(step.expected_output ?? ""), description: String(step.description ?? "") });
  };

  const handleSaveStep = async (stepId: string) => {
    setSavingStepId(stepId);
    try { await updatePlanStep(workspace.id, stepId, editValues); await onRefresh(); setEditingStepId(null); toast("Step saved", "ok"); }
    catch (e) { toast(e instanceof Error ? e.message : String(e), "err"); }
    finally { setSavingStepId(null); }
  };

  const handleConfirmPlan = async () => {
    setConfirmingPlan(true);
    try {
      await confirmWorkspacePlan(workspace.id);
      await onRefresh();
      toast("Plan confirmed. You can start execution now.", "ok");
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
    } finally {
      setConfirmingPlan(false);
    }
  };

  const handleRunStep = async (stepId: string) => {
    if (!planConfirmed) {
      toast("Please confirm the plan before executing a step.", "info");
      return;
    }
    setRunningStepId(stepId);
    try {
      await runPlanStep(workspace.id, stepId);
      await onRefresh();
      toast("Step execution completed", "ok");
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
    } finally {
      setRunningStepId(null);
    }
  };

  const handleClearRunResult = async (stepId: string) => {
    setClearingRunStepId(stepId);
    try {
      await updatePlanStep(workspace.id, stepId, { last_run_output: "" });
      await onRefresh();
      toast("Execution output cleared", "ok");
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
    } finally {
      setClearingRunStepId(null);
    }
  };

  const patchStepChecklist = async (stepId: string, checklist: PlanChecklistItem[]) => {
    setPatchingChecklistStepId(stepId);
    try {
      await updatePlanStep(workspace.id, stepId, {
        checklist: checklist.map((c) => ({ id: c.id, title: c.title, done: c.done })),
      });
      await onRefresh();
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
    } finally {
      setPatchingChecklistStepId(null);
    }
  };

  const handleAddSubItem = async (todo: TaskWorkspaceTodo) => {
    if (!newSubText.trim()) return;
    const existing = (((todo.metadata as Record<string, unknown>)?.sub_items ?? []) as Array<{ id: string; title: string; done: boolean }>);
    const newSub = { id: `sub_${Date.now()}`, title: newSubText.trim(), done: false };
    try { await updateWorkspaceTodo(workspace.id, todo.id, { metadata: { ...todo.metadata as Record<string, unknown>, sub_items: [...existing, newSub] } }); await onRefresh(); setNewSubText(""); setAddingSubFor(null); }
    catch (e) { toast(e instanceof Error ? e.message : String(e), "err"); }
  };

  const handleToggleSubItem = async (todo: TaskWorkspaceTodo, subId: string) => {
    const existing = (((todo.metadata as Record<string, unknown>)?.sub_items ?? []) as Array<{ id: string; title: string; done: boolean }>);
    const updated = existing.map((s) => s.id === subId ? { ...s, done: !s.done } : s);
    try { await updateWorkspaceTodo(workspace.id, todo.id, { metadata: { ...todo.metadata as Record<string, unknown>, sub_items: updated } }); await onRefresh(); }
    catch (e) { toast(e instanceof Error ? e.message : String(e), "err"); }
  };

  const openLinkEditor = (todo: TaskWorkspaceTodo, step: Record<string, unknown> | undefined) => {
    const all = step ? stepChecklist(step) : [];
    const raw = (todo.metadata as Record<string, unknown>)?.linked_checklist_ids;
    let ids: string[];
    if (!Array.isArray(raw)) ids = all.map((c) => c.id);
    else if (raw.length === 0) ids = [];
    else ids = raw.map(String);
    setDraftLinkIds(new Set(ids));
    setLinkingTodoId(todo.id);
    setExpandedTodoIds((p) => new Set(p).add(todo.id));
  };

  const saveTodoLinks = async (todo: TaskWorkspaceTodo) => {
    try {
      await updateWorkspaceTodo(workspace.id, todo.id, {
        metadata: { ...(todo.metadata as Record<string, unknown>), linked_checklist_ids: Array.from(draftLinkIds) },
      });
      await onRefresh();
      setLinkingTodoId(null);
      toast("Linked checklist items updated", "ok");
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
    }
  };

  const partitionedSteps = useMemo(() => {
    const todoBucket: Record<string, unknown>[] = [];
    const finishBucket: Record<string, unknown>[] = [];
    for (const step of steps) {
      const idx = Math.max(0, steps.indexOf(step));
      const stepId = String(step.id ?? idx);
      const linked = primaryTodoForPlanStep(stepId, todosByStep);
      const list = todoDoneStatus(linked?.status) ? finishBucket : todoBucket;
      list.push(step);
    }
    return { todoBucket, finishBucket };
  }, [steps, todosByStep]);

  const otherTodos = useMemo(() => workspaceTodosWithoutPlanStep(workspace), [workspace]);

  const handleDeletePlanStep = async (stepId: string) => {
    const ok = typeof window !== "undefined" ? window.confirm("Delete this plan step? Linked plan todos will be removed as well.") : true;
    if (!ok) return;
    setDeletingStepId(stepId);
    try {
      await deletePlanStep(workspace.id, stepId);
      await onRefresh();
      toast("Step deleted", "ok");
      setExpandedStepIds((prev) => {
        const next = new Set(prev);
        next.delete(stepId);
        return next;
      });
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
    } finally {
      setDeletingStepId(null);
    }
  };

  const handleAppendManualStep = async () => {
    const name = newManualStepName.trim();
    if (!name) return;
    setAppendingStep(true);
    try {
      await appendPlanStep(workspace.id, { name, expected_output: name });
      await onRefresh();
      setNewManualStepName("");
      toast("Step added", "ok");
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
    } finally {
      setAppendingStep(false);
    }
  };

  const handleRunWholePlan = async () => {
    if (steps.length === 0) return;
    if (!planConfirmed) {
      toast("Please confirm the plan before running all steps.", "info");
      return;
    }
    const orderedStepIds = steps.map((s, i) => String(s.id ?? i));
    setRunningWholePlan(true);
    try {
      let ran = 0;
      let ws: TaskWorkspaceRecord = workspace;
      for (const stepId of orderedStepIds) {
        const map = buildTodosByStepMap(ws);
        const primary = primaryTodoForPlanStep(stepId, map);
        if (primary && todoDoneStatus(primary.status)) {
          setRunningStepId(null);
          continue;
        }
        setRunningStepId(stepId);
        ws = await runPlanStep(workspace.id, stepId);
        await onRefresh();
        ran++;
      }
      toast(
        ran === 0 ? "No pending steps to execute (all current steps are marked done)." : `Executed ${ran} step(s) in plan order.`,
        "ok",
      );
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
    } finally {
      setRunningStepId(null);
      setRunningWholePlan(false);
    }
  };

	  const renderPlanStepCard = (step: Record<string, unknown>, bucket: "todo" | "finish") => {
    const index = steps.indexOf(step);
    const stepId = String(step.id ?? index);
    const inTodoBucket = bucket === "todo";
    const expanded = expandedStepIds.has(stepId);
    const editing = editingStepId === stepId;
    const linkedTodos = todosByStep.get(stepId) ?? [];
    const primaryTodo = primaryTodoForPlanStep(stepId, todosByStep);
    const checklist = stepChecklist(step);
    const chkClosedCount = checklist.filter((c) => c.done).length;
    const chkUndoneRows = checklist.filter((c) => !c.done);
    const chkDoneRows = checklist.filter((c) => c.done);
    const workflowStatus = String(step.workflow_status ?? "");
    const workflowError = String(step.last_run_error ?? "").trim();
    const teachingNote = String(step.teaching_note ?? "").trim();

    const runTrim = String(step.last_run_output ?? "").trim();
    const preview =
      !inTodoBucket && runTrim
        ? runTrim
        : [step.last_run_output, step.expected_output, step.description]
            .map((x) => String(x ?? "").trim())
            .find((s) => s.length > 0) ?? "";
    const stepTodoDone = primaryTodo ? todoDoneStatus(primaryTodo.status) : false;
    const canOneClickRun = inTodoBucket && !stepTodoDone;
    const stepTitle = String(step.name ?? step.id ?? "Step");
    const isActiveStep = activeStepId === stepId;
    const focusPlanStep = () => onFocusPlanStep?.({ id: stepId, title: stepTitle });
    return (
      <article
        key={stepId}
        className={`overflow-hidden rounded-lg border bg-[rgba(255,250,246,0.26)] transition dark:bg-night-soft ${
          isActiveStep ? "border-[#24368f]/55 ring-2 ring-[#24368f]/12" : "border-warmBorder/80"
        }`}
      >
        <div className="flex w-full items-start gap-2 p-3 hover:bg-[rgba(255,250,246,0.30)] dark:hover:bg-night transition-colors">
          {primaryTodo ? (
            <button
              type="button"
              disabled={busyTodoId === primaryTodo.id}
              onClick={() => onToggleTodo(primaryTodo)}
              className={`shrink-0 pt-0.5 text-base disabled:opacity-50 ${todoDoneStatus(primaryTodo.status) ? "text-success" : primaryTodo.status === "in_progress" ? "text-[#24368f]" : "text-ink-muted"}`}
              aria-label="Toggle step todo status"
              title="Toggle todo status (To Do / Done)"
            >
              {todoDoneStatus(primaryTodo.status) ? "✓" : primaryTodo.status === "in_progress" ? "●" : "○"}
            </button>
          ) : (
            <span className="w-5 shrink-0" aria-hidden />
          )}
          <button
            type="button"
            onClick={() => {
              focusPlanStep();
              toggleStep(stepId);
            }}
            className="flex min-w-0 flex-1 items-start gap-2 rounded-md text-left focus:outline-none focus-visible:ring-1 focus-visible:ring-brand">
            <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[rgba(255,250,246,0.30)] text-xs font-bold text-[#24368f] dark:bg-night-soft">
              {index + 1}
            </span>
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <p className="min-w-0 flex-1 text-sm font-semibold text-ink dark:text-onDark truncate">
                  {stepTitle}
                </p>
                {checklist.length > 0 ? (
                  <span className="shrink-0 rounded-full border border-warmBorder/80 bg-[rgba(255,250,246,0.26)] px-2 py-0.5 text-[10px] text-ink-muted dark:bg-night-soft">
                    {chkClosedCount}/{checklist.length} items
                  </span>
                ) : null}
                {step.kind ? (
                  <span className="shrink-0 rounded-full bg-[rgba(255,250,246,0.26)] px-2 py-0.5 text-[11px] text-ink-muted dark:bg-night-soft dark:text-onDark/60">{String(step.kind)}</span>
                ) : null}
                {workflowStatus ? (
                  <span
                    className={`shrink-0 rounded-full border px-2 py-0.5 text-[10px] font-medium ${
                      workflowStatus === "completed"
                        ? "border-success/30 bg-success/10 text-success"
                        : workflowStatus === "failed" || workflowStatus === "blocked" || workflowStatus === "waiting_user"
                          ? "border-danger/30 bg-danger/10 text-danger"
                          : "border-[#24368f]/30 bg-[rgba(36,54,143,0.08)] text-[#24368f]"
                    }`}>
                    {workflowStatus}
                  </span>
                ) : null}
              </div>
              {!expanded && preview ? (
                <p
                  className={`mt-1 text-[11px] leading-snug ${!inTodoBucket && runTrim ? "text-ink dark:text-onDark/90 line-clamp-4" : "text-ink-muted line-clamp-2"}`}>
                  {preview}
                </p>
              ) : null}
            </div>
            <span className="shrink-0 pt-0.5 text-xs text-ink-muted select-none">{expanded ? "▲" : "▼"}</span>
          </button>
          <div className="flex shrink-0 flex-col items-end gap-1 pt-0.5 sm:flex-row sm:items-start">
            {primaryTodo && checklist.length > 0 ? (
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  openLinkEditor(primaryTodo, step);
                }}
                className="rounded-md border border-warmBorder px-2 py-0.5 text-[11px] text-ink-muted hover:border-[#24368f]/40 hover:text-ink">
                Link items
              </button>
            ) : null}
            {canOneClickRun ? (
              <button
                type="button"
                disabled={runningStepId !== null || runningWholePlan || !planConfirmed}
                onClick={(e) => {
                  e.stopPropagation();
                  void handleRunStep(stepId);
                }}
                className="rounded-md border border-success/30 bg-success/10 px-2 py-0.5 text-[11px] font-medium text-success disabled:opacity-40">
                {runningStepId === stepId ? "Running" : "Run"}
              </button>
            ) : null}
          </div>
        </div>
        {/* Expanded body */}
        {expanded && (
          <div className="border-t border-warmBorder/50 px-3 pb-3 pt-2 space-y-3">
            {editing ? (
              <div className="space-y-2">
                <label className="block">
                  <span className="text-[11px] font-medium text-ink-muted uppercase tracking-wide">Step Name</span>
                  <input type="text" value={editValues.name}
                    onChange={(e) => setEditValues((v) => ({ ...v, name: e.target.value }))}
                    className="mt-1 w-full rounded-md border border-warmBorder bg-[rgba(255,250,246,0.26)] px-2 py-1.5 text-sm text-ink dark:bg-night-soft dark:text-onDark focus:outline-none focus:ring-1 focus:ring-[#24368f]" />
                </label>
                <label className="block">
                  <span className="text-[11px] font-medium text-ink-muted uppercase tracking-wide">Expected Output</span>
                  <textarea rows={2} value={editValues.expected_output}
                    onChange={(e) => setEditValues((v) => ({ ...v, expected_output: e.target.value }))}
                    className="mt-1 w-full resize-none rounded-md border border-warmBorder bg-[rgba(255,250,246,0.26)] px-2 py-1.5 text-sm text-ink dark:bg-night-soft dark:text-onDark focus:outline-none focus:ring-1 focus:ring-[#24368f]" />
                </label>
                <label className="block">
                  <span className="text-[11px] font-medium text-ink-muted uppercase tracking-wide">Details (optional)</span>
                  <textarea rows={2} value={editValues.description}
                    onChange={(e) => setEditValues((v) => ({ ...v, description: e.target.value }))}
                    placeholder="Add details about what this step should do..."
                    className="mt-1 w-full resize-none rounded-md border border-warmBorder bg-[rgba(255,250,246,0.26)] px-2 py-1.5 text-sm text-ink dark:bg-night-soft dark:text-onDark placeholder:text-ink-muted/60 focus:outline-none focus:ring-1 focus:ring-[#24368f]" />
                </label>
                <div className="flex gap-2">
                  <button type="button" disabled={savingStepId === stepId} onClick={() => void handleSaveStep(stepId)}
                    className="rounded-lg bg-[#2436bd] px-3 py-1 text-xs font-semibold text-white disabled:opacity-50">
                    {savingStepId === stepId ? "Saving..." : "Save"}
                  </button>
                  <button type="button" onClick={() => setEditingStepId(null)}
                    className="rounded-lg border border-warmBorder px-3 py-1 text-xs text-ink-muted hover:text-ink">
                    Cancel
                  </button>
                </div>
              </div>
            ) : (
              <div className="space-y-1.5">
                {step.expected_output ? <p className="text-xs leading-5 text-ink-muted">{String(step.expected_output)}</p> : null}
                {step.description ? <p className="text-xs leading-5 text-ink-muted/70 italic">{String(step.description)}</p> : null}
                {teachingNote ? (
                  <div className="rounded-lg border border-[#24368f]/20 bg-[rgba(36,54,143,0.06)] px-2.5 py-2 text-xs leading-5 text-[#24368f]">
                    <span className="font-semibold">Teaching note:</span>{teachingNote}
                  </div>
                ) : null}
                {workflowError ? (
                  <div className="rounded-lg border border-danger/25 bg-danger/[0.06] px-2.5 py-2 text-xs leading-5 text-danger">
                    <span className="font-semibold">Blocking reason:</span>{workflowError}
                  </div>
                ) : null}
                <div className="flex flex-wrap gap-2 pt-1">
                  <button type="button" onClick={() => startEdit(step)}
                    className="rounded-lg border border-warmBorder px-2.5 py-1 text-xs text-ink-muted hover:border-[#24368f]/40 hover:text-ink">
                    Edit
                  </button>
                  <button type="button" disabled={runningStepId !== null || runningWholePlan || !planConfirmed} onClick={() => void handleRunStep(stepId)}
                    className="rounded-lg border border-success/30 bg-success/10 px-2.5 py-1 text-xs font-medium text-success disabled:opacity-40">
                    {runningStepId === stepId ? "Running..." : "Run"}
                  </button>
                  <button type="button" disabled={deletingStepId === stepId} onClick={() => void handleDeletePlanStep(stepId)}
                    className="rounded-lg border border-warmBorder/80 px-2.5 py-1 text-xs text-ink-muted hover:border-danger/40 hover:text-danger disabled:opacity-50">
                    {deletingStepId === stepId ? "Deleting..." : "Delete Step"}
                  </button>
                </div>
                {String(step.last_run_output ?? "").trim() ? (
                  <div className="mt-3 rounded-lg border border-success/20 bg-success/[0.06] px-2.5 py-2 dark:bg-success/[0.08]">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-[10px] font-semibold uppercase tracking-wider text-success">Execution Output</span>
                      <div className="flex flex-wrap items-center gap-2">
                        {String(step.last_run_at ?? "").trim() ? (
                          <span className="text-[10px] text-ink-muted">
                            {formatStepLastRunAt(String(step.last_run_at))}
                          </span>
                        ) : null}
                        <button
                          type="button"
                          disabled={clearingRunStepId === stepId}
                          onClick={() => void handleClearRunResult(stepId)}
                          className="rounded-md border border-warmBorder/80 px-2 py-0.5 text-[10px] text-ink-muted hover:border-danger/40 hover:text-danger disabled:opacity-50">
                          {clearingRunStepId === stepId ? "Clearing..." : "Clear"}
                        </button>
                      </div>
                    </div>
                    <pre className="mt-2 max-h-72 overflow-y-auto whitespace-pre-wrap break-words font-sans text-xs leading-relaxed text-ink dark:text-onDark">
                      {String(step.last_run_output)}
                    </pre>
                  </div>
                ) : null}
              </div>
            )}
            {/* Step checklist (mirrors plan sub-items; synced when step runs successfully) */}
            {!editing && (
              <div className="border-t border-warmBorder/40 pt-3">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-muted">Checklist Items</p>
                <p className="mt-0.5 text-[11px] text-ink-muted/90">Each item is either todo or done; you can map them to To-Dos.</p>
                <div className="mt-2 space-y-1.5">
                  {checklist.length === 0 ? (
                    <p className="text-[11px] text-ink-muted">No items yet. Add one below.</p>
                  ) : (
                    <>
                      {chkUndoneRows.length > 0 ? (
                        <div className="space-y-1">
                          <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-muted">To Do · Items</p>
                          {chkUndoneRows.map((c) => (
                            <div key={c.id} className="flex items-start gap-2 rounded-md border border-warmBorder/50 bg-[rgba(255,250,246,0.26)] px-2 py-1.5 dark:bg-night-soft">
                              <button
                                type="button"
                                disabled={patchingChecklistStepId === stepId}
                                onClick={() => void patchStepChecklist(
                                  stepId,
                                  checklist.map((x) => (x.id === c.id ? { ...x, done: !x.done } : x)),
                                )}
                                className={`shrink-0 pt-0.5 text-sm ${c.done ? "text-success" : "text-ink-muted"}`}
                                aria-label={c.done ? "Mark as not done" : "Mark as done"}
                              >
                                {c.done ? "✓" : "○"}
                              </button>
                              <span className={`min-w-0 flex-1 text-xs leading-snug ${c.done ? "text-ink-muted line-through" : "text-ink dark:text-onDark"}`}>
                                {c.title}
                              </span>
                              <button
                                type="button"
                                disabled={patchingChecklistStepId === stepId}
                                onClick={() => void patchStepChecklist(stepId, checklist.filter((x) => x.id !== c.id))}
                                className="shrink-0 text-[11px] text-ink-muted hover:text-danger"
                              >
                                Delete
                              </button>
                            </div>
                          ))}
                        </div>
                      ) : null}
                      {chkDoneRows.length > 0 ? (
                        <div className={chkUndoneRows.length > 0 ? "space-y-1 border-t border-warmBorder/30 pt-2" : "space-y-1"}>
                          <p className="text-[10px] font-semibold uppercase tracking-wider text-success/90">Done · Items</p>
                          {chkDoneRows.map((c) => (
                            <div key={c.id} className="flex items-start gap-2 rounded-md border border-warmBorder/50 bg-[rgba(255,250,246,0.26)] px-2 py-1.5 dark:bg-night-soft">
                              <button
                                type="button"
                                disabled={patchingChecklistStepId === stepId}
                                onClick={() => void patchStepChecklist(
                                  stepId,
                                  checklist.map((x) => (x.id === c.id ? { ...x, done: !x.done } : x)),
                                )}
                                className={`shrink-0 pt-0.5 text-sm ${c.done ? "text-success" : "text-ink-muted"}`}
                                aria-label={c.done ? "Mark as not done" : "Mark as done"}
                              >
                                {c.done ? "✓" : "○"}
                              </button>
                              <span className={`min-w-0 flex-1 text-xs leading-snug ${c.done ? "text-ink-muted line-through" : "text-ink dark:text-onDark"}`}>
                                {c.title}
                              </span>
                              <button
                                type="button"
                                disabled={patchingChecklistStepId === stepId}
                                onClick={() => void patchStepChecklist(stepId, checklist.filter((x) => x.id !== c.id))}
                                className="shrink-0 text-[11px] text-ink-muted hover:text-danger"
                              >
                                Delete
                              </button>
                            </div>
                          ))}
                        </div>
                      ) : null}
                    </>
                  )}
                  <div className="flex gap-1 pt-1">
                    <input
                      type="text"
                      value={newChecklistLine[stepId] ?? ""}
                      onChange={(e) => setNewChecklistLine((p) => ({ ...p, [stepId]: e.target.value }))}
                      onKeyDown={(e) => {
                        if (e.key === "Enter") {
                          e.preventDefault();
                          const line = (newChecklistLine[stepId] ?? "").trim();
                          if (!line) return;
                          void patchStepChecklist(stepId, [...checklist, { id: `chk_${Date.now()}`, title: line, done: false }]);
                          setNewChecklistLine((p) => ({ ...p, [stepId]: "" }));
                        }
                      }}
                      placeholder="Add a checklist item..."
                      className="min-w-0 flex-1 rounded-md border border-warmBorder bg-[rgba(255,250,246,0.26)] px-2 py-1.5 text-xs text-ink dark:bg-night-soft dark:text-onDark focus:outline-none focus:ring-1 focus:ring-[#24368f]"
                    />
                    <button
                      type="button"
                      disabled={patchingChecklistStepId === stepId}
                      onClick={() => {
                        const line = (newChecklistLine[stepId] ?? "").trim();
                        if (!line) return;
                        void patchStepChecklist(stepId, [...checklist, { id: `chk_${Date.now()}`, title: line, done: false }]);
                        setNewChecklistLine((p) => ({ ...p, [stepId]: "" }));
                      }}
                      className="shrink-0 rounded-md bg-[#2436bd] px-2.5 py-1 text-[11px] font-medium text-white disabled:opacity-50"
                    >
                      Add
                    </button>
                  </div>
                </div>
              </div>
            )}
            {/* Linked todos summary */}
            {linkedTodos.length > 0 && (
              <div className="border-t border-warmBorder/40 pt-2">
                <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-ink-muted">Linked Todo</p>
                <div className="space-y-1">
                  {linkedTodos.map((t) => {
                    const done = ["done", "completed", "success"].includes(t.status || "");
                    return (
                      <div key={t.id} className="flex items-center gap-2 text-xs">
                        <span className={done ? "text-success" : t.status === "in_progress" ? "text-[#24368f]" : "text-ink-muted"}>
                          {done ? "✓" : t.status === "in_progress" ? "●" : "○"}
                        </span>
                        <span className={`flex-1 truncate ${done ? "line-through text-ink-muted" : "text-ink dark:text-onDark"}`}>{t.title}</span>
                        <span className="shrink-0 text-ink-muted">{t.status || "pending"}</span>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </div>
        )}
      </article>
	    );
	  };

  const completedStepCount = partitionedSteps.finishBucket.length;
  const planProgress = steps.length > 0 ? Math.round((completedStepCount / steps.length) * 100) : 0;

  const compactStepPreview = (step: Record<string, unknown>, done: boolean): string => {
    const raw =
      [
        done ? step.last_run_output : null,
        step.expected_output,
        step.description,
        step.last_run_error,
      ]
        .map((item) => String(item ?? "").trim())
        .find(Boolean) ?? "";
    if (!raw) return done ? "已完成，暂无输出摘要。" : "等待补充执行说明。";
    const oneLine = raw.replace(/\s+/g, " ");
    return oneLine.length > 108 ? `${oneLine.slice(0, 107)}…` : oneLine;
  };

  const compactStatusLabel = (status: string, done: boolean): string => {
    const normalized = status.toLowerCase();
    if (done || normalized === "completed" || normalized === "done" || normalized === "success") return "完成";
    if (normalized === "in_progress" || normalized === "running") return "执行中";
    if (normalized === "waiting_user") return "待输入";
    if (normalized === "failed" || normalized === "blocked") return "需处理";
    return "待执行";
  };

  const compactStatusClass = (status: string, done: boolean): string => {
    const normalized = status.toLowerCase();
    if (done || normalized === "completed" || normalized === "done" || normalized === "success") {
      return "border-success/30 bg-success/10 text-success";
    }
    if (normalized === "failed" || normalized === "blocked" || normalized === "waiting_user") {
      return "border-danger/30 bg-danger/10 text-danger";
    }
    if (normalized === "in_progress" || normalized === "running") {
      return "border-[#24368f]/30 bg-[rgba(36,54,143,0.08)] text-[#24368f]";
    }
    return "border-warmBorder/80 bg-[rgba(255,250,246,0.30)] text-ink-muted";
  };

  const renderCompactPlanStep = (step: Record<string, unknown>, index: number) => {
    const stepId = String(step.id ?? index);
    const stepTitle = String(step.name ?? step.id ?? `步骤 ${index + 1}`);
    const primaryTodo = primaryTodoForPlanStep(stepId, todosByStep);
    const linkedTodos = todosByStep.get(stepId) ?? [];
    const workflowStatus = String(step.workflow_status ?? primaryTodo?.status ?? "");
    const done = primaryTodo ? todoDoneStatus(primaryTodo.status) : workflowStatus.toLowerCase() === "completed";
    const checklist = stepChecklist(step);
    const checklistDone = checklist.filter((item) => item.done).length;
    const isActiveStep = activeStepId === stepId;
    const preview = compactStepPreview(step, done);

    return (
      <button
        key={stepId}
        type="button"
        onClick={() => onFocusPlanStep?.({ id: stepId, title: stepTitle })}
        className={`group w-full rounded-[12px] border px-3 py-2.5 text-left transition hover:-translate-y-[1px] hover:bg-white/45 active:translate-y-0 dark:bg-night-soft ${
          isActiveStep
            ? "border-[#24368f]/55 bg-[rgba(36,54,143,0.08)] ring-2 ring-[#24368f]/12"
            : "border-warmBorder/75 bg-[rgba(255,250,246,0.24)]"
        }`}
      >
        <div className="flex items-start gap-3">
          <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-[9px] border border-warmBorder/70 bg-white/30 text-[11px] font-semibold tabular-nums text-[#24368f] dark:bg-white/[0.04]">
            {String(index + 1).padStart(2, "0")}
          </span>
          <div className="min-w-0 flex-1">
            <div className="flex min-w-0 items-center gap-2">
              <p className="min-w-0 flex-1 truncate text-sm font-semibold text-ink dark:text-onDark">{stepTitle}</p>
              <span className={`shrink-0 rounded-full border px-2 py-0.5 text-[10px] font-medium ${compactStatusClass(workflowStatus, done)}`}>
                {compactStatusLabel(workflowStatus, done)}
              </span>
            </div>
            <p className="mt-1 line-clamp-2 text-[11px] leading-4 text-ink-muted">{preview}</p>
            <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[10px] text-ink-muted">
              {checklist.length > 0 ? (
                <span className="rounded-full border border-warmBorder/70 bg-white/24 px-2 py-0.5">
                  细项 {checklistDone}/{checklist.length}
                </span>
              ) : null}
              {linkedTodos.length > 0 ? (
                <span className="rounded-full border border-warmBorder/70 bg-white/24 px-2 py-0.5">
                  待办 {linkedTodos.length}
                </span>
              ) : null}
              {step.kind ? (
                <span className="rounded-full border border-warmBorder/70 bg-white/24 px-2 py-0.5">
                  {String(step.kind)}
                </span>
              ) : null}
            </div>
            {checklist.length > 0 ? (
              <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-[rgba(36,54,143,0.08)]">
                <div
                  className="h-full rounded-full bg-[#24368f] transition-[width]"
                  style={{ width: `${Math.round((checklistDone / checklist.length) * 100)}%` }}
                />
              </div>
            ) : null}
          </div>
        </div>
      </button>
    );
  };

	  if (variant === "canvasLayer") {
	    return (
	      <div className="space-y-3">
	        <div className="rounded-[14px] border border-warmBorder/75 bg-[rgba(255,250,246,0.24)] p-3 dark:bg-night-soft">
	          <div className="flex items-start justify-between gap-3">
	            <div className="min-w-0">
	              <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-ink-muted">Execution Workflow</p>
	              <h3 className="mt-0.5 text-lg font-semibold text-ink dark:text-onDark">
	                {completedStepCount}/{steps.length} steps
	              </h3>
	            </div>
	            <span
	              className={`shrink-0 rounded-full border px-2 py-0.5 text-[10px] font-medium ${
	                planConfirmed
	                  ? "border-success/30 bg-success/10 text-success"
	                  : "border-warmBorder bg-white/30 text-ink-muted"
	              }`}>
	              {planConfirmed ? "Confirmed" : "Draft"}
	            </span>
	          </div>
	          <div className="mt-3 h-2 overflow-hidden rounded-full bg-[rgba(36,54,143,0.08)]">
	            <div className="h-full rounded-full bg-[#24368f] transition-[width]" style={{ width: `${planProgress}%` }} />
	          </div>
	          <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[10px] text-ink-muted">
	            <span className="rounded-full border border-warmBorder/70 bg-white/24 px-2 py-0.5">
	              Pending {partitionedSteps.todoBucket.length}
	            </span>
	            <span className="rounded-full border border-warmBorder/70 bg-white/24 px-2 py-0.5">
	              Done {partitionedSteps.finishBucket.length}
	            </span>
	            {workflowRunId ? (
	              <span className="max-w-[12rem] truncate rounded-full border border-warmBorder/70 bg-white/24 px-2 py-0.5">
	                Run {workflowRunId}
	              </span>
	            ) : null}
	          </div>
	        </div>

	        <div className="grid grid-cols-3 gap-2">
	          <button
	            type="button"
	            disabled={generatingPlan || runningWholePlan || steps.length === 0 || confirmingPlan || planConfirmed}
	            onClick={() => void handleConfirmPlan()}
	            className="rounded-[10px] border border-[#24368f]/30 bg-[rgba(36,54,143,0.08)] px-2 py-1.5 text-xs font-semibold text-[#24368f] disabled:opacity-50">
	            {confirmingPlan ? "Confirming" : planConfirmed ? "Confirmed" : "Confirm"}
	          </button>
	          <button
	            type="button"
	            disabled={generatingPlan || runningWholePlan || steps.length === 0 || runningStepId !== null || !planConfirmed}
	            onClick={() => void handleRunWholePlan()}
	            className="rounded-[10px] border border-success/35 bg-success/10 px-2 py-1.5 text-xs font-semibold text-success disabled:opacity-50">
	            {runningWholePlan ? "Running" : "Run"}
	          </button>
	          <button
	            type="button"
	            disabled={generatingPlan || runningWholePlan}
	            onClick={onGeneratePlan}
	            className="rounded-[10px] bg-[#2436bd] px-2 py-1.5 text-xs font-semibold text-white disabled:opacity-50">
	            {generatingPlan ? "Generating" : steps.length > 0 ? "Regenerate" : "Generate"}
	          </button>
	        </div>

	        {steps.length === 0 ? (
	          <div className="rounded-[12px] border border-dashed border-warmBorder/80 bg-[rgba(255,250,246,0.24)] px-3 py-4 text-sm text-ink-muted">
	            No plan steps yet. Generate a plan to create readable execution steps.
	          </div>
	        ) : (
	          <div className="space-y-2">
	            {steps.map((step, index) => renderCompactPlanStep(step, index))}
	          </div>
	        )}

	        <details className="rounded-[12px] border border-warmBorder/70 bg-[rgba(255,250,246,0.18)] px-3 py-2 dark:bg-night-soft">
	          <summary className="cursor-pointer text-xs font-semibold text-ink-muted">Add step</summary>
	          <div className="mt-2 flex flex-col gap-2 sm:flex-row sm:items-center">
	            <input
	              type="text"
	              value={newManualStepName}
	              onChange={(e) => setNewManualStepName(e.target.value)}
	              onKeyDown={(e) => {
	                if (e.key === "Enter") void handleAppendManualStep();
	              }}
	              placeholder="New step name"
	              className="min-w-0 flex-1 rounded-md border border-warmBorder bg-[rgba(255,250,246,0.26)] px-2 py-1.5 text-sm text-ink dark:bg-night-soft dark:text-onDark focus:outline-none focus:ring-1 focus:ring-[#24368f]"
	            />
	            <button
	              type="button"
	              disabled={appendingStep || !newManualStepName.trim()}
	              onClick={() => void handleAppendManualStep()}
	              className="shrink-0 rounded-lg bg-[#2436bd] px-3 py-1.5 text-xs font-semibold text-white disabled:opacity-50">
	              {appendingStep ? "Adding" : "Add"}
	            </button>
	          </div>
	        </details>
	      </div>
	    );
	  }

  return (
    <div className="space-y-4">
      {/* ── Plan: To Do / 已完成 ── */}
      <section className={WS_CARD}>
        <div className="flex flex-col gap-1 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-sm font-semibold text-ink dark:text-onDark">Workflow Studio</h3>
              <span
                className={`rounded-full border px-2 py-0.5 text-[10px] font-medium ${
                  planConfirmed
                    ? "border-success/30 bg-success/10 text-success"
                    : "border-warmBorder bg-[rgba(255,250,246,0.42)] text-ink-muted"
                }`}>
                {planConfirmed ? "Confirmed" : "Pending"}
              </span>
              {workflowRunId ? (
                <span className="rounded-full border border-warmBorder bg-[rgba(255,250,246,0.30)] px-2 py-0.5 text-[10px] text-ink-muted">
                  Run {workflowRunId}
                </span>
              ) : null}
            </div>
            <p className="mt-1 text-[11px] leading-relaxed text-ink-muted">
              Confirm the editable plan first, then run steps in order. Each step keeps status, outputs, and blockers; Agent Lab scenarios can include teaching notes.
            </p>
          </div>
          <div className="mt-1 flex shrink-0 flex-wrap items-start gap-2 self-start sm:mt-0">
            <button
              type="button"
              disabled={generatingPlan || runningWholePlan || steps.length === 0 || confirmingPlan || planConfirmed}
              onClick={() => void handleConfirmPlan()}
              className="rounded-lg border border-[#24368f]/30 bg-[rgba(36,54,143,0.08)] px-3 py-1 text-xs font-semibold text-[#24368f] disabled:opacity-50">
              {confirmingPlan ? "Confirming..." : planConfirmed ? "Plan Confirmed" : "Confirm Plan"}
            </button>
            <button
              type="button"
              disabled={generatingPlan || runningWholePlan || steps.length === 0 || runningStepId !== null || !planConfirmed}
              onClick={() => void handleRunWholePlan()}
              className="rounded-lg border border-success/35 bg-success/10 px-3 py-1 text-xs font-semibold text-success disabled:opacity-50">
              {runningWholePlan ? "Running plan..." : "Run Full Plan"}
            </button>
            <button
              type="button"
              disabled={generatingPlan || runningWholePlan}
              onClick={onGeneratePlan}
              className="rounded-lg bg-[#2436bd] px-3 py-1 text-xs font-semibold text-white disabled:opacity-50">
              {generatingPlan ? "Generating..." : steps.length > 0 ? "Regenerate" : "Generate Plan"}
            </button>
          </div>
        </div>
        <div className="mt-3 space-y-4">
          {steps.length === 0 ? (
            <p className="text-sm text-ink-muted">No plan steps yet. Click "Generate Plan" to let AI create one.</p>
          ) : (
            <>
              <div className="space-y-2">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-muted">To Do · Pending</p>
                {partitionedSteps.todoBucket.length === 0 ? (
                  <p className="text-sm text-ink-muted">No steps are pending right now (if a step was marked done by mistake, click the circle to restore it).</p>
                ) : partitionedSteps.todoBucket.map((step) => renderPlanStepCard(step, "todo"))}
              </div>
              <div className="space-y-2 border-t border-warmBorder/50 pt-4">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-success">Done</p>
                {partitionedSteps.finishBucket.length === 0 ? (
                  <p className="text-sm text-ink-muted">No completed steps yet. Completed assistant steps or checked todos will appear here with summaries and outputs.</p>
                ) : partitionedSteps.finishBucket.map((step) => renderPlanStepCard(step, "finish"))}
              </div>
            </>
          )}
          <div className="mt-4 flex flex-col gap-2 border-t border-warmBorder/60 pt-4 sm:flex-row sm:items-center">
            <input
              type="text"
              value={newManualStepName}
              onChange={(e) => setNewManualStepName(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") void handleAppendManualStep();
              }}
              placeholder="Add a step manually (step name)..."
              className="min-w-0 flex-1 rounded-md border border-warmBorder bg-[rgba(255,250,246,0.26)] px-2 py-1.5 text-sm text-ink dark:bg-night-soft dark:text-onDark focus:outline-none focus:ring-1 focus:ring-[#24368f]"
            />
            <button
              type="button"
              disabled={appendingStep || !newManualStepName.trim()}
              onClick={() => void handleAppendManualStep()}
              className="shrink-0 rounded-lg bg-[#2436bd] px-3 py-1.5 text-xs font-semibold text-white disabled:opacity-50">
              {appendingStep ? "Adding..." : "Add Step"}
            </button>
          </div>
        </div>
      </section>

      {/* ── Right: Todos with sub-items & execute ── */}
      <section className={WS_CARD}>
        <div className="mb-1">
          <h3 className="text-sm font-semibold text-ink dark:text-onDark">Other To Do Items</h3>
          <p className="mt-1 text-[11px] leading-relaxed text-ink-muted">
            These todos are not linked to a specific plan step (for example extracted from chat). Plan execution is handled above in "To Do / Done"; here you can still expand, add notes, or check items manually.
          </p>
        </div>
        <div className="mt-3 space-y-2">
          {otherTodos.length === 0 ? (
            <p className="text-sm text-ink-muted">No other todos.</p>
          ) : otherTodos.map((todo) => {
            const done = ["done", "completed", "success"].includes(todo.status || "");
            const inProgress = todo.status === "in_progress";
            const todoStepId = String((todo.metadata as Record<string, unknown>)?.step_id ?? "");
            const linkedStep = todoStepId ? steps.find((s) => String(s.id) === todoStepId) : undefined;
            const stepIdx = linkedStep ? steps.indexOf(linkedStep) : -1;
            const chkForStep = linkedStep ? stepChecklist(linkedStep) : [];
            const planLinked = linkedStep ? todoLinkedChecklist(todo, linkedStep) : [];
            const subItems = (((todo.metadata as Record<string, unknown>)?.sub_items ?? []) as Array<{ id: string; title: string; done: boolean }>);
            const isExpandedTodo = expandedTodoIds.has(todo.id);
            const isAddingSub = addingSubFor === todo.id;
            return (
              <div key={todo.id} className="overflow-hidden rounded-lg border border-warmBorder/80 bg-[rgba(255,250,246,0.26)] dark:bg-night-soft">
                <div className="flex items-center gap-2 px-3 py-2.5">
                  <button type="button" disabled={busyTodoId === todo.id} onClick={() => onToggleTodo(todo)}
                    className={`shrink-0 text-base disabled:opacity-50 ${done ? "text-success" : inProgress ? "text-[#24368f]" : "text-ink-muted"}`}
                    aria-label="Toggle status">
                    {done ? "✓" : inProgress ? "●" : "○"}
                  </button>
                  <div className="min-w-0 flex-1">
                    {editingTodoId === todo.id ? (
                      <input
                        autoFocus
                        type="text"
                        value={editTitle}
                        onChange={(e) => setEditTitle(e.target.value)}
                        onKeyDown={(e) => { if (e.key === "Enter") onSaveEditTodo(todo); if (e.key === "Escape") onCancelEditTodo(); }}
                        className="w-full rounded border border-[#24368f]/40 bg-[rgba(255,250,246,0.34)] px-2 py-0.5 text-sm text-ink dark:bg-night-soft dark:text-onDark focus:outline-none focus:ring-1 focus:ring-[#24368f]"
                      />
                    ) : (
                      <p className={`text-sm font-medium ${done ? "line-through text-ink-muted" : "text-ink dark:text-onDark"}`}>{todo.title}</p>
                    )}
                    <p className="mt-0.5 text-[11px] text-ink-muted">
                      {linkedStep ? `Step ${stepIdx + 1}: ${String(linkedStep.name ?? linkedStep.id)}` : `${todo.source || "manual"} · ${todo.status || "pending"}`}
                    </p>
                    {planLinked.length > 0 ? (
                      <p className="mt-1 line-clamp-2 text-[10px] leading-snug text-ink-muted/90">
                        {planLinked.map((c) => `${c.done ? "✓" : "○"} ${c.title}`).join(" · ")}
                      </p>
                    ) : null}
                  </div>
                  {editingTodoId === todo.id ? (
                    <>
                      <button type="button" disabled={busyTodoId === todo.id} onClick={() => onSaveEditTodo(todo)}
                        className="shrink-0 rounded-md bg-[#2436bd] px-2 py-0.5 text-[11px] font-medium text-white disabled:opacity-50">Save</button>
                      <button type="button" onClick={onCancelEditTodo}
                        className="shrink-0 rounded-md border border-warmBorder px-2 py-0.5 text-[11px] text-ink-muted hover:border-ink-muted/40">Cancel</button>
                    </>
                  ) : (
                    <>
                      <button type="button" onClick={() => onStartEditTodo(todo)}
                        className="shrink-0 rounded px-1 text-xs text-ink-muted opacity-60 hover:opacity-100 hover:text-ink" title="Edit title">✏</button>
                      <button type="button" disabled={busyTodoId === todo.id} onClick={() => { if (window.confirm("Delete this todo?")) onDeleteTodo(todo.id); }}
                        className="shrink-0 rounded px-1 text-xs text-ink-muted opacity-60 hover:opacity-100 hover:text-error disabled:opacity-50" title="Delete">✕</button>
                    </>
                  )}
                  {todoStepId && chkForStep.length > 0 ? (
                    <button type="button"
                      onClick={() => openLinkEditor(todo, linkedStep)}
                      className="shrink-0 rounded-md border border-warmBorder px-2 py-0.5 text-[11px] text-ink-muted hover:border-[#24368f]/40 hover:text-ink"
                      title="Select linked plan checklist items">
                      Link items
                    </button>
                  ) : null}
                  {todoStepId && !done && (
                    <button type="button" disabled={runningStepId !== null || runningWholePlan || !planConfirmed} onClick={() => void handleRunStep(todoStepId)}
                      title="Run this step"
                      className="shrink-0 rounded-md border border-success/30 bg-success/10 px-2 py-0.5 text-[11px] font-medium text-success disabled:opacity-40">
                      {runningStepId === todoStepId ? "Running" : "Run"}
                    </button>
                  )}
                  <button type="button"
                    onClick={() => setExpandedTodoIds((p) => { const n = new Set(p); if (n.has(todo.id)) n.delete(todo.id); else n.add(todo.id); return n; })}
                    className="shrink-0 rounded px-1 text-xs text-ink-muted hover:text-ink">
                    {isExpandedTodo ? "▲" : "▼"}
                  </button>
                </div>
                {isExpandedTodo && (
                  <div className="space-y-3 border-t border-warmBorder/40 px-3 pb-2 pt-2">
                    {linkingTodoId === todo.id && linkedStep && chkForStep.length > 0 ? (
                      <div className="rounded-md border border-[#24368f]/25 bg-[rgba(255,250,246,0.30)] p-2.5 space-y-2 dark:bg-night-soft">
                        <p className="text-[11px] font-medium text-ink dark:text-onDark">Select linked plan checklist items for this To-Do</p>
                        <div className="max-h-48 space-y-1.5 overflow-y-auto pr-1">
                          {chkForStep.map((c) => (
                            <label key={c.id} className="flex cursor-pointer items-start gap-2 text-xs">
                              <input type="checkbox" className="mt-0.5 rounded border-warmBorder"
                                checked={draftLinkIds.has(c.id)}
                                onChange={() => setDraftLinkIds((prev: Set<string>) => {
                                  const n = new Set(prev);
                                  if (n.has(c.id)) n.delete(c.id);
                                  else n.add(c.id);
                                  return n;
                                })}
                              />
                              <span className="leading-snug">{c.title}</span>
                            </label>
                          ))}
                        </div>
                        <div className="flex flex-wrap gap-2 border-t border-[#24368f]/10 pt-2">
                          <button type="button" className="rounded border border-warmBorder bg-[rgba(255,251,246,0.76)] px-2 py-0.5 text-[11px] dark:bg-night-soft"
                            onClick={() => setDraftLinkIds(new Set(chkForStep.map((x) => x.id)))}>
                            Select all
                          </button>
                          <button type="button" className="rounded border border-warmBorder px-2 py-0.5 text-[11px] text-ink-muted"
                            onClick={() => setDraftLinkIds(new Set())}>
                            Clear
                          </button>
                          <button type="button" className="rounded bg-[#2436bd] px-2.5 py-0.5 text-[11px] font-medium text-white"
                            onClick={() => void saveTodoLinks(todo)}>
                            Save Links
                          </button>
                          <button type="button" className="text-[11px] text-ink-muted hover:text-ink" onClick={() => setLinkingTodoId(null)}>
                            Cancel
                          </button>
                        </div>
                      </div>
                    ) : null}
                    {planLinked.length > 0 ? (
                      <div>
                        <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-muted">Mapped Plan Items</p>
                        <ul className="mt-1.5 space-y-1">
                          {planLinked.map((c) => (
                            <li key={c.id} className="flex gap-2 text-xs">
                              <span className={c.done ? "text-success" : "text-ink-muted"}>{c.done ? "✓" : "○"}</span>
                              <span className={c.done ? "text-ink-muted line-through" : "text-ink dark:text-onDark"}>{c.title}</span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    ) : null}
                    <div>
                      <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-muted">Note Sub-items (optional)</p>
                      <div className="mt-1.5 space-y-1">
                        {subItems.length === 0 && !isAddingSub ? (
                          <p className="text-[11px] text-ink-muted">None yet. Unlike plan checklist items, this area is for personal notes or decomposition.</p>
                        ) : null}
                        {subItems.map((sub) => (
                          <div key={sub.id} className="flex items-center gap-2">
                            <button type="button" onClick={() => void handleToggleSubItem(todo, sub.id)}
                              className={`shrink-0 text-sm ${sub.done ? "text-success" : "text-ink-muted"}`}>
                              {sub.done ? "✓" : "○"}
                            </button>
                            <span className={`flex-1 text-xs ${sub.done ? "line-through text-ink-muted" : "text-ink dark:text-onDark"}`}>{sub.title}</span>
                          </div>
                        ))}
                        {isAddingSub ? (
                          <div className="flex gap-1 pt-1">
                            <input autoFocus type="text" value={newSubText}
                              onChange={(e) => setNewSubText(e.target.value)}
                              onKeyDown={(e) => { if (e.key === "Enter") void handleAddSubItem(todo); if (e.key === "Escape") { setAddingSubFor(null); setNewSubText(""); } }}
                              placeholder="Sub-item description..."
                              className="flex-1 rounded border border-warmBorder bg-[rgba(255,250,246,0.26)] px-2 py-1 text-xs text-ink dark:bg-night-soft dark:text-onDark focus:outline-none focus:ring-1 focus:ring-[#24368f]" />
                            <button type="button" onClick={() => void handleAddSubItem(todo)}
                              className="rounded bg-[#2436bd] px-2 py-1 text-xs text-white">Add</button>
                            <button type="button" onClick={() => { setAddingSubFor(null); setNewSubText(""); }}
                              className="rounded border border-warmBorder px-2 py-1 text-xs text-ink-muted">Cancel</button>
                          </div>
                        ) : (
                          <button type="button" onClick={() => setAddingSubFor(todo.id)}
                            className="pt-0.5 text-xs text-[#24368f] hover:underline">
                            + Add note sub-item
                          </button>
                        )}
                      </div>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}

function RunsPanel({ ledger }: { ledger: WorkspaceLedger }) {
  const { roots } = useWorkspaceRoots();

  type LedgerTraceEvent = {
    id?: string;
    type?: string;
    timestamp?: string;
    data?: unknown;
    details?: unknown;
    root_label?: string;
  };

  return (
    <div className="space-y-4">
      {ledger.runs.length === 0 ? (
        <div className="rounded-lg border border-warmBorder bg-[rgba(255,251,246,0.76)] p-6 text-sm text-ink-muted panel-night">
          No run history yet. After you ask the assistant or execute tasks in chat, progress summaries will appear here.
        </div>
      ) : (
        ledger.runs.map((item, index) => {
          const run = item.run;
          const runId = String(run?.id || `run-${index + 1}`);
          const traceWithRoots: LedgerTraceEvent[] = (item.trace || []).map((event) => {
            const e = event as LedgerTraceEvent;
            const payload = isRecord(e.data) ? e.data : isRecord(e.details) ? e.details : null;
            if (e.type !== "context_added" || !isRecord(payload)) return { ...e, data: e.data ?? e.details };
            const ref = payload.context_ref;
            if (!isRecord(ref) || !isRecord(ref.resolved)) return { ...e, data: e.data ?? e.details };
            const rootId = String(ref.resolved.storage_root || "");
            const root = roots.find((r) => r.id === rootId);
            return { ...e, data: e.data ?? e.details, root_label: root?.label || rootId };
          });

          const tools = item.tools || [];
          const skills = item.skills || [];
          const runInputText = String(run?.input || "").trim();
          const { taskName, taskGoal } = runCardTaskContext(ledger.workspace, runInputText);

          return (
            <section key={runId} className="rounded-xl border border-warmBorder bg-[rgba(255,251,246,0.76)] p-4 shadow-sm panel-night">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                <div className="min-w-0 flex-1 space-y-2">
                  <div>
                    <p className="text-[11px] font-medium uppercase tracking-wide text-ink-muted">What this run is solving</p>
                    <p className="mt-1 whitespace-pre-wrap text-sm leading-snug text-ink dark:text-onDark">
                      {runInputText || "(no record)"}
                    </p>
                  </div>
                  {(taskName || taskGoal) && (
                    <div className="rounded-lg border border-warmBorder/80 bg-[rgba(255,250,246,0.26)] px-3 py-2 text-xs dark:bg-night-soft">
                      {taskName ? (
                        <p className="text-ink dark:text-onDark">
                          <span className="text-ink-muted">Task</span>{" "}
                          <span className="font-medium">{taskName}</span>
                        </p>
                      ) : null}
                      {taskGoal ? (
                        <p
                          className={`line-clamp-3 text-ink-muted ${taskName ? "mt-1 border-t border-warmBorder/60 pt-1.5" : ""}`}
                          title={taskGoal}>
                          <span className="text-ink/70 dark:text-onDark/70">Overall goal</span> {taskGoal}
                        </p>
                      ) : null}
                    </div>
                  )}
                </div>
                <span
                  className={`w-fit shrink-0 rounded-full border px-2.5 py-1 text-xs font-medium ${statusClass(String(run?.status || ""))}`}>
                  {statusLabel(String(run?.status || "unknown"))}
                </span>
              </div>

              {(tools.length > 0 || skills.length > 0) && (
                <div className="mt-4 space-y-2 border-t border-warmBorder/80 pt-3">
                  {tools.length > 0 ? (
                    <div>
                      <p className="text-[11px] font-medium text-ink-muted">Capabilities used</p>
                      <div className="mt-1.5 flex flex-wrap gap-1.5">
                        {tools.map((tool) => (
                          <span
                            key={tool}
                            title={tool}
                            className="rounded-full border border-warmBorder bg-[rgba(255,250,246,0.26)] px-2.5 py-0.5 text-xs text-ink dark:bg-night-soft dark:text-onDark">
                            {friendlyToolLabel(tool)}
                          </span>
                        ))}
                      </div>
                    </div>
                  ) : null}
                  {skills.length > 0 ? (
                    <div>
                      <p className="text-[11px] font-medium text-ink-muted">Skill guides referenced</p>
                      <ul className="mt-1 space-y-0.5 text-xs text-ink-muted">
                        {skills.map((path) => (
                          <li key={path} className="truncate font-mono" title={path}>
                            {path.replace(/^.*[/\\]skills[/\\]/i, "").replace(/^\//, "") || path}
                          </li>
                        ))}
                      </ul>
                    </div>
                  ) : null}
                </div>
              )}

              {traceWithRoots.length > 0 && (
                <div className="mt-4 border-t border-warmBorder pt-3">
                  <p className="text-[11px] font-medium uppercase tracking-wide text-ink-muted">Execution progress</p>
                  <div className="max-h-72 overflow-y-auto pr-1">
                    <ol className="relative mt-3 space-y-0 border-l border-warmBorder pl-4">
                      {traceWithRoots.map((event, i) => {
                        const rawData = event.data ?? event.details;
                        const title = friendlyTraceTitle(event.type);
                        const subtitle = traceEventSubtitle(String(event.type || ""), rawData, event.root_label);
                        const isLast = i === traceWithRoots.length - 1;
                        const t = event.type || "";
                        const tone =
                          t === "run_failed"
                            ? "text-danger"
                            : t === "run_succeeded"
                              ? "text-success"
                              : "text-[#24368f]";

                        return (
                          <li key={event.id || `${event.type}-${event.timestamp}-${i}`} className="relative pb-4 last:pb-0">
                            <span
                              className={`absolute -left-[5px] top-1.5 size-2 rounded-full border-2 border-white bg-current ${tone} dark:border-night-elevated`}
                              aria-hidden
                            />
                            <div className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
                              <span className="text-[11px] tabular-nums text-ink-muted">{formatDate(event.timestamp)}</span>
                              <span className="text-sm font-medium text-ink dark:text-onDark">{title}</span>
                            </div>
                            {subtitle ? (
                              <p className={`mt-0.5 pl-0 text-xs ${isLast ? "text-ink-muted" : "text-ink-muted/90"}`}>
                                {subtitle}
                              </p>
                            ) : null}
                          </li>
                        );
                      })}
                    </ol>
                  </div>
                </div>
              )}
            </section>
          );
        })
      )}
    </div>
  );
}

function FilesPanel({
  workspaceId,
  onContextAdded,
  toast,
}: {
  workspaceId: string;
  onContextAdded: () => void;
  toast: (m: string, t?: "ok" | "err" | "info") => void;
}) {
  const { roots, rootsLoad, refetchRoots } = useWorkspaceRoots();
  const [rootId, setRootId] = useState("workspace");
  const [relPath, setRelPath] = useState("");
  const [entries, setEntries] = useState<WorkspaceEntry[]>([]);
  const [listTruncated, setListTruncated] = useState(false);
  const [listError, setListError] = useState<string | null>(null);
  const [listLoading, setListLoading] = useState(true);
  const [rootAbsById, setRootAbsById] = useState<Record<string, string>>({});
  const [busyPath, setBusyPath] = useState<string | null>(null);
  const listFetchGen = useRef(0);

  const browseRoots = useMemo<WorkspaceRootInfo[]>(() => {
    const available = roots.filter((r) => (r.source ?? "builtin") === "builtin" || r.available !== false);
    const raw = available.length > 0 ? available : rootsLoad === "pending" ? [] : FALLBACK_BUILTIN_ROOTS;
    return raw.map((root) => ({ ...root, path: rootAbsById[root.id] ?? root.path ?? "" }));
  }, [roots, rootsLoad, rootAbsById]);

  useEffect(() => {
    if (!browseRoots.length) return;
    if (browseRoots.some((root) => root.id === rootId)) return;
    setRootId(browseRoots[0]!.id);
  }, [browseRoots, rootId]);

  const loadList = useCallback(async () => {
    const gen = ++listFetchGen.current;
    setListLoading(true);
    setListError(null);
    try {
      const res = await fetchWorkspaceList(relPath, rootId);
      if (gen !== listFetchGen.current) return;
      setEntries(res.entries);
      setListTruncated(res.truncated);
      if (res.root_abs) {
        setRootAbsById((prev) => (prev[rootId] === res.root_abs ? prev : { ...prev, [rootId]: res.root_abs! }));
      }
    } catch (e) {
      if (gen !== listFetchGen.current) return;
      setEntries([]);
      setListError(e instanceof Error ? e.message : String(e));
    } finally {
      if (gen === listFetchGen.current) setListLoading(false);
    }
  }, [relPath, rootId]);

  useEffect(() => {
    void loadList();
  }, [loadList]);

  const addEntryToContext = async (entryPath: string) => {
    const busyKey = entryPath || "__root__";
    setBusyPath(busyKey);
    try {
      await addWorkspaceFileContext(workspaceId, { root: rootId, paths: [entryPath], status: "confirmed" });
      onContextAdded();
      toast("Added to current task context", "ok");
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
    } finally {
      setBusyPath(null);
    }
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-col gap-2 rounded-lg border border-[#24368f]/20 bg-[rgba(255,250,246,0.26)] px-4 py-3 dark:bg-night-soft sm:flex-row sm:items-center sm:justify-between">
        <p className="text-sm text-ink-muted">
          Current directory:
          <code className="ml-1 break-all text-ink dark:text-onDark">{relPath || "/"}</code>
        </p>
        <button
          type="button"
          className="rounded-lg border border-[#24368f]/30 px-2.5 py-1 text-xs font-semibold text-[#24368f] disabled:opacity-40"
          disabled={busyPath === (relPath || "__root__")}
          onClick={() => void addEntryToContext(relPath)}
          title="Add current directory as context reference"
        >
          {busyPath === (relPath || "__root__") ? "Adding..." : "Add current directory to context"}
        </button>
      </div>
      <StorageFileBrowser
        roots={browseRoots}
        rootsPending={rootsLoad === "pending"}
        rootId={rootId}
        onRootChange={(id) => {
          setRootId(id);
          setRelPath("");
        }}
        relPath={relPath}
        setRelPath={setRelPath}
        entries={entries}
        listLoading={listLoading}
        listError={listError}
        listTruncated={listTruncated}
        onRefresh={() => {
          void refetchRoots();
          void loadList();
        }}
        selectLabel="Asset root"
        renderEntryActions={(entry, entryRelPath) => (
          <button
            type="button"
            className="rounded-lg border border-[#24368f]/30 px-2.5 py-1 text-xs font-semibold text-[#24368f] disabled:opacity-40"
            disabled={busyPath === entryRelPath}
            onClick={() => void addEntryToContext(entryRelPath)}
            title={entry.type === "dir" ? "Add this folder as context reference" : "Add this file as context reference"}
          >
            {busyPath === entryRelPath ? "Adding..." : "Add to context"}
          </button>
        )}
      />
    </div>
  );
}

export function Workspace({ toast }: { toast: (m: string, t?: "ok" | "err" | "info") => void }) {
  const [searchParams, setSearchParams] = useSearchParams();
  const wsFromUrl = useMemo(() => searchParams.get("ws")?.trim() ?? "", [searchParams]);
  const [workspaces, setWorkspaces] = useState<TaskWorkspaceRecord[]>([]);
  const [selectedId, setSelectedId] = useState(loadCurrentWorkspaceId);
  const [ledger, setLedger] = useState<WorkspaceLedger | null>(null);
  const [tabByWorkspaceId, setTabByWorkspaceId] = useState<Record<string, WorkspaceTab>>({});
  const [loading, setLoading] = useState(true);
  const [ledgerLoading, setLedgerLoading] = useState(false);
  const [showCreate, setShowCreate] = useState(false);
  const [workspaceTasksCollapsed, setWorkspaceTasksCollapsed] = useState(loadWorkspaceTasksCollapsed);
  const [createBusy, setCreateBusy] = useState(false);
  const [busyRefId, setBusyRefId] = useState<string | null>(null);
  const [busyTodoId, setBusyTodoId] = useState<string | null>(null);
  const [editingTodoId, setEditingTodoId] = useState<string | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [generatingPlan, setGeneratingPlan] = useState(false);
  const [undoBusy, setUndoBusy] = useState(false);
  const [undoMenuOpen, setUndoMenuOpen] = useState(false);
  const [undoHistory, setUndoHistory] = useState<WorkspaceUndoHistoryItem[]>([]);
  const [undoHistoryLoading, setUndoHistoryLoading] = useState(false);
  const [chatOpen, setChatOpen] = useState(false);
  const [deletingWorkspaceId, setDeletingWorkspaceId] = useState<string | null>(null);
  const [editingTitle, setEditingTitle] = useState(false);
  const [titleDraft, setTitleDraft] = useState("");
  const [savingTitle, setSavingTitle] = useState(false);
  const titleInputRef = useRef<HTMLInputElement>(null);
  const [titleHistory, setTitleHistory] = useState<string[]>([]);
  const [historyIndex, setHistoryIndex] = useState(-1);
  /** 与 AI 首页会话标题总结同源：调 /v1/chat/completions（不传 session_id） */
  const [summarizeTitleModel, setSummarizeTitleModel] = useState<string | null>(null);
  const [workspaceTitleGenBusy, setWorkspaceTitleGenBusy] = useState(false);
  const workspaceTitleGenBusyRef = useRef(false);
  const [activePlanStep, setActivePlanStep] = useState<{ id: string; title: string } | null>(null);

  const rawCurrentTab = selectedId ? (tabByWorkspaceId[selectedId] ?? "overview") : "overview";
  const currentTab: WorkspaceTab = rawCurrentTab === "runs" ? "workflow" : rawCurrentTab;
  const setCurrentTab = (newTab: WorkspaceTab) => {
    if (selectedId) {
      setTabByWorkspaceId((prev) => ({ ...prev, [selectedId]: newTab }));
    }
  };
  const setTasksCollapsed = useCallback((collapsed: boolean) => {
    setWorkspaceTasksCollapsed(collapsed);
    persistWorkspaceTasksCollapsed(collapsed);
  }, []);

  useEffect(() => {
    setActivePlanStep(null);
  }, [selectedId]);

  const refreshWorkspaces = useCallback(async () => {
    setLoading(true);
    try {
      const list = await fetchTaskWorkspaces();
      setWorkspaces(list);
      if (!selectedId && list[0]) {
        setSelectedId(list[0].id);
        persistCurrentWorkspaceId(list[0].id);
      }
    } finally {
      setLoading(false);
    }
  }, [selectedId]);

  /** 从 AI 首页跳转 `?ws=` 打开对应任务工作区（读一次后去掉 query，避免分享脏 URL） */
  useEffect(() => {
    if (!wsFromUrl) return;
    setSelectedId(wsFromUrl);
    persistCurrentWorkspaceId(wsFromUrl);
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev);
      next.delete("ws");
      return next;
    }, { replace: true });
  }, [wsFromUrl, setSearchParams]);

  useEffect(() => {
    void refreshWorkspaces();
  }, [refreshWorkspaces]);

  useEffect(() => {
    if (!selectedId) {
      setLedger(null);
      setLedgerLoading(false);
      return;
    }
    const loadId = selectedId;
    let alive = true;
    setLedgerLoading(true);
    setLedger(null);
    fetchWorkspaceLedger(loadId)
      .then((payload) => {
        if (!payload || !alive || payload.workspace.id !== loadId) return;
        setLedger(payload);
      })
      .finally(() => {
        if (alive) setLedgerLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [selectedId]);

  useEffect(() => {
    setUndoMenuOpen(false);
  }, [selectedId]);

  useEffect(() => {
    void fetchModelId().then(setSummarizeTitleModel).catch(() => setSummarizeTitleModel(null));
  }, []);

  const selectedWorkspace =
    ledger?.workspace?.id === selectedId
      ? ledger.workspace
      : workspaces.find((item) => item.id === selectedId) ?? null;

  const undoStackRaw =
    ledger?.workspace?.id === selectedId ? ledger.workspace.metadata?.["_undo_stack"] : undefined;
  const undoDepth = Array.isArray(undoStackRaw) ? undoStackRaw.length : 0;

  const selectWorkspace = (id: string) => {
    setSelectedId(id);
    persistCurrentWorkspaceId(id);
  };

  const handleDeleteWorkspace = async (id: string) => {
    if (
      typeof window !== "undefined" &&
      !window.confirm("Delete this task workspace? It will be removed from the list (historical run records are kept).")
    ) {
      return;
    }
    setDeletingWorkspaceId(id);
    try {
      await deleteTaskWorkspace(id);
      const nextList = workspaces.filter((w) => w.id !== id);
      setWorkspaces(nextList);
      setTabByWorkspaceId((prev) => {
        const next = { ...prev };
        delete next[id];
        return next;
      });
      if (selectedId === id) {
        const first = nextList[0];
        setSelectedId(first?.id ?? "");
        persistCurrentWorkspaceId(first?.id ?? "");
        setLedger(null);
      }
      toast("Task deleted", "ok");
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
    } finally {
      setDeletingWorkspaceId(null);
    }
  };

  const handleCreate = async (payload: { title?: string; goal: string }) => {
    setCreateBusy(true);
    try {
      const created = await createTaskWorkspace(payload);
      setWorkspaces((items) => [created, ...items.filter((item) => item.id !== created.id)]);
      setSelectedId(created.id);
      persistCurrentWorkspaceId(created.id);
      setShowCreate(false);
      setTabByWorkspaceId((prev) => ({ ...prev, [created.id]: "overview" }));
      toast("Task workspace created", "ok");
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
    } finally {
      setCreateBusy(false);
    }
  };

  const refreshSelected = async () => {
    if (!selectedId) return;
    const payload = await fetchWorkspaceLedger(selectedId);
    setLedger(payload);
    void refreshWorkspaces();
  };

  const handlePatchGoal = async (newGoal: string) => {
    if (!selectedId) return;
    try {
      const updated = await patchTaskWorkspace(selectedId, { user_input: newGoal, goal: newGoal });
      setLedger((prev) => prev ? { ...prev, workspace: updated } : prev);
      setWorkspaces((prev) => prev.map((w) => w.id === selectedId ? updated : w));
      toast("Task description updated", "ok");
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
      throw e;
    }
  };

  const handlePatchTitle = async (
    newTitle: string,
    opts?: {
      workspaceId?: string;
      successToast?: string | false;
      successToastKind?: "ok" | "info" | "err";
    },
  ) => {
    const targetId = opts?.workspaceId ?? selectedId;
    if (!targetId) return;
    setSavingTitle(true);
    try {
      const updated = await patchTaskWorkspace(targetId, { title: newTitle });
      setLedger((prev) =>
        prev && prev.workspace.id === targetId ? { ...prev, workspace: updated } : prev,
      );
      setWorkspaces((prev) => prev.map((w) => (w.id === targetId ? updated : w)));
      setTitleHistory((prev) => {
        const next = [newTitle, ...prev.filter((t) => t !== newTitle)].slice(0, 20);
        return next;
      });
      if (targetId === selectedId) {
        setEditingTitle(false);
        setHistoryIndex(-1);
      }
      const msg =
        opts?.successToast === false ? null : (opts?.successToast ?? "Task name updated");
      if (typeof msg === "string" && msg.trim()) {
        toast(msg, opts?.successToastKind ?? "ok");
      }
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
    } finally {
      setSavingTitle(false);
    }
  };

  const runSummarizeWorkspaceTitle = async () => {
    if (!selectedWorkspace || !selectedId) return;
    if (workspaceTitleGenBusyRef.current) return;
    const transcript = buildWorkspaceTitleTranscript(selectedWorkspace, ledger, selectedId).trim();
    const goalHead = String(selectedWorkspace.goal ?? "").trim().slice(0, 48);
    const fallbackRaw =
      goalHead ||
      workspaceListLabel(selectedWorkspace).slice(0, 48) ||
      "Task";
    const fallback = fallbackRaw.trim().length >= 2 ? fallbackRaw.trim().slice(0, 48) : "Task";

    workspaceTitleGenBusyRef.current = true;
    setWorkspaceTitleGenBusy(true);
    try {
      if (transcript.length < 8) {
        await handlePatchTitle(fallback, {
          successToast: "Task content is short; used semantic excerpt as title",
          successToastKind: "info",
        });
        return;
      }
      if (!summarizeTitleModel) {
        await handlePatchTitle(fallback, {
          successToast: "No available model; used task description excerpt as title",
          successToastKind: "info",
        });
        return;
      }
      try {
        const title = await generateTaskWorkspaceTitle(summarizeTitleModel, transcript);
        if (title) {
          await handlePatchTitle(title, { successToast: "Generated title from task content" });
          return;
        }
      } catch {
        /* fall through */
      }
      await handlePatchTitle(fallback, {
        successToast: "Summarization not completed; used task description excerpt as title",
        successToastKind: "info",
      });
    } finally {
      workspaceTitleGenBusyRef.current = false;
      setWorkspaceTitleGenBusy(false);
    }
  };

  const startEditTitle = () => {
    if (!selectedWorkspace) return;
    setTitleDraft(workspaceListLabel(selectedWorkspace));
    setEditingTitle(true);
    setHistoryIndex(-1);
    setTimeout(() => titleInputRef.current?.select(), 0);
  };

  const saveTitle = () => {
    const val = titleDraft.trim();
    if (!val) {
      cancelEditTitle();
      return;
    }
    void handlePatchTitle(val);
  };

  const cancelEditTitle = () => { setEditingTitle(false); setHistoryIndex(-1); };

  const handleContext = async (refId: string, action: "confirm" | "reject") => {
    if (!selectedId) return;
    setBusyRefId(refId);
    try {
      if (action === "confirm") await confirmWorkspaceContext(selectedId, [refId]);
      else await rejectWorkspaceContext(selectedId, [refId]);
      await refreshSelected();
      toast(action === "confirm" ? "Context confirmed" : "Context rejected", "ok");
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
    } finally {
      setBusyRefId(null);
    }
  };

  const handleToggleTodo = async (todo: TaskWorkspaceTodo) => {
    if (!selectedId) return;
    const done = ["done", "completed", "success"].includes(todo.status || "");
    setBusyTodoId(todo.id);
    try {
      await updateWorkspaceTodo(selectedId, todo.id, { status: done ? "pending" : "done" });
      await refreshSelected();
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
    } finally {
      setBusyTodoId(null);
    }
  };

  const handleDeleteTodo = async (todoId: string) => {
    if (!selectedId) return;
    setBusyTodoId(todoId);
    try {
      await deleteWorkspaceTodo(selectedId, todoId);
      await refreshSelected();
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
    } finally {
      setBusyTodoId(null);
    }
  };

  const startEditTodo = (todo: TaskWorkspaceTodo) => {
    setEditingTodoId(todo.id);
    setEditTitle(todo.title);
  };

  const saveEditTodo = async (todo: TaskWorkspaceTodo) => {
    if (!selectedId || !editTitle.trim()) return;
    setBusyTodoId(todo.id);
    try {
      await updateWorkspaceTodo(selectedId, todo.id, { title: editTitle.trim() });
      await refreshSelected();
      setEditingTodoId(null);
      setEditTitle("");
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
    } finally {
      setBusyTodoId(null);
    }
  };

  const cancelEditTodo = () => {
    setEditingTodoId(null);
    setEditTitle("");
  };

  const handleGeneratePlan = async () => {
    if (!selectedId) return;
    setGeneratingPlan(true);
    try {
      await generateWorkspacePlan(selectedId);
      await refreshSelected();
      toast("Plan generated. Confirm before execution.", "ok");
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
    } finally {
      setGeneratingPlan(false);
    }
  };

  const openUndoMenu = useCallback(async () => {
    if (!selectedId || undoDepth === 0) return;
    setUndoMenuOpen(true);
    setUndoHistoryLoading(true);
    try {
      const items = await fetchWorkspaceUndoHistory(selectedId);
      setUndoHistory(items);
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
      setUndoMenuOpen(false);
    } finally {
      setUndoHistoryLoading(false);
    }
  }, [selectedId, undoDepth]);

  const handleUndoSteps = async (stepsBack: number, label: string) => {
    if (!selectedId) return;
    setUndoBusy(true);
    try {
      await undoWorkspace(selectedId, stepsBack);
      await refreshSelected();
      toast(`Restored to the state before "${label}"`, "ok");
      setUndoMenuOpen(false);
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), "err");
    } finally {
      setUndoBusy(false);
    }
  };

  return (
    <>
      <div className="typeless-page-wide flex flex-col gap-4">
      <div className={`${WS_PAGE_SHELL} flex flex-col gap-4 p-4 md:p-6`}>
      <header className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
        <div>
          <h1 className="typeless-heading mt-2 text-[34px] md:text-[42px]">UniFlo Flow</h1>
        </div>
        <div className="flex flex-wrap gap-2">

          <button type="button" className="btn-brand" onClick={() => setShowCreate(true)}>
            New Task
          </button>
        </div>
      </header>

      {showCreate && (
        <CreateWorkspacePanel
          busy={createBusy}
          onCancel={() => setShowCreate(false)}
          onCreate={(payload) => void handleCreate(payload)}
        />
      )}

      {loading && workspaces.length === 0 ? (
        <div className={`${WS_CARD_LOOSE} text-center text-sm text-ink-muted`}>
          Loading workspace...
        </div>
      ) : workspaces.length === 0 ? (
        <WorkspaceEmptyState onCreate={() => setShowCreate(true)} />
      ) : (
        <div
          className={[
            "grid min-h-[620px] gap-4 transition-[grid-template-columns] duration-200",
            workspaceTasksCollapsed
              ? "lg:grid-cols-[56px_minmax(0,1fr)]"
              : "lg:grid-cols-[280px_minmax(0,1fr)]",
          ].join(" ")}
        >
          <aside className={workspaceTasksCollapsed ? "typeless-panel flex items-start justify-center p-2" : WS_ASIDE}>
            {workspaceTasksCollapsed ? (
              <button
                type="button"
                className="flex h-10 w-10 items-center justify-center rounded-xl border border-warmBorder/80 text-base font-semibold text-[#24368f] transition hover:border-[#24368f]/45 hover:bg-[#24368f]/5 dark:border-warmBorder/25 dark:text-goldNight-bright"
                onClick={() => setTasksCollapsed(false)}
                title="Expand tasks sidebar"
                aria-label="Expand tasks sidebar"
              >
                ▶
              </button>
            ) : (
              <>
                <div className="mb-3 flex items-center justify-between gap-2 px-1">
                  <div className="flex min-w-0 items-center gap-2">
                    <button
                      type="button"
                      className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg text-xs font-semibold text-[#24368f] transition hover:bg-[#24368f]/5 dark:text-goldNight-bright"
                      onClick={() => setTasksCollapsed(true)}
                      title="Collapse tasks sidebar"
                      aria-label="Collapse tasks sidebar"
                    >
                      ◀
                    </button>
                    <h2 className="text-sm font-semibold text-ink dark:text-onDark">Tasks</h2>
                  </div>
                  <button type="button" className="text-xs font-semibold text-[#24368f] hover:underline" onClick={() => void refreshWorkspaces()}>
                    Refresh
                  </button>
                </div>
              <WorkspaceList
                workspaces={workspaces}
                selectedId={selectedId}
                onSelect={selectWorkspace}
                onDelete={(wId) => void handleDeleteWorkspace(wId)}
                deletingId={deletingWorkspaceId}
                onRename={(wId, t) => void handlePatchTitle(t, { workspaceId: wId })}
              />
              </>
            )}
          </aside>

          <main className="min-w-0">
            {!selectedWorkspace ? (
              <WorkspaceEmptyState onCreate={() => setShowCreate(true)} />
            ) : (
              <div className="space-y-4">
                <section className={WS_CARD}>
                  <div className="flex flex-col gap-4">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        {editingTitle ? (
                          <input
                            ref={titleInputRef}
                            value={titleDraft}
                            onChange={(e) => setTitleDraft(e.target.value)}
                            onKeyDown={(e) => {
                              if (e.nativeEvent.isComposing) return;
                              if (e.key === "Enter") { e.preventDefault(); saveTitle(); }
                              else if (e.key === "Escape") cancelEditTitle();
                              else if (e.key === "ArrowUp") {
                                if (titleHistory.length === 0) return;
                                const next = Math.min(historyIndex + 1, titleHistory.length - 1);
                                setHistoryIndex(next);
                                setTitleDraft(titleHistory[next]);
                                e.preventDefault();
                              } else if (e.key === "ArrowDown") {
                                if (historyIndex <= 0) {
                                  setHistoryIndex(-1);
                                  setTitleDraft(selectedWorkspace ? workspaceListLabel(selectedWorkspace) : "");
                                  return;
                                }
                                const next = historyIndex - 1;
                                setHistoryIndex(next);
                                setTitleDraft(titleHistory[next]);
                                e.preventDefault();
                              }
                            }}
                            onBlur={saveTitle}
                            className="text-xl font-bold text-ink dark:text-onDark bg-transparent border-b-2 border-[#24368f]/50 focus:outline-none focus:ring-0 px-1"
                            disabled={savingTitle}
                          />
                        ) : (
                          <div className="flex items-center gap-1.5 group/title">
                            <h2
                              className="text-xl font-bold text-ink dark:text-onDark cursor-pointer hover:underline decoration-[#24368f]/50"
                              onClick={startEditTitle}
                              title="Click to edit task name"
                            >
                              {workspaceListLabel(selectedWorkspace)}
                            </h2>
                            <button
                              type="button"
                              onClick={startEditTitle}
                              className="opacity-0 group-hover/title:opacity-100 p-0.5 rounded hover:bg-warmBorder/50 transition-opacity"
                              title="Edit task name"
                            >
                              <svg className="w-3.5 h-3.5 text-ink-muted" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                                <path strokeLinecap="round" strokeLinejoin="round" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                              </svg>
                            </button>
                          </div>
                        )}
                        {!editingTitle ? (
                          <button
                            type="button"
                            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-warmBorder bg-[rgba(255,250,246,0.30)] text-[15px] leading-none transition hover:border-[#24368f]/40 hover:bg-[rgba(255,250,246,0.26)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#24368f]/30 disabled:cursor-not-allowed disabled:opacity-45 dark:border-night-border dark:bg-night-soft dark:hover:bg-night-highlight"
                            title={
                              summarizeTitleModel
                                ? "Generate title from current task goal, plan, and todos"
                                : "Requires an available model in uniflo serve; otherwise semantic excerpt is used as title"
                            }
                            aria-label="Auto-generate title from task content"
                            disabled={workspaceTitleGenBusy || savingTitle}
                            onClick={() => void runSummarizeWorkspaceTitle()}
                          >
                            {workspaceTitleGenBusy ? "…" : "✨"}
                          </button>
                        ) : null}
                        <span className={`rounded-full border px-2 py-1 text-xs ${statusClass(selectedWorkspace.status)}`}>
                          {statusLabel(selectedWorkspace.status)}
                        </span>
                      </div>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      {TABS.map((item) => (
                        <button
                          key={item.id}
                          type="button"
                          onClick={() => setCurrentTab(item.id)}
                          className={[
                            "whitespace-nowrap px-3 py-2 text-sm font-semibold",
                            currentTab === item.id
                              ? "typeless-tab-active"
                              : "typeless-tab",
                          ].join(" ")}
                        >
                          {item.label}
                        </button>
                      ))}
                      <div className="relative">
                        <button
                          type="button"
                          disabled={undoBusy || undoDepth === 0 || ledgerLoading}
                          onClick={() => {
                            if (undoMenuOpen) setUndoMenuOpen(false);
                            else void openUndoMenu();
                          }}
                          title="Choose the operation to restore to the state before it (local changes after it will be undone). Up to about 25 records are kept."
                          className="rounded-lg border border-warmBorder/80 bg-transparent px-3 py-2 text-sm font-semibold text-ink-muted transition hover:border-[#24368f]/45 hover:text-ink disabled:opacity-40 dark:border-warmBorder/32 dark:text-onDark/70 dark:hover:bg-white/[0.04]"
                        >
                          {undoBusy ? "Undoing..." : `Undo${undoDepth > 0 ? ` (${undoDepth})` : ""}`}
                        </button>
                        {undoMenuOpen && (
                          <div className="absolute right-0 z-30 mt-1 w-[min(92vw,22rem)] rounded-card border border-warmBorder/80 bg-[rgba(255,250,246,0.34)] p-2 shadow-xl backdrop-blur-md dark:border-warmBorder/25 dark:bg-[rgba(36,34,30,0.94)]">
                            <p className="mb-2 px-1 text-xs leading-relaxed text-ink-muted">
                              Click a record to restore the workspace to the state <strong>before that operation</strong> (changes after it will also be undone).
                            </p>
                            {undoHistoryLoading ? (
                              <div className="px-2 py-4 text-center text-sm text-ink-muted">Loading...</div>
                            ) : undoHistory.length === 0 ? (
                              <div className="px-2 py-4 text-center text-sm text-ink-muted">No undo records</div>
                            ) : (
                              <ul className="max-h-64 overflow-y-auto">
                                {undoHistory.map((item) => (
                                  <li key={`${item.steps_back}-${item.at ?? ""}`}>
                                    <button
                                      type="button"
                                      disabled={undoBusy}
                                      onClick={() => void handleUndoSteps(item.steps_back, item.label)}
                                      className="mb-1 flex w-full flex-col items-start rounded-md px-2 py-2 text-left text-sm hover:bg-[rgba(255,250,246,0.30)] dark:hover:bg-night-soft"
                                    >
                                      <span className="font-medium text-ink dark:text-onDark">{item.label}</span>
                                      <span className="text-xs text-ink-muted">{formatUndoAt(item.at)}</span>
                                    </button>
                                  </li>
                                ))}
                              </ul>
                            )}
                            <button
                              type="button"
                              className="mt-1 w-full rounded-md px-2 py-1.5 text-xs text-ink-muted hover:bg-[rgba(255,250,246,0.30)] dark:hover:bg-night-soft"
                              onClick={() => setUndoMenuOpen(false)}
                            >
                              Close
                            </button>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                </section>

                {ledgerLoading && !ledger ? (
                  <div className={`${WS_CARD_LOOSE} text-center text-sm text-ink-muted`}>
                    Loading details...
                  </div>
                ) : !ledger ? (
                  <div className="rounded-lg border border-danger/30 bg-danger/5 p-4 text-sm text-danger">
                    Failed to load task workspace details.
                  </div>
                ) : (
                  <>
                    {currentTab === "overview" && <OverviewPanel ledger={ledger} onPatchGoal={handlePatchGoal} />}
                    {currentTab === "context" && (
                      <ContextPanel
                        ledger={ledger}
                        busyRefId={busyRefId}
                        onConfirm={(id) => void handleContext(id, "confirm")}
                        onReject={(id) => void handleContext(id, "reject")}
                        onContextAdded={() => void refreshSelected()}
                        onOpenFiles={() => setCurrentTab("files")}
                        toast={toast}
                      />
                    )}
                    {currentTab === "workflow" && (
                      <div className="space-y-4">
                        <WorkflowPanel
                          workspaceId={ledger.workspace.id}
                          toast={toast}
                          studioSummary={{
                            todoCount: ledger.workspace.todos.length,
                            workflowCount: planSteps(ledger.workspace).length,
                            runCount: ledger.runs.length,
                          }}
                          activePlanStep={activePlanStep}
                          planStepRefs={planSteps(ledger.workspace).map((step, index) => ({
                            id: String(step.id ?? index),
                            title: String(step.name ?? step.id ?? `Step ${index + 1}`),
                            status: String(step.workflow_status ?? ""),
                            kind: String(step.kind ?? ""),
                            expectedOutput: String(step.expected_output ?? step.description ?? ""),
                          }))}
                          planLayer={
                            <PlanPanel
                              variant="canvasLayer"
                              workspace={ledger.workspace}
                              activeStepId={activePlanStep?.id}
                              onFocusPlanStep={setActivePlanStep}
                              busyTodoId={busyTodoId}
                              editingTodoId={editingTodoId}
                              editTitle={editTitle}
                              setEditTitle={setEditTitle}
                              onToggleTodo={(todo) => void handleToggleTodo(todo)}
                              onDeleteTodo={(id) => void handleDeleteTodo(id)}
                              onStartEditTodo={startEditTodo}
                              onSaveEditTodo={(todo) => void saveEditTodo(todo)}
                              onCancelEditTodo={cancelEditTodo}
                              generatingPlan={generatingPlan}
                              onGeneratePlan={() => void handleGeneratePlan()}
                              onRefresh={() => refreshSelected()}
                              toast={toast}
                            />
                          }
                        />

                        <details className="typeless-panel p-4">
                          <summary className="cursor-pointer text-sm font-semibold text-ink dark:text-onDark">
                            Run History
                            <span className="ml-2 text-xs font-normal text-ink-muted">
                              {ledger.runs.length} records
                            </span>
                          </summary>
                          <div className="mt-4">
                            <RunsPanel ledger={ledger} />
                          </div>
                        </details>
                      </div>
                    )}
                    {currentTab === "files" && (
                      <FilesPanel
                        workspaceId={ledger.workspace.id}
                        onContextAdded={() => void refreshSelected()}
                        toast={toast}
                      />
                    )}
                  </>
                )}
              </div>
            )}
          </main>
        </div>
      )}
    </div>
    </div>

    {selectedWorkspace ? (
      <WorkspaceChatPanel
        key={selectedId ?? selectedWorkspace.id}
        workspaceId={selectedWorkspace.id}
        open={chatOpen}
        onClose={() => setChatOpen(false)}
        toast={toast}
      />
    ) : null}

    <button
      type="button"
      className={`fixed right-4 bottom-4 z-[60] flex h-12 w-12 items-center justify-center rounded-full shadow-lg transition-all ${
        chatOpen
          ? "scale-0 opacity-0 pointer-events-none"
          : "bg-[#2436bd] text-white hover:scale-105 hover:shadow-xl active:scale-95"
      }`}
      onClick={() => setChatOpen(true)}
      title="Open workspace assistant"
    >
      <BrandLogoAnimated tone="onBrand" size={26} className="h-[26px] w-[26px]" />
    </button>
    </>
  );
}
