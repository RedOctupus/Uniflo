import { useCallback, useEffect, useMemo, useState } from "react";
import {
  confirmWorkflowPlan,
  createWorkflowPlan,
  createWorkflowRun,
  fetchWorkflowPlans,
  fetchWorkflowRuns,
  resumeWorkflowRun,
  runWorkflowStep,
  type WorkflowPlan,
  type WorkflowRun,
  type WorkflowStep,
  type WorkflowStepRun,
} from "@/lib/api";
import { markdownToHtml } from "@/lib/markdown";

type Toast = (message: string, tone?: "ok" | "err" | "info") => void;

/* ─── Markdown prose renderer ──────────────────────────────────────────── */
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

/* ─── Constants ─────────────────────────────────────────────────────────── */
const PANEL =
  "rounded-[20px] border border-white/55 bg-white/35 shadow-[0_24px_70px_rgba(70,54,95,0.12),inset_0_1px_0_rgba(255,255,255,0.62)] backdrop-blur-xl dark:border-white/[0.08] dark:bg-white/[0.055] dark:shadow-[0_24px_70px_rgba(0,0,0,0.32),inset_0_1px_0_rgba(255,255,255,0.06)]";

const TERMINAL_STATUSES = new Set(["completed", "failed", "cancelled", "blocked"]);

/* ─── Pure helpers ──────────────────────────────────────────────────────── */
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

function nextRunnableStep(
  plan: WorkflowPlan | null,
  run: WorkflowRun | null,
): WorkflowStep | null {
  if (!plan || !run) return null;
  return plan.steps.find((s) => stepRunFor(s, run)?.status !== "completed") ?? null;
}

function flowHint(plan: WorkflowPlan | null, run: WorkflowRun | null): string {
  if (!plan) return "① 在左侧生成或创建一个计划";
  if (plan.status === "draft") return "② 点击「确认计划」，然后创建 Run 开始执行";
  if (plan.status === "confirmed" && !run) return "③ 点击「创建 Run」";
  if (run?.status === "created")
    return "④ 点击「全部执行」一键运行，或「执行下一步」逐步观察";
  if (run?.status === "running") return "执行中，步骤完成后输出会出现在对应卡片里…";
  if (run?.status === "completed") return "✓ 执行完成，学习成果已在右侧展示";
  if (run && ["failed", "blocked"].includes(run.status)) return "执行遇到问题，查看步骤错误信息";
  return "";
}

function learningOutcome(run: WorkflowRun | null): string | null {
  if (!run || run.status !== "completed") return null;
  const out = run.outputs as Record<string, unknown>;
  const val = out?.learning_summary ?? out?.demo_result ?? run.final_output ?? null;
  return val != null ? String(val) : null;
}

/* ─── Preset plan ───────────────────────────────────────────────────────── */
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

type WorkflowPanelProps = {
  toast: Toast;
  workspaceId?: string;
};

