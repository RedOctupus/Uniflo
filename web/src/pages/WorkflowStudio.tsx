import { useCallback, useEffect, useMemo, useRef, useState, type CSSProperties, type MouseEvent, type ReactNode } from "react";
import {
  confirmWorkflowPlan,
  createWorkflowPlan,
  createWorkflowRun,
  fetchWorkflowRun,
  fetchWorkflowPlans,
  fetchWorkflowRuns,
  resumeWorkflowRun,
  runWorkflowStep,
  updateWorkflowPlan,
  type WorkflowPlan,
  type WorkflowRun,
  type WorkflowStep,
  type WorkflowStepRun,
  type WorkflowTraceEvent,
} from "@/lib/api";
import { markdownToHtml } from "@/lib/markdown";
import {
  canvasToWorkflowPlan,
  createCanvasNode,
  deleteCanvasSelection,
  detectWorkflowCycle,
  planToCanvas,
  type WorkflowCanvasData,
  type WorkflowCanvasEdge,
  type WorkflowCanvasNode,
} from "@/lib/workflowCanvas";

type Toast = (message: string, tone?: "ok" | "err" | "info") => void;
type StudioView = "canvas" | "run";
type Selection = { type: "node" | "edge"; id: string } | null;
type FloatingPanelId = "modules" | "plan" | "properties";
type FloatingPanelPositions = Partial<Record<FloatingPanelId, { x: number; y: number }>>;

const PANEL =
  "rounded-[18px] border border-white/55 bg-white/36 shadow-[0_24px_70px_rgba(70,54,95,0.12),inset_0_1px_0_rgba(255,255,255,0.62)] backdrop-blur-xl dark:border-white/[0.08] dark:bg-white/[0.055] dark:shadow-[0_24px_70px_rgba(0,0,0,0.32),inset_0_1px_0_rgba(255,255,255,0.06)]";
const COLLAPSED_PANEL_BUTTON =
  "group relative flex h-7 w-7 cursor-move items-center justify-center rounded-[10px] border border-white/70 bg-[rgba(255,250,246,0.82)] text-sm font-semibold text-[#24368f] shadow-[0_10px_24px_rgba(36,54,143,0.20)] backdrop-blur-xl transition hover:scale-105 hover:bg-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#24368f]/35 dark:border-white/15 dark:bg-[#171625]/86 dark:text-goldNight-bright";
const TERMINAL_STATUSES = new Set(["completed", "failed", "cancelled", "blocked"]);
const STEP_KINDS: Array<{ kind: WorkflowStep["kind"]; label: string; text: string }> = [
  { kind: "agent", label: "Agent", text: "LLM 推理与执行" },
  { kind: "tool", label: "Tool", text: "工具调用节点" },
  { kind: "skill", label: "Skill", text: "复用技能节点" },
  { kind: "human", label: "Human", text: "等待人工输入" },
  { kind: "reflection", label: "Reflection", text: "总结与教学反思" },
];

function Markdown({ content, className = "" }: { content: string; className?: string }) {
  return (
    <div
      className={`prose-md max-w-none overflow-hidden ${className}`}
      // content comes from local LLM, not user-controlled external input
      // eslint-disable-next-line react/no-danger
      dangerouslySetInnerHTML={{ __html: markdownToHtml(content) }}
    />
  );
}

function statusTone(status: string): string {
  if (["confirmed", "completed", "succeeded"].includes(status))
    return "border-success/30 bg-success/10 text-success";
  if (["failed", "blocked", "waiting_user"].includes(status))
    return "border-danger/30 bg-danger/10 text-danger";
  if (status === "running")
    return "border-[#24368f]/30 bg-[rgba(36,54,143,0.08)] text-[#24368f]";
  return "border-warmBorder bg-[rgba(255,250,246,0.42)] text-ink-muted";
}

function stepRunFor(step: WorkflowStep, run: WorkflowRun | null): WorkflowStepRun | undefined {
  return run?.step_runs.find((s) => s.step_id === step.id);
}

function stepRunForNode(nodeId: string, run: WorkflowRun | null): WorkflowStepRun | undefined {
  return run?.step_runs.find((s) => s.step_id === nodeId);
}

function nextRunnableStep(plan: WorkflowPlan | null, run: WorkflowRun | null): WorkflowStep | null {
  if (!plan || !run) return null;
  return plan.steps.find((s) => stepRunFor(s, run)?.status !== "completed") ?? null;
}

function learningOutcome(run: WorkflowRun | null): string | null {
  if (!run || run.status !== "completed") return null;
  const out = run.outputs as Record<string, unknown>;
  const val = out?.learning_summary ?? out?.demo_result ?? run.final_output ?? null;
  return val != null ? String(val) : null;
}

function summarizeText(value: string, limit = 180): string {
  const compact = value.replace(/\s+/g, " ").trim();
  return compact.length > limit ? `${compact.slice(0, limit)}...` : compact;
}

function formatTraceTime(value?: string): string {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

function traceLabel(type?: string): string {
  const labels: Record<string, string> = {
    workflow_run_created: "Run created",
    workflow_step_started: "Step started",
    workflow_step_completed: "Step completed",
    workflow_step_failed: "Step failed",
    workflow_step_blocked: "Step blocked",
    workflow_step_waiting_user: "Waiting for input",
    workflow_run_completed: "Run completed",
  };
  return labels[type || ""] || type || "Trace event";
}

function traceDetail(event: WorkflowTraceEvent): string {
  const data = event.data ?? event.details;
  if (!data || typeof data !== "object") return "";
  const record = data as Record<string, unknown>;
  const parts = [
    typeof record.step_id === "string" ? record.step_id : "",
    typeof record.kind === "string" ? record.kind : "",
    typeof record.name === "string" ? record.name : "",
    typeof record.error === "string" ? record.error : "",
  ].filter(Boolean);
  return parts.join(" · ");
}

function traceStepId(event: WorkflowTraceEvent): string {
  const data = event.data ?? event.details;
  if (!data || typeof data !== "object") return "";
  const record = data as Record<string, unknown>;
  return typeof record.step_id === "string" ? record.step_id : "";
}

function traceOutput(event: WorkflowTraceEvent): string {
  const data = event.data ?? event.details;
  if (!data || typeof data !== "object") return "";
  const record = data as Record<string, unknown>;
  return typeof record.output === "string" ? record.output : "";
}

function agentLabPlan(): Record<string, unknown> {
  return {
    id: `wf_agent_lab_${Date.now()}`,
    title: "Agent Lab 教学实验",
    goal: "让学生观察 Agent 如何把自然语言任务拆成计划、调用工具、沉淀输出并反思。",
    scenario: "education.agent_lab",
    status: "draft",
    variables: { audience: "AI 专业学生", lesson: "Agent planning and workflow execution" },
    created_from: { source: "workflow_studio_preset" },
    steps: [
      {
        id: "understand_task",
        kind: "agent",
        name: "理解任务与约束",
        input: "读取学生输入的任务目标，拆出背景、约束、可交付物。",
        expected_output: "结构化任务理解摘要。",
        output_key: "task_brief",
        teaching_note: "观察 Agent 如何把自然语言转成可执行上下文。",
      },
      {
        id: "design_plan",
        kind: "reflection",
        name: "生成可解释计划",
        input: "基于 task_brief 设计 3 到 5 个可执行步骤。",
        expected_output: "带依赖和预期产出的步骤计划。",
        depends_on: ["understand_task"],
        output_key: "explainable_plan",
        teaching_note: "观察计划、依赖、输出键如何降低复杂任务的不确定性。",
      },
      {
        id: "execute_demo",
        kind: "agent",
        name: "执行一个示例步骤",
        input: "选择计划中最适合演示的一步，调用可用能力完成它。",
        expected_output: "示例执行结果与证据。",
        depends_on: ["design_plan"],
        output_key: "demo_result",
        teaching_note: "观察 Agent 执行时如何使用上下文、工具和中间输出。",
      },
      {
        id: "learning_reflection",
        kind: "reflection",
        name: "生成学习总结",
        input: "整合前序输出，解释本次运行体现的 Agent 概念。",
        expected_output: "学习总结 + 关键概念解释。",
        depends_on: ["execute_demo"],
        output_key: "learning_summary",
        teaching_note: "把执行轨迹转成学生能复述的知识点。",
      },
    ],
  };
}

function blankPlan(): Record<string, unknown> {
  const first = createCanvasNode("agent", 84, 88);
  return {
    id: `wf_canvas_${Date.now()}`,
    title: "自定义画板工作流",
    goal: "通过拖拽模块和连线，自定义一个可执行的教学工作流。",
    scenario: "education.agent_lab",
    status: "draft",
    variables: { audience: "AI 专业学生" },
    created_from: { source: "workflow_canvas_blank" },
    canvas: { nodes: [{ id: first.id, x: first.x, y: first.y, width: first.width, height: first.height }], edges: [] },
    steps: [
      {
        id: first.id,
        kind: first.kind,
        name: first.title,
        input: first.input,
        expected_output: first.expectedOutput,
        output_key: first.outputKey,
        teaching_note: first.teachingNote,
      },
    ],
  };
}

function nodeCenter(node: WorkflowCanvasNode, side: "left" | "right") {
  return {
    x: side === "left" ? node.x : node.x + node.width,
    y: node.y + node.height / 2,
  };
}

function planGhostPosition(index: number) {
  const col = index % 3;
  const row = Math.floor(index / 3);
  return { x: 330 + col * 250, y: 250 + row * 150, width: 220, height: 112 };
}

function selectedEdge(edges: WorkflowCanvasEdge[], selection: Selection): WorkflowCanvasEdge | null {
  if (!selection || selection.type !== "edge") return null;
  return edges.find((edge) => edge.id === selection.id) ?? null;
}

function CollapsedPanelButton({
  icon,
  label,
  tooltipSide = "right",
  onOpen,
}: {
  icon: string;
  label: string;
  tooltipSide?: "left" | "right";
  onOpen: () => void;
}) {
  const tooltipClass =
    tooltipSide === "left"
      ? "right-full mr-2"
      : "left-full ml-2";
  return (
    <button
      type="button"
      data-panel-drag-handle
      onClick={onOpen}
      className={COLLAPSED_PANEL_BUTTON}
      title={label}
      aria-label={label}
    >
      <span aria-hidden>{icon}</span>
      <span
        className={`pointer-events-none absolute top-1/2 z-20 -translate-y-1/2 whitespace-nowrap rounded-[8px] border border-white/70 bg-[rgba(255,250,246,0.94)] px-2 py-1 text-[11px] font-semibold text-ink opacity-0 shadow-lg backdrop-blur transition group-hover:opacity-100 dark:border-white/15 dark:bg-[#171625]/92 dark:text-onDark ${tooltipClass}`}
      >
        {label}
      </span>
    </button>
  );
}

function Field({
  label,
  value,
  onChange,
  textarea = false,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  textarea?: boolean;
}) {
  return (
    <label className="block">
      <span className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.14em] text-ink-muted">
        {label}
      </span>
      {textarea ? (
        <textarea
          rows={3}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          className="w-full resize-none rounded-[10px] border border-warmBorder bg-white/45 px-3 py-2 text-xs leading-5 text-ink outline-none transition focus:border-[#24368f]/40 focus:ring-2 focus:ring-[#24368f]/10 dark:bg-white/[0.04] dark:text-onDark"
        />
      ) : (
        <input
          value={value}
          onChange={(event) => onChange(event.target.value)}
          className="w-full rounded-[10px] border border-warmBorder bg-white/45 px-3 py-2 text-xs text-ink outline-none transition focus:border-[#24368f]/40 focus:ring-2 focus:ring-[#24368f]/10 dark:bg-white/[0.04] dark:text-onDark"
        />
      )}
    </label>
  );
}

