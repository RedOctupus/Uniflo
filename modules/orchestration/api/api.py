from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException

from modules.audit_trace.store import workflow_store
from modules.business_logic.tools.normalize import DataNormalizeTool
from modules.data_ingest.tools.data_ingest_fetch import DataIngestFetchTool
from modules.data_ingest.skill_registry import skill_factory, skill_library
from modules.orchestration.api.models import WorkflowStatusResponse, WorkflowSubmitRequest
from modules.orchestration.runtime.tools.command_execute import CommandExecute
from modules.orchestration.runtime.tools.skill_registry import (
    SkillFactoryCreateTool,
    SkillRegistryListTool,
)
from modules.orchestration.runtime.tools.tool_collection import ToolCollection
from modules.orchestration.workflow.runner import DataWorkflowRunner


class WorkflowWorker:
    def __init__(self) -> None:
        self._task: Optional[asyncio.Task] = None
        self._stop = asyncio.Event()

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
                workflow_store.complete_task(task.task_id, result)
            except Exception as exc:  # pragma: no cover - worker safety
                workflow_store.fail_task(task.task_id, str(exc))


worker = WorkflowWorker()


@asynccontextmanager
async def lifespan(_: FastAPI):
    await worker.start()
    try:
        yield
    finally:
        await worker.stop()


app = FastAPI(title="OpenUniflo Service", lifespan=lifespan)


@app.get("/health")
async def health():
    return {
        "ok": True,
        "service": "openuniflo-backend",
        "skills": len(skill_library.list_manifests()),
    }


@app.get("/skills")
async def list_skills(platform: str = "", category: str = ""):
    manifests = skill_library.list_manifests(
        platform=platform or None,
        category=category or None,
    )
    return {"ok": True, "skills": [manifest.model_dump(mode="json") for manifest in manifests]}


@app.post("/skills")
async def create_skill(payload: dict):
    try:
        bundle = skill_factory.create_skill(
            platform=payload["platform"],
            category=payload["category"],
            description=payload["description"],
            name=payload.get("name"),
            adapter_spec=payload.get("adapter_spec") or {},
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "ok": True,
        "manifest": bundle.manifest.model_dump(mode="json"),
        "skill_path": str(bundle.skill_path),
    }


@app.post("/workflow/submit")
async def submit_workflow(request: WorkflowSubmitRequest):
    task_id = workflow_store.submit_task(request.request)
    return {"ok": True, "task_id": task_id}


@app.get("/workflow/{task_id}/status", response_model=WorkflowStatusResponse)
async def workflow_status(task_id: str):
    try:
        task = workflow_store.get_task(task_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="task not found") from exc
    return WorkflowStatusResponse(task=task, traces=workflow_store.list_traces(task_id))


@app.get("/workflow/{task_id}/result")
async def workflow_result(task_id: str):
    try:
        task = workflow_store.get_task(task_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="task not found") from exc
    return {"ok": True, "task": task.model_dump(mode="json"), "traces": workflow_store.list_traces(task_id)}
