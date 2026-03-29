import { useEffect, useMemo, useState } from "react";
import { getWorkflowResult, getWorkflowStatus, listSkills, submitWorkflow } from "../../services/api";
import type { SkillManifest, TraceRecord, WorkflowTask } from "../../types/chat";
import "./WorkflowSkillsPage.css";

const defaultScenario = "我下周去杭州出差两天，帮我整理合适的酒店、小红书出行攻略，并给我一个简洁方案";

export default function WorkflowSkillsPage() {
  const [activeTab, setActiveTab] = useState<"workflows" | "skills">("workflows");
  const [skills, setSkills] = useState<SkillManifest[]>([]);
  const [workflowRequest, setWorkflowRequest] = useState(defaultScenario);
  const [task, setTask] = useState<WorkflowTask | null>(null);
  const [traces, setTraces] = useState<TraceRecord[]>([]);
  const [summary, setSummary] = useState<string>("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string>("");

  useEffect(() => {
    void listSkills()
      .then(setSkills)
      .catch((err: unknown) => setError(err instanceof Error ? err.message : String(err)));
  }, []);

  useEffect(() => {
    if (!task || task.status === "completed" || task.status === "failed") {
      return;
    }
    const timer = window.setInterval(() => {
      void getWorkflowStatus(task.task_id)
        .then(({ task: nextTask, traces: nextTraces }) => {
          setTask(nextTask);
          setTraces(nextTraces);
          if (nextTask.status === "completed") {
            void getWorkflowResult(nextTask.task_id).then((result) => {
              setTask(result.task);
              setTraces(result.traces);
              try {
                const parsed = result.task.result_json ? JSON.parse(result.task.result_json) : null;
                setSummary(parsed?.state?.final_result?.summary ?? "");
              } catch {
                setSummary("");
              }
            });
          }
        })
        .catch((err: unknown) => setError(err instanceof Error ? err.message : String(err)));
    }, 1500);
    return () => window.clearInterval(timer);
  }, [task]);

  const groupedSkills = useMemo(() => {
    return skills.reduce<Record<string, SkillManifest[]>>((acc, skill) => {
      const key = `${skill.platform}:${skill.category}`;
      acc[key] = [...(acc[key] ?? []), skill];
      return acc;
    }, {});
  }, [skills]);

  async function handleSubmitWorkflow() {
    setLoading(true);
    setError("");
    setSummary("");
    try {
      const created = await submitWorkflow(workflowRequest);
      const initial = await getWorkflowStatus(created.task_id);
      setTask(initial.task);
      setTraces(initial.traces);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="workflow-skills-content">
      <div className="workflow-skills-header">
        <h2>工作流与 Skills</h2>
        <span className="workflow-skills-subtitle">这一页已接到当前后端的 `/skills` 与 `/workflow/*`。</span>
      </div>

      <div className="workflow-skills-tabs">
        <button className={`workflow-tab ${activeTab === "workflows" ? "active" : ""}`} onClick={() => setActiveTab("workflows")} type="button">
          Workflows
        </button>
        <button className={`workflow-tab ${activeTab === "skills" ? "active" : ""}`} onClick={() => setActiveTab("skills")} type="button">
          Skills
        </button>
      </div>

      {error ? <div className="workflow-error">{error}</div> : null}

      {activeTab === "workflows" ? (
        <div className="workflow-panel">
          <div className="workflow-card">
            <div className="workflow-card-title">提交验证场景</div>
            <div className="workflow-card-meta">直接调用当前 `/workflow/submit` 主链。</div>
            <textarea
              className="workflow-textarea"
              value={workflowRequest}
              onChange={(event) => setWorkflowRequest(event.target.value)}
            />
            <button className="workflow-submit" type="button" onClick={handleSubmitWorkflow} disabled={loading}>
              {loading ? "提交中..." : "提交 Workflow"}
            </button>
          </div>

          <div className="workflow-card">
            <div className="workflow-card-title">任务状态</div>
            {task ? (
              <>
                <div className="workflow-status-grid">
                  <div><strong>task_id</strong><span>{task.task_id}</span></div>
                  <div><strong>status</strong><span>{task.status}</span></div>
                  <div><strong>workflow_id</strong><span>{task.workflow_id || "-"}</span></div>
                  <div><strong>updated_at</strong><span>{task.updated_at}</span></div>
                </div>
                {summary ? <div className="workflow-summary">summary: {summary}</div> : null}
                <div className="workflow-traces">
                  {traces.map((trace) => (
                    <div key={`${trace.task_id}-${trace.step_id}`} className="workflow-trace-item">
                      <div className="trace-step">{trace.step_id}</div>
                      <div className="trace-output">{trace.output_summary}</div>
                    </div>
                  ))}
                </div>
              </>
            ) : (
              <div className="workflow-empty">尚未提交任务。</div>
            )}
          </div>
        </div>
      ) : (
        <div className="workflow-skills-list">
          {Object.entries(groupedSkills).map(([group, manifests]) => (
            <div key={group} className="workflow-card">
              <div className="workflow-card-title">{group}</div>
              {manifests.map((skill) => (
                <div key={skill.skill_id} className="skill-row">
                  <div>
                    <div className="skill-name">{skill.name}</div>
                    <div className="skill-desc">{skill.description || "无描述"}</div>
                  </div>
                  <span className="workflow-badge">{skill.status}</span>
                </div>
              ))}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