type WorkflowPanelProps = {
  toast: Toast;
  workspaceId?: string;
  planLayer?: ReactNode;
  activePlanStep?: { id: string; title: string } | null;
  planStepRefs?: Array<{ id: string; title: string; status?: string; kind?: string; expectedOutput?: string }>;
  studioSummary?: { todoCount: number; workflowCount: number; runCount: number };
};

export function WorkflowPanel({
  toast,
  workspaceId,
  planLayer,
  activePlanStep,
  planStepRefs = [],
  studioSummary,
}: WorkflowPanelProps) {
  const canvasRef = useRef<HTMLDivElement | null>(null);
  const floatHostRef = useRef<HTMLDivElement | null>(null);
  const suppressPanelClickRef = useRef(false);
  const hydratedPlanIdRef = useRef<string | null>(null);
  const [plans, setPlans] = useState<WorkflowPlan[]>([]);
  const [runs, setRuns] = useState<WorkflowRun[]>([]);
  const [selectedPlanId, setSelectedPlanId] = useState("");
  const [selectedRunId, setSelectedRunId] = useState("");
  const [goal, setGoal] = useState("给 AI 专业学生演示一个 Agent 如何规划并完成资料整理任务");
  const [busy, setBusy] = useState<string | null>(null);
  const [runningStepId, setRunningStepId] = useState<string | null>(null);
  const [view, setView] = useState<StudioView>("canvas");
  const [canvas, setCanvas] = useState<WorkflowCanvasData>({ nodes: [], edges: [] });
  const [selection, setSelection] = useState<Selection>(null);
  const [connectingFrom, setConnectingFrom] = useState<string | null>(null);
  const [dragging, setDragging] = useState<{ nodeId: string; dx: number; dy: number } | null>(null);
  const [canvasPan, setCanvasPan] = useState({ x: 0, y: 0 });
  const [canvasZoom, setCanvasZoom] = useState(1);
  const [panning, setPanning] = useState<{ startClientX: number; startClientY: number; startX: number; startY: number } | null>(null);
  const [moduleLibraryCollapsed, setModuleLibraryCollapsed] = useState(false);
  const [planPanelCollapsed, setPlanPanelCollapsed] = useState(false);
  const [propertyPanelCollapsed, setPropertyPanelCollapsed] = useState(false);
  const [floatingPanelPositions, setFloatingPanelPositions] = useState<FloatingPanelPositions>({});
  const [draggingPanel, setDraggingPanel] = useState<{
    id: FloatingPanelId;
    dx: number;
    dy: number;
    width: number;
    height: number;
    startClientX: number;
    startClientY: number;
  } | null>(null);
  const [dirty, setDirty] = useState(false);
  const [planDraft, setPlanDraft] = useState({ title: "", goal: "", scenario: "general" });
  const [traceEvents, setTraceEvents] = useState<WorkflowTraceEvent[]>([]);
  const [traceLoading, setTraceLoading] = useState(false);
  const [humanInput, setHumanInput] = useState("");
  const [hiddenPlanStepIds, setHiddenPlanStepIds] = useState<Set<string>>(new Set());
  const [nodeMenu, setNodeMenu] = useState<{ nodeId: string; x: number; y: number } | null>(null);

  const selectedPlan = useMemo(
    () => plans.find((p) => p.id === selectedPlanId) ?? plans[0] ?? null,
    [plans, selectedPlanId],
  );
  const selectCanvasPlan = useCallback((planId: string) => {
    if (!planId || planId === selectedPlanId) return;
    if (
      dirty &&
      typeof window !== "undefined" &&
      !window.confirm("当前画板还有未保存修改，切换计划会丢失这些修改。继续切换吗？")
    ) {
      return;
    }
    setSelectedPlanId(planId);
    setSelectedRunId("");
    setSelection(null);
    setConnectingFrom(null);
    setNodeMenu(null);
  }, [dirty, selectedPlanId]);
  const selectedRun = useMemo(
    () =>
      runs.find((r) => r.id === selectedRunId) ??
      runs.find((r) => r.plan_id === selectedPlan?.id) ??
      null,
    [runs, selectedRunId, selectedPlan?.id],
  );
  const selectedNode = useMemo(
    () => (selection?.type === "node" ? canvas.nodes.find((node) => node.id === selection.id) ?? null : null),
    [canvas.nodes, selection],
  );
  const nextStep = nextRunnableStep(selectedPlan, selectedRun);
  const outcome = learningOutcome(selectedRun);
  const hasCycle = detectWorkflowCycle(canvas.nodes, canvas.edges);
  const waitingStepRun = selectedRun?.step_runs.find((sr) => sr.status === "waiting_user") ?? null;
  const waitingStep = waitingStepRun
    ? selectedPlan?.steps.find((step) => step.id === waitingStepRun.step_id) ?? null
    : null;
  const showCanvasChrome = Boolean(selectedPlan && view === "canvas");
  const liveStepId = runningStepId ?? selectedRun?.step_runs.find((sr) => sr.status === "running")?.step_id ?? null;
  const liveStep = liveStepId ? selectedPlan?.steps.find((step) => step.id === liveStepId) ?? null : null;
  const shouldPollRun = Boolean(
    selectedRun?.id &&
      (busy === "step" ||
        busy === "runAll" ||
        busy === "humanInput" ||
        selectedRun.status === "running" ||
        selectedRun.step_runs.some((sr) => sr.status === "running")),
  );
  const activePlanNode = useMemo(() => {
    if (!activePlanStep) return null;
    const title = activePlanStep.title.trim().toLowerCase();
    return (
      canvas.nodes.find((node) => node.id === activePlanStep.id) ??
      canvas.nodes.find((node) => String(node.title ?? "").trim().toLowerCase() === title) ??
      null
    );
  }, [activePlanStep, canvas.nodes]);
  const mappedPlanStepNodes = useMemo(
    () =>
      planStepRefs
        .filter((step) => !hiddenPlanStepIds.has(step.id))
        .map((step, index) => {
          const normalizedTitle = step.title.trim().toLowerCase();
          const node =
            canvas.nodes.find((item) => item.id === step.id) ??
            canvas.nodes.find((item) => String(item.title ?? "").trim().toLowerCase() === normalizedTitle) ??
            null;
          return { ...step, node, index };
        })
        .filter((step) => !step.node),
    [canvas.nodes, hiddenPlanStepIds, planStepRefs],
  );
  const activePlanTarget = useMemo(() => {
    if (activePlanNode) return { id: activePlanNode.id, x: activePlanNode.x, y: activePlanNode.y, width: activePlanNode.width, height: activePlanNode.height, node: true };
    const ghost = mappedPlanStepNodes.find((step) => step.id === activePlanStep?.id);
    if (!ghost) return null;
    return { id: ghost.id, ...planGhostPosition(ghost.index), node: false };
  }, [activePlanNode, activePlanStep?.id, mappedPlanStepNodes]);

  const refresh = useCallback(async () => {
    const params = workspaceId ? { workspace_id: workspaceId } : {};
    const [nextPlans, nextRuns] = await Promise.all([fetchWorkflowPlans(params), fetchWorkflowRuns(params)]);
    setPlans(nextPlans);
    setRuns(nextRuns);
    setSelectedPlanId((prev) =>
      prev && nextPlans.some((p) => p.id === prev) ? prev : (nextPlans[0]?.id ?? ""),
    );
    setSelectedRunId((prev) => (prev && nextRuns.some((r) => r.id === prev) ? prev : ""));
  }, [workspaceId]);

  const refreshTrace = useCallback(
    async (runId: string, options?: { silent?: boolean }) => {
      if (!runId) {
        setTraceEvents([]);
        return;
      }
      if (!options?.silent) setTraceLoading(true);
      try {
        const payload = await fetchWorkflowRun(runId);
        setTraceEvents(Array.isArray(payload.trace) ? payload.trace : []);
        setRuns((prev) => prev.map((run) => (run.id === payload.run.id ? payload.run : run)));
      } catch (err) {
        toast(err instanceof Error ? err.message : String(err), "err");
      } finally {
        if (!options?.silent) setTraceLoading(false);
      }
    },
    [toast],
  );

  useEffect(() => {
    void refresh().catch((err) => toast(err instanceof Error ? err.message : String(err), "err"));
  }, [refresh, toast]);

  useEffect(() => {
    if (!selectedRun?.id) {
      setTraceEvents([]);
      setHumanInput("");
      return;
    }
    setHumanInput("");
    void refreshTrace(selectedRun.id);
  }, [refreshTrace, selectedRun?.id]);

  useEffect(() => {
    if (!selectedRun?.id || !shouldPollRun) return;
    let alive = true;
    const tick = () => {
      if (!alive) return;
      void refreshTrace(selectedRun.id, { silent: true });
    };
    tick();
    const timer = window.setInterval(tick, 1200);
    return () => {
      alive = false;
      window.clearInterval(timer);
    };
  }, [refreshTrace, selectedRun?.id, shouldPollRun]);

  useEffect(() => {
    if (!selectedPlan) {
      if (dirty) return;
      hydratedPlanIdRef.current = null;
      setCanvas({ nodes: [], edges: [] });
      setPlanDraft({ title: "", goal: "", scenario: "general" });
      return;
    }
    if (dirty && hydratedPlanIdRef.current === selectedPlan.id) return;
    hydratedPlanIdRef.current = selectedPlan.id;
    setCanvas(planToCanvas(selectedPlan));
    setPlanDraft({
      title: selectedPlan.title,
      goal: selectedPlan.goal,
      scenario: selectedPlan.scenario,
    });
    setSelection(null);
    setConnectingFrom(null);
    setHiddenPlanStepIds(new Set());
    setDirty(false);
  }, [selectedPlan?.id]);

  useEffect(() => {
    if (!draggingPanel) return;
    const onMouseMove = (event: globalThis.MouseEvent) => {
      const hostRect = floatHostRef.current?.getBoundingClientRect();
      if (!hostRect) return;
      if (Math.abs(event.clientX - draggingPanel.startClientX) > 3 || Math.abs(event.clientY - draggingPanel.startClientY) > 3) {
        suppressPanelClickRef.current = true;
      }
      setFloatingPanelPositions((prev) => ({
        ...prev,
        [draggingPanel.id]: {
          x: Math.max(8, Math.min(hostRect.width - draggingPanel.width - 8, event.clientX - hostRect.left - draggingPanel.dx)),
          y: Math.max(8, Math.min(hostRect.height - draggingPanel.height - 8, event.clientY - hostRect.top - draggingPanel.dy)),
        },
      }));
    };
    const onMouseUp = () => setDraggingPanel(null);
    window.addEventListener("mousemove", onMouseMove);
    window.addEventListener("mouseup", onMouseUp);
    return () => {
      window.removeEventListener("mousemove", onMouseMove);
      window.removeEventListener("mouseup", onMouseUp);
    };
  }, [draggingPanel]);

  useEffect(() => {
    if (!activePlanTarget) return;
    const rect = canvasRef.current?.getBoundingClientRect();
    setView("canvas");
    setSelection(activePlanTarget.node ? { type: "node", id: activePlanTarget.id } : null);
    if (!rect) return;
    setCanvasPan({
      x: rect.width / 2 - (activePlanTarget.x + activePlanTarget.width / 2) * canvasZoom,
      y: rect.height / 2 - (activePlanTarget.y + activePlanTarget.height / 2) * canvasZoom,
    });
  }, [activePlanTarget?.id]);

  const patchRun = useCallback((updated: WorkflowRun) => {
    setRuns((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
    setSelectedRunId(updated.id);
  }, []);

  const markDirty = useCallback(() => {
    setDirty(true);
    if (selectedPlan?.status === "confirmed") setSelectedRunId("");
  }, [selectedPlan?.status]);

  const createPreset = async () => {
    setBusy("preset");
    try {
      const plan = await createWorkflowPlan({
        workspace_id: workspaceId,
        plan: { ...agentLabPlan(), workspace_id: workspaceId },
      });
      await refresh();
      setSelectedPlanId(plan.id);
      setView("canvas");
      toast("Agent Lab 示例计划已创建", "ok");
    } catch (err) {
      toast(err instanceof Error ? err.message : String(err), "err");
    } finally {
      setBusy(null);
    }
  };

  const createBlank = async () => {
    setBusy("blank");
    try {
      const plan = await createWorkflowPlan({
        workspace_id: workspaceId,
        plan: { ...blankPlan(), workspace_id: workspaceId },
      });
      await refresh();
      setSelectedPlanId(plan.id);
      setView("canvas");
      toast("空白画板已创建", "ok");
    } catch (err) {
      toast(err instanceof Error ? err.message : String(err), "err");
    } finally {
      setBusy(null);
    }
  };

  const generatePlan = async () => {
    if (!goal.trim()) return;
    setBusy("generate");
    try {
      const plan = await createWorkflowPlan({
        workspace_id: workspaceId,
        title: "Agent Lab 自定义计划",
        goal: goal.trim(),
        user_input: goal.trim(),
        scenario: "education.agent_lab",
        variables: { audience: "AI 专业学生" },
      });
      await refresh();
      setSelectedPlanId(plan.id);
      setView("canvas");
      toast("教学工作流计划已生成", "ok");
    } catch (err) {
      toast(err instanceof Error ? err.message : String(err), "err");
    } finally {
      setBusy(null);
    }
  };

  const saveCanvas = async () => {
    if (!selectedPlan) return;
    if (canvas.nodes.length === 0) {
      toast("画板至少需要一个节点", "err");
      return;
    }
    if (hasCycle) {
      toast("存在循环依赖，请先删除回路连线", "err");
      return;
    }
    setBusy("save");
    try {
      const nextPlan = canvasToWorkflowPlan(
        { ...selectedPlan, title: planDraft.title, goal: planDraft.goal, scenario: planDraft.scenario },
        canvas,
      );
      const saved = await updateWorkflowPlan(selectedPlan.id, {
        title: nextPlan.title,
        goal: nextPlan.goal,
        scenario: nextPlan.scenario,
        status: "draft",
        steps: nextPlan.steps,
        variables: nextPlan.variables,
        created_from: nextPlan.created_from,
        canvas: nextPlan.canvas,
      });
      setPlans((prev) => prev.map((plan) => (plan.id === saved.id ? saved : plan)));
      setSelectedPlanId(saved.id);
      setSelectedRunId("");
      hydratedPlanIdRef.current = saved.id;
      setDirty(false);
      toast("画板已保存为 WorkflowPlan", "ok");
    } catch (err) {
      toast(err instanceof Error ? err.message : String(err), "err");
    } finally {
      setBusy(null);
    }
  };

  const confirmPlan = async () => {
    if (!selectedPlan) return;
    if (dirty) {
      toast("请先保存画板，再确认计划", "err");
      return;
    }
    setBusy("confirm");
    try {
      const plan = await confirmWorkflowPlan(selectedPlan.id);
      setPlans((prev) => prev.map((p) => (p.id === plan.id ? plan : p)));
      setSelectedPlanId(plan.id);
      toast("计划已确认", "ok");
    } catch (err) {
      toast(err instanceof Error ? err.message : String(err), "err");
    } finally {
      setBusy(null);
    }
  };

  const createRun = async () => {
    if (!selectedPlan) return;
    setBusy("run");
    try {
      const run = await createWorkflowRun({ plan_id: selectedPlan.id, workspace_id: workspaceId });
      setRuns((prev) => [...prev, run]);
      setSelectedRunId(run.id);
      setView("canvas");
      await refreshTrace(run.id);
      toast("Workflow Run 已创建", "ok");
    } catch (err) {
      toast(err instanceof Error ? err.message : String(err), "err");
    } finally {
      setBusy(null);
    }
  };

  const runNextStep = async () => {
    if (!selectedRun || !nextStep) return;
    setBusy("step");
    setRunningStepId(nextStep.id);
    setView("canvas");
    try {
      const run = await runWorkflowStep(selectedRun.id, nextStep.id);
      patchRun(run);
      await refreshTrace(run.id);
      setRunningStepId(null);
      toast("步骤执行完成", "ok");
    } catch (err) {
      toast(err instanceof Error ? err.message : String(err), "err");
      setRunningStepId(null);
    } finally {
      setBusy(null);
    }
  };

  const runAll = async () => {
    if (!selectedRun) return;
    setBusy("runAll");
    setView("canvas");
    try {
      let current = selectedRun;
      while (!TERMINAL_STATUSES.has(current.status)) {
        const nextPending = current.step_runs.find((sr) => !["completed", "failed", "blocked"].includes(sr.status));
        if (!nextPending) break;
        setRunningStepId(nextPending.step_id);
        current = await resumeWorkflowRun(current.id);
        patchRun(current);
        await refreshTrace(current.id);
      }
      setRunningStepId(null);
      toast(
        current.status === "completed" ? "所有步骤执行完成" : `执行结束：${current.status}`,
        current.status === "completed" ? "ok" : "err",
      );
    } catch (err) {
      toast(err instanceof Error ? err.message : String(err), "err");
      setRunningStepId(null);
    } finally {
      setBusy(null);
    }
  };

  const submitHumanInput = async () => {
    if (!selectedRun || !waitingStepRun || !humanInput.trim()) return;
    setBusy("humanInput");
    setRunningStepId(waitingStepRun.step_id);
    try {
      const run = await runWorkflowStep(selectedRun.id, waitingStepRun.step_id, { user_input: humanInput.trim() });
      patchRun(run);
      await refreshTrace(run.id);
      setHumanInput("");
      toast("人工输入已提交，步骤已继续", "ok");
    } catch (err) {
      toast(err instanceof Error ? err.message : String(err), "err");
    } finally {
      setRunningStepId(null);
      setBusy(null);
    }
  };

  const canvasPoint = (clientX: number, clientY: number) => {
    const rect = canvasRef.current?.getBoundingClientRect();
    return {
      x: Math.max(20, (clientX - (rect?.left ?? 0) - canvasPan.x) / canvasZoom),
      y: Math.max(20, (clientY - (rect?.top ?? 0) - canvasPan.y) / canvasZoom),
    };
  };

  const setZoomAtCenter = (nextZoom: number) => {
    const clamped = Math.min(1.6, Math.max(0.5, nextZoom));
    const rect = canvasRef.current?.getBoundingClientRect();
    const anchorX = (rect?.width ?? 0) / 2;
    const anchorY = (rect?.height ?? 0) / 2;
    setCanvasPan((prev) => ({
      x: anchorX - ((anchorX - prev.x) / canvasZoom) * clamped,
      y: anchorY - ((anchorY - prev.y) / canvasZoom) * clamped,
    }));
    setCanvasZoom(clamped);
  };

  const resetCanvasView = () => {
    setCanvasPan({ x: 0, y: 0 });
    setCanvasZoom(1);
  };

  const beginFloatingPanelDrag = (event: MouseEvent<HTMLElement>, id: FloatingPanelId) => {
    if (event.button !== 0) return;
    const target = event.target as HTMLElement;
    const dragHandle = target.closest("[data-panel-drag-handle]");
    if (!dragHandle && target.closest("button,input,textarea,select,a,[data-no-panel-drag]")) return;
    const hostRect = floatHostRef.current?.getBoundingClientRect();
    const panelRect = event.currentTarget.getBoundingClientRect();
    if (!hostRect) return;
    event.preventDefault();
    event.stopPropagation();
    setFloatingPanelPositions((prev) => ({
      ...prev,
      [id]: prev[id] ?? { x: panelRect.left - hostRect.left, y: panelRect.top - hostRect.top },
    }));
    setDraggingPanel({
      id,
      dx: event.clientX - panelRect.left,
      dy: event.clientY - panelRect.top,
      width: panelRect.width,
      height: panelRect.height,
      startClientX: event.clientX,
      startClientY: event.clientY,
    });
  };

  const handleCollapsedPanelClick = (open: () => void) => {
    if (suppressPanelClickRef.current) {
      suppressPanelClickRef.current = false;
      return;
    }
    open();
  };

  const floatingPanelStyle = (
    id: FloatingPanelId,
    fallback: { left?: number; right?: number; top: number },
    panelSize: { width: number; height: number },
  ): CSSProperties => {
    const clampPanelTop = (top: number) => {
      const hostRect = floatHostRef.current?.getBoundingClientRect();
      if (!hostRect) return top;
      return Math.max(8, Math.min(hostRect.height - panelSize.height - 8, top));
    };
    const position = floatingPanelPositions[id];
    if (position) {
      const hostRect = floatHostRef.current?.getBoundingClientRect();
      if (!hostRect) return { left: position.x, top: position.y };
      return {
        left: Math.max(8, Math.min(hostRect.width - panelSize.width - 8, position.x)),
        top: Math.max(8, Math.min(hostRect.height - panelSize.height - 8, position.y)),
      };
    }
    if (fallback.right != null) return { right: fallback.right, top: clampPanelTop(fallback.top) };
    return { left: fallback.left ?? 0, top: clampPanelTop(fallback.top) };
  };

  const addEdge = (from: string, to: string) => {
    if (from === to) {
      setConnectingFrom(null);
      return;
    }
    const exists = canvas.edges.some((edge) => edge.from === from && edge.to === to);
    if (exists) {
      setConnectingFrom(null);
      return;
    }
    const nextEdge = { id: `edge_${from}_to_${to}`, from, to };
    const nextEdges = [...canvas.edges, nextEdge];
    if (detectWorkflowCycle(canvas.nodes, nextEdges)) {
      toast("存在循环依赖，已阻止这条连线", "err");
      setConnectingFrom(null);
      return;
    }
    setCanvas((prev) => ({ ...prev, edges: nextEdges }));
    setSelection({ type: "edge", id: nextEdge.id });
    setConnectingFrom(null);
    markDirty();
  };

  const updateSelectedNode = (patch: Partial<WorkflowCanvasNode>) => {
    if (!selectedNode) return;
    setCanvas((prev) => ({
      ...prev,
      nodes: prev.nodes.map((node) => (node.id === selectedNode.id ? { ...node, ...patch } : node)),
    }));
    markDirty();
  };

  const convertPlanStepToNode = (step: (typeof mappedPlanStepNodes)[number]) => {
    const position = planGhostPosition(step.index);
    const allowedKinds = new Set(STEP_KINDS.map((item) => item.kind));
    const kind = allowedKinds.has(step.kind as WorkflowStep["kind"]) ? (step.kind as WorkflowStep["kind"]) : "agent";
    const node: WorkflowCanvasNode = {
      id: step.id,
      kind,
      title: step.title || "计划步骤",
      input: "来自计划浮层。请补充这一步需要读取或处理的输入。",
      expectedOutput: step.expectedOutput || "按计划完成该步骤，并输出可追踪结果。",
      outputKey: step.id,
      teachingNote: "",
      x: position.x,
      y: position.y,
      width: 220,
      height: 132,
    };
    setCanvas((prev) => (
      prev.nodes.some((item) => item.id === node.id)
        ? prev
        : { ...prev, nodes: [...prev.nodes, node] }
    ));
    setHiddenPlanStepIds((prev) => {
      if (!prev.has(step.id)) return prev;
      const next = new Set(prev);
      next.delete(step.id);
      return next;
    });
    setSelection({ type: "node", id: node.id });
    setConnectingFrom(null);
    markDirty();
    toast("已转为 Workflow 节点，记得保存画板", "ok");
  };

  const deleteSelection = () => {
    if (selection?.type === "node" && planStepRefs.some((step) => step.id === selection.id)) {
      setHiddenPlanStepIds((prev) => new Set(prev).add(selection.id));
    }
    setCanvas((prev) => deleteCanvasSelection(prev, selection));
    setSelection(null);
    setConnectingFrom(null);
    markDirty();
  };

  const selectEdgeForEditing = (edgeId: string) => {
    setSelection({ type: "edge", id: edgeId });
    setConnectingFrom(null);
    setPropertyPanelCollapsed(false);
  };

  const openNodeProperties = (nodeId: string) => {
    setSelection({ type: "node", id: nodeId });
    setConnectingFrom(null);
    setPropertyPanelCollapsed(false);
  };

  const openNodeContextMenu = (event: MouseEvent<HTMLElement>, nodeId: string) => {
    event.preventDefault();
    event.stopPropagation();
    const hostRect = floatHostRef.current?.getBoundingClientRect();
    setSelection({ type: "node", id: nodeId });
    setConnectingFrom(null);
    setNodeMenu({
      nodeId,
      x: Math.max(8, Math.min((hostRect?.width ?? 280) - 232, event.clientX - (hostRect?.left ?? 0))),
      y: Math.max(8, Math.min((hostRect?.height ?? 320) - 220, event.clientY - (hostRect?.top ?? 0))),
    });
  };

  const deleteNodeById = (nodeId: string) => {
    if (planStepRefs.some((step) => step.id === nodeId)) {
      setHiddenPlanStepIds((prev) => new Set(prev).add(nodeId));
    }
    setCanvas((prev) => ({
      nodes: prev.nodes.filter((node) => node.id !== nodeId),
      edges: prev.edges.filter((edge) => edge.from !== nodeId && edge.to !== nodeId),
    }));
    setSelection(null);
    setConnectingFrom(null);
    setNodeMenu(null);
    markDirty();
  };

  return (
    <div className="flex min-h-0 w-full flex-col gap-3 overflow-x-hidden">
      <section className={`${PANEL} shrink-0 overflow-hidden`}>
        <div className="px-5 py-4">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-ink-muted">
                Studio
              </p>
              <span className="h-1 w-1 rounded-full bg-ink-muted/45" aria-hidden />
              <p className="text-[11px] font-medium text-ink-muted">Task workbench</p>
            </div>
            <h1 className="mt-1 text-base font-semibold text-ink dark:text-onDark">
              To Do Plan & Execution Workflow
            </h1>
            </div>
            <div className="flex shrink-0 flex-wrap items-center gap-2">
              <details className="group relative">
                <summary className="list-none rounded-[10px] border border-warmBorder bg-white/30 px-3 py-1.5 text-xs font-semibold text-ink-muted transition hover:border-[#24368f]/30 hover:text-[#24368f] group-open:border-[#24368f]/30 group-open:text-[#24368f] dark:bg-white/[0.04]">
                  {busy === "preset" || busy === "blank" ? "Creating..." : "New"}
              </summary>
              <div className="absolute right-0 z-20 mt-2 w-40 overflow-hidden rounded-[12px] border border-white/70 bg-[rgba(255,250,246,0.96)] p-1.5 shadow-[0_18px_42px_rgba(35,30,54,0.18)] backdrop-blur-xl dark:border-white/15 dark:bg-[#171625]/94">
                <button
                  type="button"
                  disabled={busy !== null}
                  onClick={() => void createPreset()}
                  className="w-full rounded-[9px] px-2.5 py-2 text-left text-xs font-semibold text-ink transition hover:bg-[#24368f]/8 disabled:opacity-50 dark:text-onDark">
                  Agent Lab
                </button>
                <button
                  type="button"
                  disabled={busy !== null}
                  onClick={() => void createBlank()}
                  className="w-full rounded-[9px] px-2.5 py-2 text-left text-xs font-semibold text-ink-muted transition hover:bg-[#24368f]/8 hover:text-ink disabled:opacity-50 dark:text-onDark/70 dark:hover:text-onDark">
                  Blank canvas
                </button>
              </div>
            </details>
              <button
                type="button"
                disabled={busy !== null}
                onClick={() => void refresh()}
                className="rounded-[10px] border border-warmBorder bg-white/30 px-3 py-1.5 text-xs font-semibold text-ink-muted hover:border-[#24368f]/30 hover:text-[#24368f] disabled:opacity-50 dark:bg-white/[0.04]">
                Refresh
              </button>
            </div>
          </div>

          <div className="mt-4 grid gap-3 lg:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)]">
            <div className="rounded-[14px] border border-warmBorder/75 bg-[rgba(255,250,246,0.24)] p-3">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="text-sm font-semibold text-ink dark:text-onDark">To Do Plan</p>
                  <p className="mt-1 text-xs leading-5 text-ink-muted">
                    Natural-language intent and checklist.
                  </p>
                </div>
                {studioSummary ? (
                  <div className="shrink-0 rounded-[10px] border border-warmBorder/75 bg-white/30 px-3 py-1.5 text-center">
                    <p className="text-sm font-semibold tabular-nums text-ink dark:text-onDark">{studioSummary.todoCount}</p>
                    <p className="text-[10px] text-ink-muted">items</p>
                  </div>
                ) : null}
              </div>
            </div>

            <div className="rounded-[14px] border border-[#24368f]/30 bg-[rgba(36,54,143,0.065)] p-3">
              <div className="flex flex-col gap-3 xl:flex-row xl:items-start xl:justify-between">
                <div className="min-w-0">
                  <p className="text-sm font-semibold text-[#24368f]">Execution Workflow</p>
                  <p className="mt-1 text-xs leading-5 text-ink-muted">
                    Concrete implementation tasks, Canvas, Run, and History.
                  </p>
                  {studioSummary ? (
                    <div className="mt-2 flex flex-wrap gap-1.5 text-[10px] text-ink-muted">
                      <span className="rounded-full border border-[#24368f]/20 bg-white/24 px-2 py-0.5">
                        {studioSummary.workflowCount} workflow steps
                      </span>
                      <span className="rounded-full border border-[#24368f]/20 bg-white/24 px-2 py-0.5">
                        {studioSummary.runCount} runs
                      </span>
                    </div>
                  ) : null}
                </div>
                <div className="flex shrink-0 rounded-[12px] border border-[#24368f]/20 bg-white/30 p-1 dark:bg-white/[0.04]">
                  {(["canvas", "run"] as StudioView[]).map((item) => (
                <button
                  key={item}
                  type="button"
                  onClick={() => setView(item)}
                  className={`rounded-[9px] px-3 py-1.5 text-xs font-semibold transition ${
                    view === item ? "bg-[#20337f] text-white" : "text-ink-muted hover:text-ink"
                  }`}>
                  {item === "canvas" ? "Canvas" : "Run"}
                </button>
              ))}
                </div>
              </div>
            </div>
          </div>
        </div>
        <div className="border-t border-warmBorder/60 bg-[rgba(255,250,246,0.24)] px-5 py-3 dark:border-white/[0.07] dark:bg-white/[0.025]">
          <div className="flex flex-col gap-2 sm:flex-row">
            <textarea
              rows={2}
              value={goal}
              onChange={(e) => setGoal(e.target.value)}
              className="min-w-0 flex-1 resize-none rounded-[12px] border border-warmBorder bg-white/45 px-3 py-2 text-sm leading-5 text-ink outline-none transition focus:border-[#24368f]/40 focus:ring-2 focus:ring-[#24368f]/10 dark:bg-white/[0.04] dark:text-onDark"
            />
            <button
              type="button"
              disabled={busy !== null || !goal.trim()}
              onClick={() => void generatePlan()}
              className="shrink-0 self-end rounded-[12px] border border-[#24368f]/30 bg-[rgba(36,54,143,0.08)] px-4 py-2 text-sm font-semibold text-[#24368f] disabled:opacity-50">
              {busy === "generate" ? "生成中..." : "智能生成计划"}
            </button>
          </div>
        </div>
      </section>

      <div ref={floatHostRef} className="relative isolate h-[760px] min-h-[760px] min-w-0 overflow-hidden">
        {showCanvasChrome ? (
        <>
        <div
          data-workflow-interactive
          className={`pointer-events-auto absolute z-[5] ${moduleLibraryCollapsed ? "w-7" : "w-[min(248px,calc(100%-24px))]"}`}
          style={floatingPanelStyle("modules", { left: 12, top: 92 }, moduleLibraryCollapsed ? { width: 28, height: 28 } : { width: 248, height: 380 })}
        >
          <section
            className={`overflow-hidden ${moduleLibraryCollapsed ? "" : PANEL}`}
            onMouseDown={(event) => beginFloatingPanelDrag(event, "modules")}
          >
            {moduleLibraryCollapsed ? (
              <CollapsedPanelButton
                icon="▦"
                label="Modules"
                onOpen={() => handleCollapsedPanelClick(() => setModuleLibraryCollapsed(false))}
              />
            ) : (
              <>
                <div className="flex cursor-move items-start justify-between gap-2 border-b border-warmBorder/60 px-4 py-3 dark:border-white/[0.07]">
                  <div className="min-w-0">
                    <h2 className="text-sm font-semibold text-ink dark:text-onDark">Modules</h2>
                    <p className="text-[10px] text-ink-muted">Drag or click to add nodes</p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setModuleLibraryCollapsed(true)}
                    className="flex h-7 w-7 shrink-0 items-center justify-center rounded-[9px] border border-warmBorder/70 text-xs font-semibold text-[#24368f] transition hover:bg-[#24368f]/5 dark:border-white/[0.08] dark:text-onDark"
                    title="Collapse modules"
                    aria-label="Collapse modules"
                  >
                    ▴
                  </button>
                </div>
                <div className="space-y-2 p-3">
                  {STEP_KINDS.map((item) => (
                    <button
                      key={item.kind}
                      type="button"
                      draggable
                      onDragStart={(event) => event.dataTransfer.setData("application/uniflo-step-kind", item.kind)}
                      onClick={() => {
                        const node = createCanvasNode(item.kind, 80 + canvas.nodes.length * 28, 80 + canvas.nodes.length * 24);
                        setCanvas((prev) => ({ ...prev, nodes: [...prev.nodes, node] }));
                        setSelection({ type: "node", id: node.id });
                        markDirty();
                      }}
                      className="group w-full rounded-[12px] border border-warmBorder bg-white/30 p-3 text-left transition hover:-translate-y-[1px] hover:bg-white/45 active:translate-y-0 dark:bg-white/[0.035]">
                      <span className="block text-sm font-semibold text-ink dark:text-onDark">{item.label}</span>
                      <span className="mt-1 block text-[11px] leading-4 text-ink-muted">{item.text}</span>
                    </button>
                  ))}
                </div>
              </>
            )}
          </section>
        </div>

        <div
          data-workflow-interactive
          className={`pointer-events-auto absolute z-[5] ${planPanelCollapsed ? "w-7" : "w-[min(360px,calc(100%-24px))]"}`}
          style={floatingPanelStyle("plan", { left: 12, top: 360 }, planPanelCollapsed ? { width: 28, height: 28 } : { width: 360, height: 520 })}
        >
          <section
            className={`overflow-hidden ${planPanelCollapsed ? "" : PANEL}`}
            onMouseDown={(event) => beginFloatingPanelDrag(event, "plan")}
          >
            {planPanelCollapsed ? (
              <CollapsedPanelButton
                icon="▤"
                label="Workflow steps"
                onOpen={() => handleCollapsedPanelClick(() => setPlanPanelCollapsed(false))}
              />
            ) : (
              <>
                <div className="flex cursor-move items-start justify-between gap-2 border-b border-warmBorder/60 px-4 py-3 dark:border-white/[0.07]">
                  <div className="min-w-0">
                    <h3 className="text-sm font-semibold text-ink dark:text-onDark">Execution Workflow</h3>
                    <p className="text-[10px] text-ink-muted">Workflow steps for the selected task.</p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setPlanPanelCollapsed(true)}
                    className="flex h-7 w-7 shrink-0 items-center justify-center rounded-[9px] border border-warmBorder/70 text-xs font-semibold text-[#24368f] transition hover:bg-[#24368f]/5 dark:border-white/[0.08] dark:text-onDark"
                    title="Collapse plan"
                    aria-label="Collapse plan"
                  >
                    ▴
                  </button>
                </div>
                <div className="max-h-[436px] overflow-y-auto p-3">
                  {planLayer ? (
                    planLayer
                  ) : (
                    <div className="space-y-2">
                      {planStepRefs.length === 0 ? (
                        <p className="rounded-[12px] border border-dashed border-warmBorder p-3 text-xs text-ink-muted">暂无步骤。</p>
                      ) : (
                        planStepRefs.map((step) => (
                          <div
                            key={step.id}
                            className={`rounded-[12px] border p-2.5 text-xs ${
                              activePlanStep?.id === step.id
                                ? "border-[#24368f]/35 bg-[rgba(36,54,143,0.08)]"
                                : "border-warmBorder bg-white/22 dark:bg-white/[0.03]"
                            }`}
                          >
                            <span className="font-semibold text-ink dark:text-onDark">{step.title}</span>
                            {step.status ? <span className="ml-2 text-ink-muted">{step.status}</span> : null}
                          </div>
                        ))
                      )}
                    </div>
                  )}
                </div>
              </>
            )}
          </section>
        </div>
        </>
        ) : null}

        <section className={`${PANEL} relative z-[1] h-full min-w-0 overflow-hidden`}>
          {!selectedPlan ? (
            <div className="flex h-full items-center justify-center bg-[linear-gradient(rgba(36,54,143,0.065)_1px,transparent_1px),linear-gradient(90deg,rgba(36,54,143,0.065)_1px,transparent_1px)] bg-[length:28px_28px] p-8 text-sm text-ink-muted">
              <div className="rounded-[14px] border border-white/60 bg-[rgba(255,250,246,0.76)] px-4 py-3 shadow-sm backdrop-blur-xl dark:border-white/[0.08] dark:bg-[#171625]/82">
                创建 Agent Lab 或空白画板后开始编排。
              </div>
            </div>
          ) : view === "canvas" ? (
            <div className="flex h-full min-h-0 flex-col">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-warmBorder/60 px-4 py-3 dark:border-white/[0.07]">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="truncate text-sm font-semibold text-ink dark:text-onDark">{planDraft.title}</h2>
                    <span className={`rounded-full border px-2 py-0.5 text-[10px] font-medium ${statusTone(selectedPlan.status)}`}>
                      {dirty ? "unsaved" : selectedPlan.status}
                    </span>
                    {hasCycle && (
                      <span className="rounded-full border border-danger/30 bg-danger/10 px-2 py-0.5 text-[10px] font-medium text-danger">
                        cycle
                      </span>
                    )}
                  </div>
                  <p className="mt-0.5 text-[11px] text-ink-muted">拖模块，点右侧端口连到另一个节点左侧端口。</p>
                </div>
                <div className="flex flex-wrap items-center gap-1.5">
                  {plans.length > 1 ? (
                    <label className="flex h-8 items-center gap-1.5 rounded-[10px] border border-warmBorder bg-white/28 px-2 text-[11px] text-ink-muted dark:bg-white/[0.04]">
                      <span className="shrink-0 font-semibold">计划</span>
                      <select
                        value={selectedPlan.id}
                        onChange={(event) => selectCanvasPlan(event.target.value)}
                        className="max-w-[190px] truncate bg-transparent text-xs font-semibold text-ink outline-none dark:text-onDark"
                        title="切换当前画板计划"
                        aria-label="切换当前画板计划"
                      >
                        {plans.map((plan, index) => (
                          <option key={plan.id} value={plan.id}>
                            {plan.title || `计划 ${index + 1}`}
                          </option>
                        ))}
                      </select>
                    </label>
                  ) : null}
                  <div className="flex items-center rounded-[10px] border border-warmBorder bg-white/28 p-0.5 dark:bg-white/[0.04]">
                    <button
                      type="button"
                      onClick={() => setZoomAtCenter(canvasZoom - 0.1)}
                      className="flex h-7 w-7 items-center justify-center rounded-[8px] text-xs font-semibold text-[#24368f] hover:bg-[#24368f]/5 disabled:opacity-40"
                      disabled={canvasZoom <= 0.5}
                      title="缩小画板"
                      aria-label="缩小画板"
                    >
                      -
                    </button>
                    <button
                      type="button"
                      onClick={resetCanvasView}
                      className="h-7 min-w-12 rounded-[8px] px-2 text-[11px] font-semibold tabular-nums text-ink-muted hover:bg-white/45 dark:hover:bg-white/[0.05]"
                      title="重置视图"
                    >
                      {Math.round(canvasZoom * 100)}%
                    </button>
                    <button
                      type="button"
                      onClick={() => setZoomAtCenter(canvasZoom + 0.1)}
                      className="flex h-7 w-7 items-center justify-center rounded-[8px] text-xs font-semibold text-[#24368f] hover:bg-[#24368f]/5 disabled:opacity-40"
                      disabled={canvasZoom >= 1.6}
                      title="放大画板"
                      aria-label="放大画板"
                    >
                      +
                    </button>
                  </div>
                  <button
                    type="button"
                    disabled={busy !== null || !dirty || hasCycle}
                    onClick={() => void saveCanvas()}
                    className="rounded-[10px] bg-[#20337f] px-3 py-1.5 text-[11px] font-semibold text-white disabled:opacity-50">
                    {busy === "save" ? "保存中..." : "保存画板"}
                  </button>
                </div>
              </div>

              <div
                ref={canvasRef}
                className={`relative min-h-0 flex-1 overflow-hidden bg-[linear-gradient(rgba(36,54,143,0.065)_1px,transparent_1px),linear-gradient(90deg,rgba(36,54,143,0.065)_1px,transparent_1px)] bg-[length:28px_28px] ${
                  panning ? "cursor-grabbing" : "cursor-grab"
                }`}
                style={{
                  backgroundPosition: `${canvasPan.x}px ${canvasPan.y}px`,
                  backgroundSize: `${28 * canvasZoom}px ${28 * canvasZoom}px`,
                }}
                onDragOver={(event) => event.preventDefault()}
                onDrop={(event) => {
                  event.preventDefault();
                  const kind = event.dataTransfer.getData("application/uniflo-step-kind") as WorkflowStep["kind"];
                  if (!kind) return;
                  const point = canvasPoint(event.clientX, event.clientY);
                  const node = createCanvasNode(kind, point.x - 110, point.y - 54);
                  setCanvas((prev) => ({ ...prev, nodes: [...prev.nodes, node] }));
                  setSelection({ type: "node", id: node.id });
                  markDirty();
                }}
                onMouseDown={(event) => {
                  if (event.button !== 0) return;
                  if ((event.target as HTMLElement).closest("[data-workflow-interactive]")) return;
                  setSelection(null);
                  setConnectingFrom(null);
                  setNodeMenu(null);
                  setPanning({
                    startClientX: event.clientX,
                    startClientY: event.clientY,
                    startX: canvasPan.x,
                    startY: canvasPan.y,
                  });
                }}
                onMouseMove={(event) => {
                  if (panning) {
                    setCanvasPan({
                      x: panning.startX + event.clientX - panning.startClientX,
                      y: panning.startY + event.clientY - panning.startClientY,
                    });
                    return;
                  }
                  if (!dragging) return;
                  const point = canvasPoint(event.clientX, event.clientY);
                  setCanvas((prev) => ({
                    ...prev,
                    nodes: prev.nodes.map((node) =>
                      node.id === dragging.nodeId
                        ? { ...node, x: Math.max(18, point.x - dragging.dx), y: Math.max(18, point.y - dragging.dy) }
                        : node,
                    ),
                  }));
                }}
                onMouseUp={() => {
                  if (dragging) markDirty();
                  setDragging(null);
                  setPanning(null);
                }}
                onMouseLeave={() => {
                  if (dragging) markDirty();
                  setDragging(null);
                  setPanning(null);
                }}>
                <div
                  className="absolute inset-0"
                  style={{
                    transform: `translate(${canvasPan.x}px, ${canvasPan.y}px) scale(${canvasZoom})`,
                    transformOrigin: "0 0",
                  }}
                >
                <svg className="pointer-events-none absolute inset-0 h-full w-full overflow-visible">
                  {canvas.edges.map((edge) => {
                    const from = canvas.nodes.find((node) => node.id === edge.from);
                    const to = canvas.nodes.find((node) => node.id === edge.to);
                    if (!from || !to) return null;
                    const start = nodeCenter(from, "right");
                    const end = nodeCenter(to, "left");
                    const mid = Math.max(48, Math.abs(end.x - start.x) / 2);
                    const selected = selection?.type === "edge" && selection.id === edge.id;
                    const pathD = `M ${start.x} ${start.y} C ${start.x + mid} ${start.y}, ${end.x - mid} ${end.y}, ${end.x} ${end.y}`;
                    return (
                      <g key={edge.id}>
                        <path
                          d={pathD}
                          data-workflow-interactive
                          fill="none"
                          stroke="transparent"
                          strokeWidth={Math.max(14, 18 / canvasZoom)}
                          strokeLinecap="round"
                          style={{ pointerEvents: "stroke", cursor: "pointer" }}
                          onMouseDown={(event) => event.stopPropagation()}
                          onClick={(event) => {
                            event.stopPropagation();
                            selectEdgeForEditing(edge.id);
                          }}
                        />
                        <path
                          d={pathD}
                          fill="none"
                          stroke={selected ? "#20337f" : "rgba(36,54,143,0.42)"}
                          strokeWidth={selected ? 3 : 2}
                          strokeLinecap="round"
                          style={{ pointerEvents: "none" }}
                        />
                        <circle cx={end.x} cy={end.y} r="4" fill={selected ? "#20337f" : "rgba(36,54,143,0.55)"} style={{ pointerEvents: "none" }} />
                      </g>
                    );
                  })}
                </svg>

                {canvas.edges.map((edge) => {
                  const from = canvas.nodes.find((node) => node.id === edge.from);
                  const to = canvas.nodes.find((node) => node.id === edge.to);
                  if (!from || !to) return null;
                  const start = nodeCenter(from, "right");
                  const end = nodeCenter(to, "left");
                  const selected = selection?.type === "edge" && selection.id === edge.id;
                  return (
                    <button
                      key={edge.id}
                      type="button"
                      data-workflow-interactive
                      aria-label={selected ? "删除连线" : "选择连线"}
                      title={selected ? "删除连线" : "选择连线"}
                      onClick={(event) => {
                        event.stopPropagation();
                        if (selected) {
                          deleteSelection();
                        } else {
                          selectEdgeForEditing(edge.id);
                        }
                      }}
                      className={[
                        "absolute flex h-8 w-8 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full border text-xs font-bold transition",
                        selected
                          ? "border-danger/30 bg-white/88 text-danger shadow-lg backdrop-blur hover:bg-danger/10 dark:bg-[#211f2c]/90"
                          : "border-transparent bg-transparent text-transparent hover:border-[#24368f]/20 hover:bg-white/30",
                      ].join(" ")}
                      style={{ left: (start.x + end.x) / 2, top: (start.y + end.y) / 2 }}
                    >
                      {selected ? "×" : ""}
                    </button>
                  );
                })}

                {canvas.nodes.map((node) => {
                  const sr = stepRunForNode(node.id, selectedRun);
                  const nodeEvents = traceEvents.filter((event) => traceStepId(event) === node.id);
                  const latestNodeEvent = nodeEvents[nodeEvents.length - 1];
                  const latestNodeOutput = sr?.output || (latestNodeEvent ? traceOutput(latestNodeEvent) : "");
                  const isRunning = liveStepId === node.id || sr?.status === "running";
                  const selected = selection?.type === "node" && selection.id === node.id;
                  const status = isRunning ? "running" : sr?.status || "pending";
                  return (
                    <article
                      key={node.id}
                      data-workflow-interactive
                      className={`absolute select-none rounded-[14px] border bg-white/82 p-3 shadow-[0_16px_32px_rgba(35,30,54,0.10)] backdrop-blur transition dark:bg-[#211f2c]/88 ${
                        isRunning
                          ? "border-[#20337f]/70 ring-4 ring-[#20337f]/12"
                          : selected
                            ? "border-[#20337f] ring-2 ring-[#20337f]/12"
                            : "border-warmBorder"
                      }`}
                      style={{ left: node.x, top: node.y, width: node.width, minHeight: node.height }}
                      onMouseDown={(event) => {
                        if ((event.target as HTMLElement).closest("[data-port]")) return;
                        setNodeMenu(null);
                        const point = canvasPoint(event.clientX, event.clientY);
                        setSelection({ type: "node", id: node.id });
                        setDragging({ nodeId: node.id, dx: point.x - node.x, dy: point.y - node.y });
                      }}
                      onContextMenu={(event) => openNodeContextMenu(event, node.id)}
                      onDoubleClick={(event) => {
                        event.preventDefault();
                        event.stopPropagation();
                        openNodeProperties(node.id);
                      }}>
                      <button
                        type="button"
                        data-port="in"
                        title="输入端口"
                        onClick={(event) => {
                          event.stopPropagation();
                          if (connectingFrom) addEdge(connectingFrom, node.id);
                        }}
                        className={`absolute -left-2 top-1/2 h-4 w-4 -translate-y-1/2 rounded-full border ${
                          connectingFrom ? "border-[#20337f] bg-white" : "border-warmBorder bg-white"
                        }`}
                      />
                      <button
                        type="button"
                        data-port="out"
                        title="输出端口"
                        onClick={(event) => {
                          event.stopPropagation();
                          setConnectingFrom(node.id);
                          setSelection({ type: "node", id: node.id });
                        }}
                        className={`absolute -right-2 top-1/2 h-4 w-4 -translate-y-1/2 rounded-full border ${
                          connectingFrom === node.id ? "border-[#20337f] bg-[#20337f]" : "border-[#20337f]/40 bg-white"
                        }`}
                      />
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <p className="truncate text-sm font-semibold text-ink dark:text-onDark">{node.title}</p>
                          <p className="mt-1 text-[10px] uppercase tracking-[0.12em] text-ink-muted">{node.kind}</p>
                        </div>
                        <span className={`shrink-0 rounded-full border px-1.5 py-0.5 text-[9px] font-medium ${statusTone(status)}`}>
                          {isRunning ? (
                            <span className="inline-flex items-center gap-1">
                              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-current" />
                              running
                            </span>
                          ) : (
                            status
                          )}
                        </span>
                      </div>
                      <p className="mt-2 line-clamp-2 text-[11px] leading-4 text-ink-muted">{node.expectedOutput}</p>
                      {isRunning ? (
                        <div className="mt-2 rounded-[9px] border border-[#24368f]/20 bg-[rgba(36,54,143,0.065)] px-2 py-1.5 text-[10px] leading-4 text-[#24368f]">
                          <span className="font-semibold">Live</span>
                          <span className="ml-1 text-ink-muted">
                            {latestNodeEvent ? traceLabel(latestNodeEvent.type) : "Agent activity in progress"}
                          </span>
                        </div>
                      ) : latestNodeOutput ? (
                        <p className="mt-2 line-clamp-2 rounded-[9px] border border-success/20 bg-success/[0.055] px-2 py-1.5 text-[10px] leading-4 text-success">
                          Output: {summarizeText(latestNodeOutput, 96)}
                        </p>
                      ) : null}
                      {node.teachingNote && (
                        <p className="mt-2 line-clamp-2 rounded-[9px] border border-[#24368f]/15 bg-[rgba(36,54,143,0.055)] px-2 py-1.5 text-[10px] leading-4 text-[#24368f]">
                          教学观察点：{node.teachingNote}
                        </p>
                      )}
                    </article>
                  );
                })}

                {mappedPlanStepNodes.map((step) => {
                  const position = planGhostPosition(step.index);
                  const active = activePlanStep?.id === step.id;
                  return (
                    <article
                      key={`plan-step-${step.id}`}
                      data-workflow-interactive
                      className={`absolute select-none rounded-[14px] border border-dashed bg-white/64 p-3 backdrop-blur transition dark:bg-[#211f2c]/70 ${
                        active
                          ? "border-[#20337f] ring-2 ring-[#20337f]/12"
                          : "border-[#24368f]/28"
                      }`}
                      style={{
                        left: position.x,
                        top: position.y,
                        width: position.width,
                        minHeight: position.height,
                      }}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <p className="truncate text-sm font-semibold text-ink dark:text-onDark">{step.title}</p>
                          <p className="mt-1 text-[10px] uppercase tracking-[0.12em] text-[#24368f]">plan step</p>
                        </div>
                        {step.status ? (
                          <span className={`shrink-0 rounded-full border px-1.5 py-0.5 text-[9px] font-medium ${statusTone(step.status)}`}>
                            {step.status}
                          </span>
                        ) : null}
                      </div>
                      <p className="mt-2 text-[11px] leading-4 text-ink-muted">
                        尚未映射到 Workflow 节点。保存画板后可继续编排。
                      </p>
                      <button
                        type="button"
                        onClick={(event) => {
                          event.stopPropagation();
                          convertPlanStepToNode(step);
                        }}
                        className="mt-3 rounded-[10px] border border-[#24368f]/30 bg-[rgba(36,54,143,0.08)] px-2.5 py-1.5 text-[11px] font-semibold text-[#24368f] transition hover:bg-[rgba(36,54,143,0.12)]"
                      >
                        转为节点
                      </button>
                      <button
                        type="button"
                        onClick={(event) => {
                          event.stopPropagation();
                          setHiddenPlanStepIds((prev) => new Set(prev).add(step.id));
                          setSelection(null);
                          setConnectingFrom(null);
                        }}
                        className="ml-2 mt-3 rounded-[10px] border border-danger/25 bg-danger/[0.06] px-2.5 py-1.5 text-[11px] font-semibold text-danger transition hover:bg-danger/[0.10]"
                      >
                        删除
                      </button>
                    </article>
                  );
                })}

                {nodeMenu ? (
                  <div
                    data-workflow-interactive
                    className="absolute z-[8] w-56 overflow-hidden rounded-[12px] border border-white/70 bg-[rgba(255,250,246,0.94)] p-1.5 shadow-[0_18px_42px_rgba(35,30,54,0.18)] backdrop-blur-xl dark:border-white/15 dark:bg-[#171625]/94"
                    style={{ left: nodeMenu.x, top: nodeMenu.y }}
                    onMouseDown={(event) => event.stopPropagation()}
                    onContextMenu={(event) => event.preventDefault()}
                  >
                    <button
                      type="button"
                      className="w-full rounded-[9px] px-2.5 py-2 text-left text-xs font-semibold text-ink transition hover:bg-[#24368f]/8 dark:text-onDark"
                      onClick={() => {
                        openNodeProperties(nodeMenu.nodeId);
                        setNodeMenu(null);
                      }}
                    >
                      编辑属性
                    </button>
                    <button
                      type="button"
                      className="w-full rounded-[9px] px-2.5 py-2 text-left text-xs font-semibold text-[#24368f] transition hover:bg-[#24368f]/8"
                      onClick={() => {
                        setConnectingFrom(nodeMenu.nodeId);
                        setSelection({ type: "node", id: nodeMenu.nodeId });
                        setNodeMenu(null);
                      }}
                    >
                      从此卡片开始连线
                    </button>
                    {canvas.nodes.filter((node) => node.id !== nodeMenu.nodeId).length > 0 && (
                      <div className="my-1 border-t border-warmBorder/70 pt-1 dark:border-white/10">
                        <p className="px-2.5 py-1 text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-muted">
                          连接到
                        </p>
                        {canvas.nodes
                          .filter((node) => node.id !== nodeMenu.nodeId)
                          .slice(0, 6)
                          .map((node) => (
                            <button
                              key={node.id}
                              type="button"
                              className="w-full truncate rounded-[9px] px-2.5 py-1.5 text-left text-xs text-ink-muted transition hover:bg-[#24368f]/8 hover:text-[#24368f]"
                              onClick={() => {
                                addEdge(nodeMenu.nodeId, node.id);
                                setNodeMenu(null);
                              }}
                            >
                              {node.title}
                            </button>
                          ))}
                      </div>
                    )}
                    <div className="mt-1 border-t border-warmBorder/70 pt-1 dark:border-white/10">
                      <button
                        type="button"
                        className="w-full rounded-[9px] px-2.5 py-2 text-left text-xs font-semibold text-danger transition hover:bg-danger/10"
                        onClick={() => deleteNodeById(nodeMenu.nodeId)}
                      >
                        删除卡片
                      </button>
                    </div>
                  </div>
                ) : null}
                </div>
                <LiveCanvasExecutionPanel
                  run={selectedRun}
                  liveStep={liveStep}
                  traceEvents={traceEvents}
                  traceLoading={traceLoading}
                />
              </div>
            </div>
          ) : (
            <RunView
              plan={selectedPlan}
              run={selectedRun}
              busy={busy}
              runningStepId={runningStepId}
              nextStep={nextStep}
              traceEvents={traceEvents}
              traceLoading={traceLoading}
              waitingStep={waitingStep}
              waitingStepRun={waitingStepRun}
              humanInput={humanInput}
              onHumanInputChange={setHumanInput}
              onConfirm={() => void confirmPlan()}
              onCreateRun={() => void createRun()}
              onRunNext={() => void runNextStep()}
              onRunAll={() => void runAll()}
              onSubmitHumanInput={() => void submitHumanInput()}
              dirty={dirty}
            />
          )}
        </section>

        {showCanvasChrome ? (
        <aside
          data-workflow-interactive
          className={
            propertyPanelCollapsed
              ? "absolute z-[5] w-7 overflow-visible"
              : `${PANEL} absolute z-[5] flex max-h-[calc(100%-104px)] w-[min(320px,calc(100%-24px))] flex-col overflow-hidden`
          }
          style={floatingPanelStyle("properties", { right: 12, top: 92 }, propertyPanelCollapsed ? { width: 28, height: 28 } : { width: 320, height: 620 })}
          onMouseDown={(event) => beginFloatingPanelDrag(event, "properties")}
        >
          {propertyPanelCollapsed ? (
            <CollapsedPanelButton
              icon="⚙"
              label="Properties"
              tooltipSide="left"
              onOpen={() => handleCollapsedPanelClick(() => setPropertyPanelCollapsed(false))}
            />
          ) : (
            <>
          <div className="flex shrink-0 cursor-move items-start justify-between gap-2 border-b border-warmBorder/70 bg-[#fffaf6] px-4 py-3 shadow-[0_14px_24px_rgba(35,30,54,0.10)] dark:border-white/[0.08] dark:bg-[#171625]">
            <div>
              <h2 className="text-sm font-semibold text-ink dark:text-onDark">Properties</h2>
              <p className="text-[10px] text-ink-muted">
                {selectedNode ? "Edit node fields" : selectedEdge(canvas.edges, selection) ? "Selected edge" : "Edit plan details"}
              </p>
            </div>
            <div className="flex shrink-0 items-center gap-1.5">
            {connectingFrom && (
              <button
                type="button"
                onClick={() => setConnectingFrom(null)}
                className="rounded-[9px] border border-warmBorder bg-white px-2 py-1 text-[10px] font-semibold text-ink-muted shadow-sm transition hover:border-[#24368f]/35 hover:text-[#24368f] dark:border-white/[0.10] dark:bg-white/[0.06]">
                取消连线
              </button>
            )}
              <button
                type="button"
                onClick={() => setPropertyPanelCollapsed(true)}
                className="flex h-8 w-8 items-center justify-center rounded-full bg-[#24368f] text-sm font-bold text-white shadow-[0_8px_18px_rgba(36,54,143,0.24)] transition hover:scale-105 hover:bg-[#1d2b72] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#24368f]/35 dark:bg-goldNight-bright dark:text-night"
                title="Collapse properties"
                aria-label="Collapse properties"
              >
                ›
              </button>
            </div>
          </div>

          <div className="min-h-0 flex-1 overflow-y-auto p-4">
          {selectedNode ? (
            <div className="space-y-3">
              <Field label="名称" value={selectedNode.title} onChange={(value) => updateSelectedNode({ title: value })} />
              <label className="block">
                <span className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.14em] text-ink-muted">
                  类型
                </span>
                <select
                  value={selectedNode.kind}
                  onChange={(event) => updateSelectedNode({ kind: event.target.value as WorkflowStep["kind"] })}
                  className="w-full rounded-[10px] border border-warmBorder bg-white/45 px-3 py-2 text-xs text-ink outline-none dark:bg-white/[0.04] dark:text-onDark">
                  {STEP_KINDS.map((item) => (
                    <option key={item.kind} value={item.kind}>
                      {item.label}
                    </option>
                  ))}
                </select>
              </label>
              <Field label="输入" value={selectedNode.input} textarea onChange={(value) => updateSelectedNode({ input: value })} />
              <Field
                label="预期输出"
                value={selectedNode.expectedOutput}
                textarea
                onChange={(value) => updateSelectedNode({ expectedOutput: value })}
              />
              <Field
                label="output_key"
                value={selectedNode.outputKey}
                onChange={(value) => updateSelectedNode({ outputKey: value })}
              />
              <Field
                label="teaching_note"
                value={selectedNode.teachingNote}
                textarea
                onChange={(value) => updateSelectedNode({ teachingNote: value })}
              />
              <div className="rounded-[12px] border border-warmBorder bg-white/28 p-3 text-xs leading-5 text-ink-muted dark:bg-white/[0.03]">
                depends_on：
                {canvas.edges.filter((edge) => edge.to === selectedNode.id).map((edge) => edge.from).join(", ") || "无"}
              </div>
            </div>
          ) : selectedEdge(canvas.edges, selection) ? (
            <div className="space-y-3">
              <div className="rounded-[12px] border border-warmBorder bg-white/28 p-3 text-xs leading-5 text-ink-muted dark:bg-white/[0.03]">
                <p>from: {selectedEdge(canvas.edges, selection)?.from}</p>
                <p>to: {selectedEdge(canvas.edges, selection)?.to}</p>
              </div>
              <button
                type="button"
                onClick={deleteSelection}
                className="w-full rounded-[10px] border border-danger/25 bg-danger/[0.06] px-3 py-2 text-xs font-semibold text-danger">
                删除这条连线
              </button>
            </div>
          ) : (
            <div className="space-y-3">
              <Field
                label="计划名称"
                value={planDraft.title}
                onChange={(value) => {
                  setPlanDraft((prev) => ({ ...prev, title: value }));
                  markDirty();
                }}
              />
              <Field
                label="目标"
                value={planDraft.goal}
                textarea
                onChange={(value) => {
                  setPlanDraft((prev) => ({ ...prev, goal: value }));
                  markDirty();
                }}
              />
              <Field
                label="scenario"
                value={planDraft.scenario}
                onChange={(value) => {
                  setPlanDraft((prev) => ({ ...prev, scenario: value }));
                  markDirty();
                }}
              />
              <div className="rounded-[12px] border border-warmBorder bg-white/28 p-3 text-xs leading-5 text-ink-muted dark:bg-white/[0.03]">
                <p>节点：{canvas.nodes.length}</p>
                <p>连线：{canvas.edges.length}</p>
                <p>下一步：{nextStep?.name || "暂无"}</p>
              </div>
            </div>
          )}

          <div className="mt-4 border-t border-warmBorder/60 pt-4 dark:border-white/[0.07]">
            <h3 className="mb-2 text-xs font-semibold text-ink dark:text-onDark">当前 Run</h3>
            {selectedRun ? (
              <div className="space-y-3">
                <div className="flex flex-wrap gap-1.5">
                  <span className={`rounded-full border px-2 py-0.5 text-[10px] font-medium ${statusTone(selectedRun.status)}`}>
                    {selectedRun.status}
                  </span>
                  <span className="rounded-full border border-warmBorder px-2 py-0.5 text-[10px] text-ink-muted">
                    {selectedRun.id}
                  </span>
                </div>
                {outcome && (
                  <div className="rounded-[12px] border border-success/30 bg-success/[0.07] p-3">
                    <p className="mb-2 text-xs font-semibold text-success">学习成果</p>
                    <Markdown content={outcome} />
                  </div>
                )}
                <div className="space-y-2">
                  {selectedRun.step_runs
                    .filter((sr) => sr.output || sr.error)
                    .map((sr) => (
                      <details key={sr.step_id} className="rounded-[12px] border border-warmBorder bg-white/28 p-3 dark:bg-white/[0.03]">
                        <summary className="cursor-pointer text-xs font-semibold text-ink dark:text-onDark">
                          {sr.step_id}
                        </summary>
                        {sr.output && <p className="mt-2 text-xs leading-5 text-ink-muted">{summarizeText(sr.output)}</p>}
                        {sr.error && <p className="mt-2 text-xs leading-5 text-danger">{sr.error}</p>}
                      </details>
                    ))}
                </div>
                <TraceTimeline events={traceEvents} loading={traceLoading} compact />
              </div>
            ) : (
              <p className="text-xs leading-6 text-ink-muted">确认计划后创建 Run。</p>
            )}
          </div>
          </div>
            </>
          )}
        </aside>
        ) : null}
      </div>
    </div>
  );
}

