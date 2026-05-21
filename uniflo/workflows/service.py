"""WorkflowPlan v1 persistence and serial execution service."""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from typing import Any

from loguru import logger

from uniflo.trace.store import TraceStore
from uniflo.workflows.models import (
    WorkflowPlan,
    WorkflowRun,
    WorkflowStep,
    WorkflowStepRun,
    validate_workflow_plan,
)
from uniflo.workflows.store import (
    WorkflowPlanStore,
    WorkflowRunStore,
    new_workflow_plan_id,
    new_workflow_run_id,
    utc_now,
)


def _assistant_reply_text(value: Any) -> str:
    if value is None:
        return ""
    if hasattr(value, "content"):
        return str(getattr(value, "content") or "")
    return str(value)


def _jsonable(value: Any) -> Any:
    try:
        json.dumps(value, ensure_ascii=False)
        return value
    except TypeError:
        return str(value)


class WorkflowService:
    """Durable workflow plan and serial StepRun executor."""

    def __init__(
        self,
        *,
        plan_store: WorkflowPlanStore,
        run_store: WorkflowRunStore,
        trace_store: TraceStore | None = None,
    ) -> None:
        self.plan_store = plan_store
        self.run_store = run_store
        self.trace_store = trace_store

    @classmethod
    def for_runtime_workspace(cls, workspace: Path) -> "WorkflowService":
        return cls(
            plan_store=WorkflowPlanStore(workspace / "workflows" / "plans.json"),
            run_store=WorkflowRunStore(workspace / "workflows" / "runs.json"),
            trace_store=TraceStore(workspace / "trace" / "events.jsonl"),
        )

    def save_plan(self, plan: dict[str, Any]) -> WorkflowPlan:
        raw = dict(plan)
        raw.setdefault("id", raw.get("workflow_id") or new_workflow_plan_id())
        normalized, errors = validate_workflow_plan(raw)
        if normalized is None or errors:
            raise ValueError("; ".join(errors))
        existing = self.plan_store.get(normalized.id)
        if existing is None:
            return self.plan_store.create(normalized)
        return self.plan_store.update(normalized.id, lambda _old: normalized)

    async def generate_plan(
        self,
        *,
        provider: Any,
        goal: str,
        user_input: str,
        title: str | None = None,
        scenario: str = "general",
        variables: dict[str, Any] | None = None,
        workspace_id: str | None = None,
    ) -> WorkflowPlan:
        """Generate a WorkflowPlan v1 with an LLM provider."""
        from uniflo.workspaces.service import (
            _execution_plan_dict_from_llm_response,
            _clip_text_for_llm_plan,
        )

        scenario_hint = ""
        if scenario == "education.agent_lab":
            scenario_hint = (
                "教学场景要求：每个步骤必须带 teaching_note，解释学生应观察的 Agent 概念；"
                "至少包含一个 reflection 步骤，用于总结规划、工具、上下文和结果。"
            )
        schema_hint = (
            '{"id":"wf_x","title":"标题","goal":"目标","scenario":"general|education.agent_lab",'
            '"variables":{},"created_from":{"source":"api"},'
            '"steps":[{"id":"step_1","name":"步骤名称","kind":"agent|skill|tool|human|reflection",'
            '"input":"本步骤输入","expected_output":"可验证产出","depends_on":[],'
            '"output_key":"step_1","teaching_note":"教学说明，可选"}]}\n'
            "约束：3-7 个步骤；id 唯一；后续步骤如使用前序输出，depends_on 必须列出前序 id。"
        )
        user_prompt = (
            "根据以下信息生成 WorkflowPlan v1。只输出单个 JSON 对象，不要 markdown。\n\n"
            f"标题：{_clip_text_for_llm_plan(title or goal, 240)}\n"
            f"目标：{_clip_text_for_llm_plan(goal, 2400)}\n"
            f"用户输入：{_clip_text_for_llm_plan(user_input, 5200)}\n"
            f"场景：{scenario}\n"
            f"变量：{json.dumps(variables or {}, ensure_ascii=False)}\n"
            f"{scenario_hint}\n\n"
            f"JSON schema 示例：\n{schema_hint}"
        )
        messages = [
            {
                "role": "system",
                "content": "你是 OpenUniflo 的 WorkflowPlan v1 规划器。输出必须是合法 JSON 对象。",
            },
            {"role": "user", "content": user_prompt},
        ]
        response = await provider.chat_with_retry(
            messages=messages,
            max_tokens=8192,
            temperature=0.15,
            reasoning_effort=None,
        )
        if getattr(response, "finish_reason", "") == "error":
            raise ValueError(f"LLM error: {(getattr(response, 'content', '') or '')[:300]}")
        plan = _execution_plan_dict_from_llm_response(response)
        if plan is None:
            raise ValueError("LLM returned no parseable WorkflowPlan JSON")
        plan.setdefault("id", new_workflow_plan_id())
        plan.setdefault("scenario", scenario)
        plan.setdefault("workspace_id", workspace_id)
        plan.setdefault("variables", variables or {})
        plan.setdefault("created_from", {"source": "api", "workspace_id": workspace_id})
        if scenario == "education.agent_lab":
            plan = self._ensure_agent_lab_teaching_notes(plan)
        return self.save_plan(plan)

    def _ensure_agent_lab_teaching_notes(self, plan: dict[str, Any]) -> dict[str, Any]:
        steps = plan.get("steps")
        if not isinstance(steps, list):
            return plan
        next_steps: list[Any] = []
        has_reflection = False
        for index, step in enumerate(steps):
            if not isinstance(step, dict):
                next_steps.append(step)
                continue
            merged = dict(step)
            kind = str(merged.get("kind") or "agent")
            has_reflection = has_reflection or kind == "reflection"
            merged.setdefault(
                "teaching_note",
                f"观察第 {index + 1} 步如何把任务拆成可执行输入、工具选择和可验证产出。",
            )
            next_steps.append(merged)
        if not has_reflection and next_steps:
            last_id = str(next_steps[-1].get("id") if isinstance(next_steps[-1], dict) else "step_final")
            next_steps.append(
                {
                    "id": "reflection",
                    "kind": "reflection",
                    "name": "学习反思与概念总结",
                    "input": "基于前序步骤输出，总结本次 Agent 规划、执行、工具使用和结果质量。",
                    "expected_output": "学习总结 + 关键 Agent 概念解释",
                    "depends_on": [last_id],
                    "output_key": "reflection",
                    "teaching_note": "帮助学生把执行轨迹转换为可复述的 Agent 工作原理。",
                }
            )
        plan["steps"] = next_steps
        return plan

    def confirm_plan(self, plan_id: str) -> WorkflowPlan:
        def _confirm(plan: WorkflowPlan) -> WorkflowPlan:
            plan.status = "confirmed"
            return plan

        return self.plan_store.update(plan_id, _confirm)

    def create_run(self, *, plan_id: str, workspace_id: str | None = None) -> WorkflowRun:
        plan = self.plan_store.get(plan_id)
        if plan is None:
            raise KeyError(plan_id)
        if plan.status != "confirmed":
            raise ValueError("workflow plan must be confirmed before execution")
        now = utc_now()
        run = WorkflowRun(
            id=new_workflow_run_id(),
            plan_id=plan.id,
            workspace_id=workspace_id,
            status="created",
            step_runs=[WorkflowStepRun(step_id=step.id, input=step.input) for step in plan.steps],
            outputs={},
            final_output=None,
            error=None,
            created_at=now,
            updated_at=now,
        )
        created = self.run_store.create(run)
        self._trace(created.id, "workflow_run_created", {"plan_id": plan.id, "workspace_id": workspace_id})
        return created

    async def run_step(
        self,
        *,
        run_id: str,
        step_id: str,
        agent_loop: Any,
        timeout_s: float = 900.0,
        user_input: str | None = None,
    ) -> WorkflowRun:
        run = self.run_store.get(run_id)
        if run is None:
            raise KeyError(run_id)
        plan = self.plan_store.get(run.plan_id)
        if plan is None:
            raise KeyError(run.plan_id)
        step = next((item for item in plan.steps if item.id == step_id), None)
        if step is None:
            raise KeyError(step_id)

        blocked = self._blocked_reason(plan, run, step)
        if blocked:
            return self._mark_step_terminal(run.id, step.id, status="blocked", error=blocked)

        if step.kind == "human":
            if user_input and user_input.strip():
                return self._mark_step_completed(run.id, step, user_input.strip())
            detail = "This workflow step requires human input before it can continue."
            return self._mark_step_terminal(run.id, step.id, status="waiting_user", error=detail)

        self._set_step_running(run.id, step.id)
        current = self.run_store.get(run.id) or run
        self._trace(run.id, "workflow_step_started", {"step_id": step.id, "kind": step.kind, "name": step.name})
        prompt = self._step_prompt(plan, current, step, user_input=user_input)
        last_activity_at = time.monotonic()

        def _touch_activity() -> None:
            nonlocal last_activity_at
            last_activity_at = time.monotonic()

        async def _on_step_progress(*_args: Any, **_kwargs: Any) -> None:
            _touch_activity()

        async def _on_step_stream(_delta: str) -> None:
            _touch_activity()

        async def _on_step_stream_end(*_args: Any, **_kwargs: Any) -> None:
            _touch_activity()

        task = asyncio.create_task(
            agent_loop.process_direct(
                prompt,
                session_key=f"workflow:{run.id}",
                workspace_id=run.workspace_id,
                on_progress=_on_step_progress,
                on_stream=_on_step_stream,
                on_stream_end=_on_step_stream_end,
            )
        )
        try:
            while True:
                if task.done():
                    outbound = await task
                    break
                idle_for = time.monotonic() - last_activity_at
                remaining = max(0.0, float(timeout_s) - idle_for)
                if remaining <= 0:
                    task.cancel()
                    try:
                        await task
                    except asyncio.CancelledError:
                        pass
                    raise asyncio.TimeoutError
                try:
                    await asyncio.wait_for(asyncio.shield(task), timeout=min(1.0, remaining))
                except asyncio.TimeoutError:
                    continue
        except asyncio.TimeoutError:
            logger.warning("workflow step {} idle timed out after {}s", step.id, timeout_s)
            return self._mark_step_terminal(
                run.id,
                step.id,
                status="failed",
                error=f"Idle timeout after {timeout_s:g}s without progress",
            )
        except Exception as exc:  # noqa: BLE001 - store error for retry UX.
            logger.exception("workflow step {} failed", step.id)
            return self._mark_step_terminal(run.id, step.id, status="failed", error=f"{type(exc).__name__}: {exc}")

        output = _assistant_reply_text(outbound)
        return self._mark_step_completed(run.id, step, output)

    async def resume_run(
        self,
        *,
        run_id: str,
        agent_loop: Any,
        timeout_s: float = 900.0,
        user_input: str | None = None,
    ) -> WorkflowRun:
        run = self.run_store.get(run_id)
        if run is None:
            raise KeyError(run_id)
        plan = self.plan_store.get(run.plan_id)
        if plan is None:
            raise KeyError(run.plan_id)

        current = run
        for step in plan.steps:
            step_run = self._step_run(current, step.id)
            if step_run and step_run.status == "completed":
                continue
            current = await self.run_step(
                run_id=current.id,
                step_id=step.id,
                agent_loop=agent_loop,
                timeout_s=timeout_s,
                user_input=user_input,
            )
            latest = self._step_run(current, step.id)
            if latest and latest.status != "completed":
                return current
        return self._finalize_if_complete(current.id)

    def run_payload(self, run_id: str) -> dict[str, Any]:
        run = self.run_store.get(run_id)
        if run is None:
            raise KeyError(run_id)
        plan = self.plan_store.get(run.plan_id)
        traces = self.trace_store.list_for_run(run.id) if self.trace_store is not None else []
        return {
            "run": run.to_dict(),
            "plan": plan.to_dict() if plan else None,
            "trace": [event.to_dict() for event in traces],
        }

    def _blocked_reason(self, plan: WorkflowPlan, run: WorkflowRun, step: WorkflowStep) -> str | None:
        prior_ids = [item.id for item in plan.steps[: plan.steps.index(step)]]
        required_ids = step.depends_on or prior_ids
        by_id = {item.step_id: item for item in run.step_runs}
        for dep_id in required_ids:
            dep = by_id.get(dep_id)
            if dep is None:
                return f"Dependency {dep_id} has no StepRun."
            if dep.status == "completed":
                continue
            if dep.status in {"failed", "blocked", "waiting_user"}:
                return f"Dependency {dep_id} is {dep.status}."
            return f"Dependency {dep_id} is not completed."
        return None

    def _step_prompt(
        self,
        plan: WorkflowPlan,
        run: WorkflowRun,
        step: WorkflowStep,
        *,
        user_input: str | None,
    ) -> str:
        outputs_block = json.dumps(run.outputs, ensure_ascii=False, indent=2)
        parts = [
            f"请执行 OpenUniflo WorkflowPlan v1 中的单个步骤：{step.name}",
            f"工作流目标：{plan.goal}",
            f"场景：{plan.scenario}",
            f"步骤类型：{step.kind}",
            f"步骤输入：{json.dumps(_jsonable(step.input), ensure_ascii=False)}",
            f"预期产出：{step.expected_output}",
            f"已有步骤输出：\n{outputs_block if run.outputs else '{}'}",
        ]
        if step.teaching_note:
            parts.append(f"教学观察点：{step.teaching_note}")
        if user_input:
            parts.append(f"用户补充输入：{user_input}")
        parts.append("请只完成当前步骤，不要声称后续步骤已完成。")
        return "\n\n".join(parts)

    def _step_run(self, run: WorkflowRun, step_id: str) -> WorkflowStepRun | None:
        return next((item for item in run.step_runs if item.step_id == step_id), None)

    def _set_step_running(self, run_id: str, step_id: str) -> WorkflowRun:
        now = utc_now()

        def _mutate(run: WorkflowRun) -> WorkflowRun:
            run.status = "running"
            for item in run.step_runs:
                if item.step_id == step_id:
                    item.status = "running"
                    item.error = None
                    item.started_at = now
                    item.completed_at = None
                    item.attempts += 1
            return run

        return self.run_store.update(run_id, _mutate)

    def _mark_step_terminal(self, run_id: str, step_id: str, *, status: str, error: str) -> WorkflowRun:
        trace_type = {
            "failed": "workflow_step_failed",
            "blocked": "workflow_step_blocked",
            "waiting_user": "workflow_step_waiting_user",
        }.get(status, "workflow_step_blocked")
        now = utc_now()

        def _mutate(run: WorkflowRun) -> WorkflowRun:
            run.status = "failed" if status == "failed" else "blocked"
            run.error = error
            for item in run.step_runs:
                if item.step_id == step_id:
                    item.status = status
                    item.error = error
                    item.completed_at = now
            return run

        updated = self.run_store.update(run_id, _mutate)
        self._trace(run_id, trace_type, {"step_id": step_id, "error": error})
        return updated

    def _mark_step_completed(self, run_id: str, step: WorkflowStep, output: str) -> WorkflowRun:
        now = utc_now()
        output_key = step.output_key or step.id

        def _mutate(run: WorkflowRun) -> WorkflowRun:
            run.status = "running"
            run.error = None
            run.outputs[output_key] = output
            run.outputs[step.id] = output
            for item in run.step_runs:
                if item.step_id == step.id:
                    item.status = "completed"
                    item.output = output
                    item.error = None
                    item.completed_at = now
            return run

        updated = self.run_store.update(run_id, _mutate)
        self._trace(run_id, "workflow_step_completed", {"step_id": step.id, "output_key": output_key, "output": output})
        return self._finalize_if_complete(updated.id)

    def _finalize_if_complete(self, run_id: str) -> WorkflowRun:
        def _mutate(run: WorkflowRun) -> WorkflowRun:
            if run.step_runs and all(item.status == "completed" for item in run.step_runs):
                run.status = "completed"
                run.error = None
                run.final_output = "\n\n".join(
                    str(item.output or "")
                    for item in run.step_runs
                    if str(item.output or "").strip()
                ).strip()
            return run

        updated = self.run_store.update(run_id, _mutate)
        if updated.status == "completed":
            self._trace(run_id, "workflow_run_completed", {"final_output": updated.final_output})
        return updated

    def _trace(self, run_id: str, event_type: str, data: dict[str, Any]) -> None:
        if self.trace_store is None:
            return
        try:
            self.trace_store.append(run_id, event_type, data)
        except Exception:
            logger.exception("failed to append workflow trace event {}", event_type)