/* ─── Component ─────────────────────────────────────────────────────────── */
export function WorkflowPanel({ toast, workspaceId }: WorkflowPanelProps) {
  const [plans, setPlans] = useState<WorkflowPlan[]>([]);
  const [runs, setRuns] = useState<WorkflowRun[]>([]);
  const [selectedPlanId, setSelectedPlanId] = useState("");
  const [selectedRunId, setSelectedRunId] = useState("");
  const [goal, setGoal] = useState("给 AI 专业学生演示一个 Agent 如何规划并完成资料整理任务");
  const [busy, setBusy] = useState<string | null>(null);
  const [runningStepId, setRunningStepId] = useState<string | null>(null);
  /* layout toggles */
  const [planListOpen, setPlanListOpen] = useState(true);
  const [headerOpen, setHeaderOpen] = useState(true);

  const selectedPlan = useMemo(
    () => plans.find((p) => p.id === selectedPlanId) ?? plans[0] ?? null,
    [plans, selectedPlanId],
  );
  const selectedRun = useMemo(
    () =>
      runs.find((r) => r.id === selectedRunId) ??
      runs.find((r) => r.plan_id === selectedPlan?.id) ??
      null,
    [runs, selectedRunId, selectedPlan?.id],
  );
  const nextStep = nextRunnableStep(selectedPlan, selectedRun);
  const hint = flowHint(selectedPlan, selectedRun);
  const outcome = learningOutcome(selectedRun);

  /* ── Data fetching ──────────────────────────────────────────────────── */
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

  useEffect(() => {
    void refresh().catch((err) => toast(err instanceof Error ? err.message : String(err), "err"));
  }, [refresh, toast]);

  const patchRun = useCallback((updated: WorkflowRun) => {
    setRuns((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
    setSelectedRunId(updated.id);
  }, []);

  /* ── Actions ────────────────────────────────────────────────────────── */
  const createPreset = async () => {
    setBusy("preset");
    try {
      const plan = await createWorkflowPlan({
        workspace_id: workspaceId,
        plan: { ...agentLabPlan(), workspace_id: workspaceId },
      });
      await refresh();
      setSelectedPlanId(plan.id);
      toast("Agent Lab 示例计划已创建", "ok");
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
      toast("教学工作流计划已生成", "ok");
    } catch (err) {
      toast(err instanceof Error ? err.message : String(err), "err");
    } finally {
      setBusy(null);
    }
  };

  const confirmPlan = async () => {
    if (!selectedPlan) return;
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
    try {
      const run = await runWorkflowStep(selectedRun.id, nextStep.id);
      patchRun(run);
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
    try {
      let current = selectedRun;
      while (!TERMINAL_STATUSES.has(current.status)) {
        const nextPending = current.step_runs.find(
          (sr) => !["completed", "failed", "blocked"].includes(sr.status),
        );
        if (!nextPending) break;
        setRunningStepId(nextPending.step_id);
        current = await resumeWorkflowRun(current.id);
        patchRun(current);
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

  /* ─── Render ─────────────────────────────────────────────────────────── */
  return (
    /* outer: flex column, no extra padding (Layout already provides p-4 md:p-6) */
    <div className="flex min-h-0 w-full flex-col gap-3 overflow-x-hidden">

      {/* ── Header card (collapsible) ─────────────────────────────────── */}
      <section className={`${PANEL} shrink-0 overflow-hidden`}>
        {/* compact always-visible bar */}
        <div className="flex flex-wrap items-center gap-3 px-5 py-3.5">
          <div className="min-w-0 flex-1">
            <p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-[#24368f] dark:text-onDark/70">
              Flow Workspace Workflow
            </p>
            <h1 className="mt-0.5 text-lg font-semibold tracking-tight text-ink dark:text-onDark">
              当前工作空间的 Plan + Workflow 控制台
            </h1>
          </div>
          <div className="flex shrink-0 flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={busy !== null}
              onClick={() => void createPreset()}
              className="rounded-[10px] bg-[#20337f] px-3 py-1.5 text-xs font-semibold text-white shadow-[0_8px_18px_rgba(32,51,127,0.16)] disabled:opacity-50">
              {busy === "preset" ? "创建中…" : "+ Agent Lab 示例"}
            </button>
            <button
              type="button"
              disabled={busy !== null}
              onClick={() => void refresh()}
              className="rounded-[10px] border border-warmBorder bg-white/30 px-3 py-1.5 text-xs font-semibold text-ink-muted hover:text-ink disabled:opacity-50 dark:bg-white/[0.04]">
              刷新
            </button>
            <button
              type="button"
              onClick={() => setHeaderOpen((v) => !v)}
              className="rounded-[10px] border border-warmBorder bg-white/30 px-3 py-1.5 text-xs font-semibold text-ink-muted hover:text-ink dark:bg-white/[0.04]">
              {headerOpen ? "收起" : "LLM 生成 ▾"}
            </button>
          </div>
        </div>

        {/* expandable: LLM generate */}
        {headerOpen && (
          <div className="border-t border-warmBorder/60 bg-[rgba(255,250,246,0.24)] px-5 py-4 dark:border-white/[0.07] dark:bg-white/[0.025]">
            <p className="mb-1.5 text-xs font-semibold text-ink dark:text-onDark">
              生成教学场景计划
            </p>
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
                {busy === "generate" ? "生成中…" : "用 LLM 生成"}
              </button>
            </div>
          </div>
        )}
      </section>

      {/* ── Main row: plan list + plan detail ────────────────────────── */}
      <div className="flex min-h-0 min-w-0 flex-1 gap-3 overflow-hidden">

        {/* Plan list sidebar (collapsible) */}
        {planListOpen ? (
          <aside
            className={`${PANEL} flex w-[260px] shrink-0 flex-col overflow-hidden xl:w-[290px]`}>
            <div className="flex shrink-0 items-center justify-between border-b border-warmBorder/60 px-4 py-3 dark:border-white/[0.07]">
              <div>
                <h2 className="text-sm font-semibold text-ink dark:text-onDark">计划列表</h2>
                <p className="text-[10px] text-ink-muted">{plans.length} 个 WorkflowPlan</p>
              </div>
              <button
                type="button"
                onClick={() => setPlanListOpen(false)}
                title="收起计划列表"
                className="rounded-[8px] border border-warmBorder bg-white/30 px-2 py-1 text-[10px] text-ink-muted hover:text-ink dark:bg-white/[0.04]">
                ←
              </button>
            </div>
            <div className="min-h-0 flex-1 overflow-y-auto p-3">
              {plans.length === 0 ? (
                <p className="rounded-[12px] border border-dashed border-warmBorder p-4 text-xs text-ink-muted">
                  暂无计划。点击「+ Agent Lab 示例」开始。
                </p>
              ) : (
                <div className="space-y-2">
                  {plans.map((plan) => (
                    <button
                      key={plan.id}
                      type="button"
                      onClick={() => setSelectedPlanId(plan.id)}
                      className={`w-full overflow-hidden rounded-[12px] border p-3 text-left transition active:translate-y-[1px] ${
                        selectedPlan?.id === plan.id
                          ? "border-[#24368f]/35 bg-[rgba(36,54,143,0.08)]"
                          : "border-warmBorder bg-white/26 hover:bg-white/38 dark:bg-white/[0.035]"
                      }`}>
                      <div className="flex min-w-0 items-start justify-between gap-2">
                        <p className="min-w-0 truncate text-sm font-semibold text-ink dark:text-onDark">
                          {plan.title}
                        </p>
                        <span
                          className={`shrink-0 rounded-full border px-1.5 py-0.5 text-[9px] font-medium ${statusTone(plan.status)}`}>
                          {plan.status}
                        </span>
                      </div>
                      <p className="mt-1 line-clamp-2 text-[11px] leading-4 text-ink-muted">
                        {plan.goal}
                      </p>
                      <div className="mt-2 flex flex-wrap gap-1 text-[9px] text-ink-muted">
                        <span className="rounded-full border border-warmBorder px-1.5 py-0.5">
                          {plan.scenario}
                        </span>
                        <span className="rounded-full border border-warmBorder px-1.5 py-0.5">
                          {plan.steps.length} steps
                        </span>
                      </div>
                    </button>
                  ))}
                </div>
              )}
            </div>
          </aside>
        ) : (
          /* collapsed plan list: thin button strip */
          <button
            type="button"
            onClick={() => setPlanListOpen(true)}
            title="展开计划列表"
            className={`${PANEL} flex w-8 shrink-0 items-center justify-center rounded-[16px] text-[10px] text-ink-muted hover:text-ink`}>
            <span className="-rotate-90 whitespace-nowrap font-semibold tracking-wide">
              计划列表 →
            </span>
          </button>
        )}

        {/* Plan detail (flex-1, strictly min-w-0) */}
        <section className={`${PANEL} flex min-w-0 flex-1 flex-col overflow-hidden`}>
          {!selectedPlan ? (
            <div className="flex flex-1 items-center justify-center p-8 text-sm text-ink-muted">
              {planListOpen
                ? "选择或创建一个 WorkflowPlan。"
                : "展开左侧计划列表，选择或创建一个计划。"}
            </div>
          ) : (
            <>
              {/* ── Plan header (shrink-0) ─────────────────────────── */}
              <div className="shrink-0 border-b border-warmBorder/60 px-5 py-3 dark:border-white/[0.07]">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex min-w-0 flex-wrap items-center gap-2">
                      <h2 className="min-w-0 truncate text-base font-semibold text-ink dark:text-onDark">
                        {selectedPlan.title}
                      </h2>
                      <span
                        className={`shrink-0 rounded-full border px-2 py-0.5 text-[10px] font-medium ${statusTone(selectedPlan.status)}`}>
                        {selectedPlan.status}
                      </span>
                    </div>
                    <p className="mt-0.5 line-clamp-2 text-xs leading-5 text-ink-muted">
                      {selectedPlan.goal}
                    </p>
                    {hint && (
                      <p className="mt-1 text-[11px] text-[#24368f] dark:text-onDark/70">{hint}</p>
                    )}
                  </div>
                  {/* action buttons */}
                  <div className="flex shrink-0 flex-wrap gap-1.5">
                    <button
                      type="button"
                      disabled={busy !== null || selectedPlan.status === "confirmed"}
                      onClick={() => void confirmPlan()}
                      className="rounded-[10px] border border-[#24368f]/30 bg-[rgba(36,54,143,0.08)] px-2.5 py-1.5 text-[11px] font-semibold text-[#24368f] disabled:opacity-50">
                      {busy === "confirm" ? "确认中…" : "确认计划"}
                    </button>
                    <button
                      type="button"
                      disabled={busy !== null || selectedPlan.status !== "confirmed"}
                      onClick={() => void createRun()}
                      className="rounded-[10px] border border-success/30 bg-success/10 px-2.5 py-1.5 text-[11px] font-semibold text-success disabled:opacity-50">
                      {busy === "run" ? "创建中…" : "创建 Run"}
                    </button>
                    <button
                      type="button"
                      disabled={
                        busy !== null ||
                        !selectedRun ||
                        TERMINAL_STATUSES.has(selectedRun.status)
                      }
                      onClick={() => void runAll()}
                      className="rounded-[10px] bg-[#20337f] px-2.5 py-1.5 text-[11px] font-semibold text-white disabled:opacity-50">
                      {busy === "runAll" ? "执行中…" : "全部执行"}
                    </button>
                    <button
                      type="button"
                      disabled={busy !== null || !selectedRun || !nextStep}
                      onClick={() => void runNextStep()}
                      className="rounded-[10px] border border-warmBorder bg-white/30 px-2.5 py-1.5 text-[11px] font-semibold text-ink-muted disabled:opacity-50 dark:bg-white/[0.04]">
                      {busy === "step" ? "执行中…" : nextStep ? "执行下一步" : "无待执行步骤"}
                    </button>
                  </div>
                </div>
              </div>

              {/* ── Content grid (flex-1, scrolls independently) ─────── */}
              <div className="flex min-h-0 flex-1 gap-0 overflow-hidden">

                {/* Steps column */}
                <div className="min-w-0 flex-1 overflow-y-auto p-4">
                  <div className="space-y-3">
                    {selectedPlan.steps.map((step, index) => {
                      const sr = stepRunFor(step, selectedRun);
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
                            {/* step number / spinner */}
                            <span
                              className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-semibold ${
                                isRunning
                                  ? "bg-[#24368f] text-white"
                                  : "bg-[rgba(36,54,143,0.08)] text-[#24368f]"
                              }`}>
                              {isRunning ? (
                                <span className="inline-block h-3 w-3 animate-spin rounded-full border-2 border-white border-t-transparent" />
                              ) : (
                                index + 1
                              )}
                            </span>

                            <div className="min-w-0 flex-1 overflow-hidden">
                              <div className="flex flex-wrap items-center gap-1.5">
                                <h3 className="text-sm font-semibold text-ink dark:text-onDark">
                                  {step.name}
                                </h3>
                                <span className="rounded-full border border-warmBorder px-1.5 py-0.5 text-[10px] text-ink-muted">
                                  {step.kind}
                                </span>
                                {sr && (
                                  <span
                                    className={`rounded-full border px-1.5 py-0.5 text-[10px] font-medium ${statusTone(sr.status)}`}>
                                    {sr.status}
                                  </span>
                                )}
                              </div>

                              <p className="mt-1 text-xs leading-5 text-ink-muted">
                                {step.expected_output}
                              </p>

                              {step.teaching_note && (
                                <p className="mt-2 rounded-[10px] border border-[#24368f]/18 bg-[rgba(36,54,143,0.055)] px-2.5 py-2 text-xs leading-5 text-[#24368f]">
                                  <span className="font-semibold">教学观察点：</span>
                                  {step.teaching_note}
                                </p>
                              )}

                              {sr?.output && (
                                <div className="mt-2">
                                  <p className="mb-1 text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-muted">
                                    输出
                                  </p>
                                  <div className="max-h-64 overflow-y-auto rounded-[10px] border border-warmBorder bg-white/40 px-3 py-2.5 dark:bg-black/20">
                                    <Markdown content={sr.output} />
                                  </div>
                                </div>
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
                  </div>
                </div>

                {/* Run sidebar */}
                <div className="w-[280px] shrink-0 overflow-y-auto border-l border-warmBorder/50 p-4 dark:border-white/[0.07] xl:w-[310px]">
                  <h3 className="mb-3 text-sm font-semibold text-ink dark:text-onDark">当前 Run</h3>

                  {selectedRun ? (
                    <div className="space-y-3">
                      <div className="flex flex-wrap gap-1.5">
                        <span
                          className={`rounded-full border px-2 py-0.5 text-[10px] font-medium ${statusTone(selectedRun.status)}`}>
                          {selectedRun.status}
                        </span>
                        <span className="min-w-0 rounded-full border border-warmBorder px-2 py-0.5 text-[10px] text-ink-muted">
                          {selectedRun.id}
                        </span>
                      </div>

                      {/* Learning outcome */}
                      {outcome && (
                        <div className="rounded-[12px] border border-success/30 bg-success/[0.07] p-3">
                          <p className="mb-2 text-xs font-semibold text-success">学习成果</p>
                          <div className="max-h-52 overflow-y-auto">
                            <Markdown content={outcome} />
                          </div>
                        </div>
                      )}

                      {/* Raw outputs */}
                      <div>
                        <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-muted">
                          Outputs
                        </p>
                        <pre className="max-h-72 overflow-auto whitespace-pre-wrap break-all rounded-[12px] border border-warmBorder bg-white/40 p-3 text-[10px] leading-5 text-ink dark:bg-black/20 dark:text-onDark">
                          {JSON.stringify(selectedRun.outputs, null, 2)}
                        </pre>
                      </div>
                    </div>
                  ) : (
                    <p className="text-xs leading-6 text-ink-muted">
                      确认计划后创建 Run，就能看到 StepRun 状态与 outputs。
                    </p>
                  )}
                </div>
              </div>
            </>
          )}
        </section>
      </div>
    </div>
  );
}

export function WorkflowStudio({ toast }: { toast: Toast }) {
  return <WorkflowPanel toast={toast} />;
}