function LiveCanvasExecutionPanel({
  run,
  liveStep,
  traceEvents,
  traceLoading,
}: {
  run: WorkflowRun | null;
  liveStep: WorkflowStep | null;
  traceEvents: WorkflowTraceEvent[];
  traceLoading: boolean;
}) {
  if (!run && traceEvents.length === 0) return null;
  const latestEvents = traceEvents.slice(-5).reverse();
  const running = run?.status === "running" || run?.step_runs.some((step) => step.status === "running");
  const completed = run?.status === "completed";
  const failed = run?.status === "failed" || run?.status === "blocked";
  const progressTotal = run?.step_runs.length ?? 0;
  const progressDone = run?.step_runs.filter((step) => step.status === "completed").length ?? 0;

  return (
    <aside
      data-workflow-interactive
      className="absolute bottom-4 right-4 z-[7] w-[min(380px,calc(100%-32px))] overflow-hidden rounded-[16px] border border-white/65 bg-[rgba(255,250,246,0.88)] shadow-[0_24px_70px_rgba(35,30,54,0.18)] backdrop-blur-xl dark:border-white/10 dark:bg-[#171625]/90"
      onMouseDown={(event) => event.stopPropagation()}
    >
      <div className="border-b border-warmBorder/70 px-4 py-3 dark:border-white/10">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-ink-muted">Live Execution</p>
            <h3 className="mt-0.5 truncate text-sm font-semibold text-ink dark:text-onDark">
              {liveStep?.name || (completed ? "Workflow completed" : failed ? "Workflow needs attention" : "Ready to run")}
            </h3>
          </div>
          <span
            className={`shrink-0 rounded-full border px-2 py-0.5 text-[10px] font-medium ${
              running
                ? "border-[#24368f]/30 bg-[rgba(36,54,143,0.08)] text-[#24368f]"
                : completed
                  ? "border-success/30 bg-success/10 text-success"
                  : failed
                    ? "border-danger/30 bg-danger/10 text-danger"
                    : "border-warmBorder bg-white/30 text-ink-muted"
            }`}
          >
            {running ? "syncing" : run?.status || "idle"}
          </span>
        </div>
        {progressTotal > 0 ? (
          <div className="mt-3">
            <div className="flex justify-between text-[10px] text-ink-muted">
              <span>Progress</span>
              <span>
                {progressDone}/{progressTotal}
              </span>
            </div>
            <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-[rgba(36,54,143,0.08)]">
              <div
                className="h-full rounded-full bg-[#24368f] transition-[width]"
                style={{ width: `${Math.round((progressDone / progressTotal) * 100)}%` }}
              />
            </div>
          </div>
        ) : null}
      </div>

      <div className="max-h-64 overflow-y-auto px-4 py-3">
        {running ? (
          <div className="mb-3 flex items-center gap-2 rounded-[10px] border border-[#24368f]/18 bg-[rgba(36,54,143,0.055)] px-3 py-2 text-xs text-[#24368f]">
            <span className="inline-flex gap-1">
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-current" />
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-current [animation-delay:120ms]" />
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-current [animation-delay:240ms]" />
            </span>
            <span>Refreshing run state and trace events...</span>
          </div>
        ) : null}

        {latestEvents.length === 0 ? (
          <p className="text-xs leading-5 text-ink-muted">
            No trace events yet. Create a run, then execute a step to watch status, logs, and outputs here.
          </p>
        ) : (
          <ol className="space-y-2">
            {latestEvents.map((event, index) => {
              const type = String(event.type || "");
              const output = traceOutput(event);
              const detail = traceDetail(event);
              const tone =
                type.includes("failed") || type.includes("blocked") || type.includes("waiting")
                  ? "bg-danger"
                  : type.includes("completed")
                    ? "bg-success"
                    : "bg-[#24368f]";
              return (
                <li key={event.id || `${type}-${event.timestamp}-${index}`} className="grid grid-cols-[10px_minmax(0,1fr)] gap-2">
                  <span className={`mt-1.5 h-2 w-2 rounded-full ${tone}`} aria-hidden />
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
                      <span className="text-xs font-semibold text-ink dark:text-onDark">{traceLabel(type)}</span>
                      <span className="text-[10px] tabular-nums text-ink-muted">{formatTraceTime(event.timestamp)}</span>
                    </div>
                    {detail ? <p className="mt-0.5 truncate text-[11px] text-ink-muted">{detail}</p> : null}
                    {output ? (
                      <p className="mt-1 line-clamp-2 rounded-[9px] border border-success/20 bg-success/[0.055] px-2 py-1.5 text-[11px] leading-4 text-success">
                        {summarizeText(output, 140)}
                      </p>
                    ) : null}
                  </div>
                </li>
              );
            })}
          </ol>
        )}
        {traceLoading ? <p className="mt-2 text-[10px] text-ink-muted">Refreshing...</p> : null}
      </div>
    </aside>
  );
}

