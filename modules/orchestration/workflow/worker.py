import asyncio
from typing import Optional

from modules.audit_trace import complete_task, fail_task
from modules.audit_trace.store import workflow_store
from modules.business_logic.tools.normalize import DataNormalizeTool
from modules.orchestration.run.engine import RunEngine
from modules.orchestration.runtime.tools.command_execute import CommandExecute
from modules.orchestration.runtime.tools.data_ingest_fetch import DataIngestFetchTool
from modules.orchestration.runtime.tools.skill_registry import (
    SkillFactoryCreateTool,
    SkillRegistryListTool,
)
from modules.orchestration.runtime.tools.tool_collection import ToolCollection
from modules.orchestration.workflow.runner import DataWorkflowRunner
from shared.schemas.run import RunStage, RunState


def extract_dependencies_from_traces(traces) -> dict:
    used_skills = set()
    used_tools = set()
    data_ingest_sources = set()

    for trace in traces:
        if getattr(trace, "tool_or_skill_id", None):
            if (
                "data_ingest" in trace.tool_or_skill_id
                or "normalize" in trace.tool_or_skill_id
            ):
                data_ingest_sources.add(trace.tool_or_skill_id)
            elif (
                trace.tool_or_skill_id.endswith("Tool")
                or "tool_" in trace.tool_or_skill_id
            ):
                used_tools.add(trace.tool_or_skill_id)
            else:
                used_skills.add(trace.tool_or_skill_id)
    return {
        "used_skills": list(used_skills),
        "used_tools": list(used_tools),
        "data_ingest_sources": list(data_ingest_sources),
    }


class WorkflowWorker:
    def __init__(self, run_engine: RunEngine) -> None:
        self._task: Optional[asyncio.Task] = None
        self._stop = asyncio.Event()
        self.run_engine = run_engine

    async def start(self) -> None:
        workflow_store.requeue_running_tasks()
        self._stop.clear()
        self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        self._stop.set()
        if self._task is not None:
            await self._task

    async def _loop(self) -> None:
        collection = ToolCollection(
            DataIngestFetchTool(),
            DataNormalizeTool(),
            SkillFactoryCreateTool(),
            SkillRegistryListTool(),
            CommandExecute(),
        )
        runner = DataWorkflowRunner(collection)
        while not self._stop.is_set():
            task = workflow_store.claim_next_task()
            if task is None:
                await asyncio.sleep(0.5)
                continue
            try:
                result = await runner.run(task.task_id, task.request)
                complete_task(task.task_id, result)
                # Find associated run and update its status
                runs = self.run_engine.store.list_runs(limit=10)
                target_run = next((r for r in runs if r.goal == task.request), None)
                if target_run:
                    target_run.status = RunState.completed
                    target_run.stage = RunStage.done
                    target_run.result_summary = result.state.final_result

                    # Extract skills, tools, data ingest info from traces
                    deps = extract_dependencies_from_traces(result.traces)
                    target_run.shared_context.used_skills = deps["used_skills"]
                    target_run.shared_context.used_tools = deps["used_tools"]
                    target_run.shared_context.data_ingest_sources = deps[
                        "data_ingest_sources"
                    ]

                    self.run_engine.store.update_run(target_run)
            except Exception as exc:  # pragma: no cover - worker safety
                fail_task(task.task_id, str(exc))