function TraceTimeline({
  events,
  loading,
  compact = false,
}: {
  events: WorkflowTraceEvent[];
  loading: boolean;
  compact?: boolean;
}) {
  if (loading && events.length === 0) {
    return (
      <div className="rounded-[12px] border border-warmBorder bg-white/24 p-3 text-xs text-ink-muted dark:bg-white/[0.03]">
        Trace 加载中...
      </div>
    );
  }
  if (events.length === 0) {
    return (
      <div className="rounded-[12px] border border-dashed border-warmBorder bg-white/18 p-3 text-xs text-ink-muted dark:bg-white/[0.025]">
        暂无 Trace。
      </div>
    );
  }
  return (
    <div className={compact ? "space-y-2" : "rounded-[14px] border border-warmBorder bg-white/24 p-4 dark:bg-white/[0.035]"}>
      {!compact && (
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <p className="text-xs font-semibold text-ink dark:text-onDark">Trace</p>
            <p className="text-[10px] text-ink-muted">运行事件、步骤状态和错误会按时间回放。</p>
          </div>
          {loading && <span className="text-[10px] text-ink-muted">刷新中...</span>}
        </div>
      )}
      <ol className="relative space-y-0 border-l border-warmBorder pl-4">
        {events.map((event, index) => {
          const type = String(event.type || "");
          const detail = traceDetail(event);
          const tone =
            type.includes("failed") || type.includes("blocked") || type.includes("waiting")
              ? "text-danger"
              : type.includes("completed")
                ? "text-success"
                : "text-[#24368f]";
          return (
            <li key={event.id || `${type}-${event.timestamp}-${index}`} className="relative pb-3 last:pb-0">
              <span
                className={`absolute -left-[5px] top-1.5 h-2 w-2 rounded-full border-2 border-white bg-current ${tone} dark:border-night-elevated`}
                aria-hidden
              />
              <div className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
                <span className="text-[10px] tabular-nums text-ink-muted">{formatTraceTime(event.timestamp)}</span>
                <span className={`${compact ? "text-xs" : "text-sm"} font-semibold text-ink dark:text-onDark`}>
                  {traceLabel(type)}
                </span>
              </div>
              {detail && <p className="mt-0.5 text-xs leading-5 text-ink-muted">{detail}</p>}
            </li>
          );
        })}
      </ol>
    </div>
  );
}

function RunView({
  plan,
  run,
  busy,
  runningStepId,
  nextStep,
  traceEvents,
  traceLoading,
  waitingStep,
  waitingStepRun,
  humanInput,
  dirty,
  onHumanInputChange,
  onConfirm,
  onCreateRun,
  onRunNext,
  onRunAll,
  onSubmitHumanInput,
}: {
  plan: WorkflowPlan;
  run: WorkflowRun | null;
  busy: string | null;
  runningStepId: string | null;
  nextStep: WorkflowStep | null;
  traceEvents: WorkflowTraceEvent[];
  traceLoading: boolean;
  waitingStep: WorkflowStep | null;
  waitingStepRun: WorkflowStepRun | null;
  humanInput: string;
  dirty: boolean;
  onHumanInputChange: (value: string) => void;
  onConfirm: () => void;
  onCreateRun: () => void;
  onRunNext: () => void;
  onRunAll: () => void;
  onSubmitHumanInput: () => void;
}) {
  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-warmBorder/60 px-5 py-4 dark:border-white/[0.07]">
        <div className="min-w-0">
          <h2 className="truncate text-base font-semibold text-ink dark:text-onDark">{plan.title}</h2>
          <p className="mt-1 line-clamp-2 text-xs leading-5 text-ink-muted">{plan.goal}</p>
        </div>
        <div className="flex flex-wrap gap-1.5">
          <button
            type="button"
            disabled={busy !== null || dirty || plan.status === "confirmed"}
            onClick={onConfirm}
            className="rounded-[10px] border border-[#24368f]/30 bg-[rgba(36,54,143,0.08)] px-2.5 py-1.5 text-[11px] font-semibold text-[#24368f] disabled:opacity-50">
            {busy === "confirm" ? "确认中..." : "确认计划"}
          </button>
          <button
            type="button"
            disabled={busy !== null || plan.status !== "confirmed"}
            onClick={onCreateRun}
            className="rounded-[10px] border border-success/30 bg-success/10 px-2.5 py-1.5 text-[11px] font-semibold text-success disabled:opacity-50">
            {busy === "run" ? "创建中..." : "创建 Run"}
          </button>
          <button
            type="button"
            disabled={busy !== null || !run || TERMINAL_STATUSES.has(run.status)}
            onClick={onRunAll}
            className="rounded-[10px] bg-[#20337f] px-2.5 py-1.5 text-[11px] font-semibold text-white disabled:opacity-50">
            {busy === "runAll" ? "执行中..." : "全部执行"}
          </button>
          <button
            type="button"
            disabled={busy !== null || !run || !nextStep}
            onClick={onRunNext}
            className="rounded-[10px] border border-warmBorder bg-white/30 px-2.5 py-1.5 text-[11px] font-semibold text-ink-muted disabled:opacity-50 dark:bg-white/[0.04]">
            {busy === "step" ? "执行中..." : nextStep ? "执行下一步" : "无待执行步骤"}
          </button>
        </div>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto p-4">
        <div className="space-y-3">
          {waitingStepRun && (
            <section className="rounded-[14px] border border-danger/25 bg-danger/[0.055] p-3">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="text-xs font-semibold text-danger">需要人工输入</p>
                  <p className="mt-1 text-xs leading-5 text-ink-muted">
                    {waitingStep?.name || waitingStepRun.step_id}
                    {waitingStepRun.error ? `：${waitingStepRun.error}` : ""}
                  </p>
                </div>
                <span className="rounded-full border border-danger/30 bg-white/34 px-2 py-0.5 text-[10px] font-medium text-danger">
                  waiting_user
                </span>
              </div>
              <label className="mt-3 block">
                <span className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.14em] text-ink-muted">
                  user_input
                </span>
                <textarea
                  rows={3}
                  value={humanInput}
                  onChange={(event) => onHumanInputChange(event.target.value)}
                  className="w-full resize-none rounded-[10px] border border-warmBorder bg-white/58 px-3 py-2 text-xs leading-5 text-ink outline-none transition focus:border-[#24368f]/40 focus:ring-2 focus:ring-[#24368f]/10 dark:bg-white/[0.05] dark:text-onDark"
                />
              </label>
              <div className="mt-2 flex justify-end">
                <button
                  type="button"
                  disabled={busy !== null || !humanInput.trim()}
                  onClick={onSubmitHumanInput}
                  className="rounded-[10px] bg-[#20337f] px-3 py-1.5 text-[11px] font-semibold text-white transition active:translate-y-[1px] disabled:opacity-50">
                  {busy === "humanInput" ? "提交中..." : "提交并继续"}
                </button>
              </div>
            </section>
          )}
          {plan.steps.map((step, index) => {
            const sr = stepRunFor(step, run);
            const isRunning = runningStepId === step.id && busy !== null;
            return (
              <article
                key={step.id}
                className={`overflow-hidden rounded-[14px] border p-3 transition ${
                  isRunning
                    ? "border-[#24368f]/50 bg-[rgba(36,54,143,0.05)] shadow-[0_0_0_2px_rgba(36,54,143,0.10)]"
                    : sr?.status === "completed"
                      ? "border-success/25 bg-success/[0.04]"
                      : "border-warmBorder bg-white/24 dark:bg-white/[0.035]"
                }`}>
                <div className="flex items-start gap-3">
                  <span
                    className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-semibold ${
                      isRunning ? "bg-[#24368f] text-white" : "bg-[rgba(36,54,143,0.08)] text-[#24368f]"
                    }`}>
                    {isRunning ? (
                      <span className="inline-block h-3 w-3 animate-spin rounded-full border-2 border-white border-t-transparent" />
                    ) : (
                      index + 1
                    )}
                  </span>
                  <div className="min-w-0 flex-1 overflow-hidden">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <h3 className="text-sm font-semibold text-ink dark:text-onDark">{step.name}</h3>
                      <span className="rounded-full border border-warmBorder px-1.5 py-0.5 text-[10px] text-ink-muted">
                        {step.kind}
                      </span>
                      {sr && (
                        <span className={`rounded-full border px-1.5 py-0.5 text-[10px] font-medium ${statusTone(sr.status)}`}>
                          {sr.status}
                        </span>
                      )}
                    </div>
                    <p className="mt-1 text-xs leading-5 text-ink-muted">{step.expected_output}</p>
                    {step.teaching_note && (
                      <p className="mt-2 rounded-[10px] border border-[#24368f]/18 bg-[rgba(36,54,143,0.055)] px-2.5 py-2 text-xs leading-5 text-[#24368f]">
                        教学观察点：{step.teaching_note}
                      </p>
                    )}
                    {sr?.output && (
                      <details className="mt-2 rounded-[10px] border border-warmBorder bg-white/40 px-3 py-2.5 dark:bg-black/20">
                        <summary className="cursor-pointer text-xs font-semibold text-ink dark:text-onDark">
                          输出摘要：{summarizeText(sr.output, 100)}
                        </summary>
                        <div className="mt-2 max-h-64 overflow-y-auto">
                          <Markdown content={sr.output} />
                        </div>
                      </details>
                    )}
                    {sr?.error && (
                      <p className="mt-2 overflow-hidden rounded-[10px] border border-danger/25 bg-danger/[0.06] px-2.5 py-2 text-xs leading-5 text-danger">
                        {sr.error}
                      </p>
                    )}
                  </div>
                </div>
              </article>
              );
            })}
          <TraceTimeline events={traceEvents} loading={traceLoading} />
        </div>
      </div>
    </div>
  );
}

export function WorkflowStudio({ toast }: { toast: Toast }) {
  return <WorkflowPanel toast={toast} />;
}
