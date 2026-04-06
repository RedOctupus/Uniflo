from __future__ import annotations

import asyncio
import datetime as dt
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from modules.audit_trace.store import workflow_store
from modules.business_logic.tools.normalize import DataNormalizeTool
from modules.data_ingest.tools.data_ingest_fetch import DataIngestFetchTool
from modules.data_ingest.skill_registry import skill_factory, skill_library
from modules.orchestration.api.chat_service import ChatAgentRuntime

from shared.schemas.assets import WorkflowTemplate, UserWorkflowAsset, UserSkillAsset
from shared.schemas.market import MarketItem
from shared.schemas.background_jobs import BackgroundJob
from modules.orchestration.api.asset_models import SaveWorkflowRequest, AssetResponse, ListWorkflowAssetsResponse, ListSkillAssetsResponse
from modules.orchestration.api.market_models import PublishRequest, InstallRequest, ListMarketItemsResponse
from modules.orchestration.api.job_models import CreateJobRequest, JobResponse, ListJobsResponse
import uuid
from datetime import datetime

from modules.orchestration.api.models import (
    AgentStatusResponse,
    ChatRequest,
    ChatResponse,
    WorkflowStatusResponse,
    WorkflowSubmitRequest,
)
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
chat_runtime = ChatAgentRuntime()


@asynccontextmanager
async def lifespan(_: FastAPI):
    await worker.start()
    await chat_runtime.start()
    try:
        yield
    finally:
        await chat_runtime.stop()
        await worker.stop()


app = FastAPI(title="OpenUniflo Service", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


@app.get("/")
async def root():
    return {
        "message": "OpenUniflo API service is running",
        "version": "1.0.0",
        "endpoints": {
            "workflow_submit": "/workflow/submit",
            "workflow_status": "/workflow/{task_id}/status",
            "workflow_result": "/workflow/{task_id}/result",
            "chat": "/api/chat",
            "health": "/health",
            "agent_health": "/api/health",
        },
    }


@app.get("/health")
async def health():
    return {
        "ok": True,
        "service": "openuniflo-backend",
        "skills": len(skill_library.list_manifests()),
    }


@app.get("/api/health")
async def agent_health():
    return {
        "status": "healthy",
        "workflow_worker": "running",
        "agent_initialized": chat_runtime.is_ready,
        "chat_error": chat_runtime.last_error or None,
        "timestamp": _utc_now(),
    }


@app.get("/api/status", response_model=AgentStatusResponse)
async def agent_status():
    return AgentStatusResponse(
        status="running",
        agent_initialized=chat_runtime.is_ready,
        timestamp=_utc_now(),
        error=chat_runtime.last_error or None,
    )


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


@app.post("/api/chat")
async def chat_endpoint(request: ChatRequest):
    prompt = request.prompt.strip()
    if not prompt:
        raise HTTPException(status_code=400, detail="prompt cannot be empty")
    try:
        if request.stream:
            return await chat_runtime.stream(prompt, session_id=request.session_id)
        result = await chat_runtime.run(prompt, session_id=request.session_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        chat_runtime.last_error = str(exc)
        raise HTTPException(
            status_code=502,
            detail=f"Chat request failed: {exc}",
        ) from exc
    return ChatResponse(
        content=result["content"],
        status=result["status"],
        metadata=result["metadata"],
        session_id=result["session_id"],
    )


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


# --- Assets API ---
@app.post("/assets/workflow", response_model=AssetResponse)
async def save_workflow_asset(request: SaveWorkflowRequest):
    user_id = "default_user"
    try:
        task = workflow_store.get_task(request.task_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="task not found")

    template_id = f"tpl_{uuid.uuid4().hex[:12]}"
    template = WorkflowTemplate(
        template_id=template_id,
        name=request.name,
        description=request.description,
        category=request.category,
        tags=request.tags,
        source_type="chat_task",
        definition_json=task.result_json,
        created_from_task_id=request.task_id
    )
    workflow_store.save_workflow_template(template)

    asset_id = f"ast_{uuid.uuid4().hex[:12]}"
    asset = UserWorkflowAsset(
        asset_id=asset_id,
        template_id=template_id,
        user_id=user_id,
        display_name=request.name
    )
    workflow_store.save_user_workflow_asset(asset)
    return AssetResponse(status="success", asset_id=asset_id)

@app.get("/assets/workflow", response_model=ListWorkflowAssetsResponse)
async def list_workflow_assets():
    user_id = "default_user"
    items = workflow_store.get_user_workflow_assets(user_id)
    return ListWorkflowAssetsResponse(items=items)

@app.get("/assets/skill", response_model=ListSkillAssetsResponse)
async def list_skill_assets():
    user_id = "default_user"
    items = workflow_store.get_user_skill_assets(user_id)
    return ListSkillAssetsResponse(items=items)

# --- Market API ---
@app.post("/market/publish", response_model=AssetResponse)
async def publish_market_item(request: PublishRequest):
    market_id = f"mkt_{uuid.uuid4().hex[:12]}"
    item = MarketItem(
        market_id=market_id,
        item_type=request.item_type,
        name=request.name,
        description=request.description,
        category=request.category,
        tags=request.tags,
        publisher="default_user"
    )
    if request.item_type == "app":
        item.source_template_id = request.asset_id
    else:
        item.source_skill_id = request.asset_id

    workflow_store.publish_market_item(item)
    return AssetResponse(status="success", asset_id=market_id)

@app.get("/market/items", response_model=ListMarketItemsResponse)
async def list_market_items():
    items = workflow_store.get_market_items()
    return ListMarketItemsResponse(items=items)

@app.post("/market/install", response_model=AssetResponse)
async def install_market_item(request: InstallRequest):
    item = workflow_store.get_market_item(request.market_id)
    if not item:
        raise HTTPException(status_code=404, detail="market item not found")

    user_id = "default_user"
    asset_id = f"ast_{uuid.uuid4().hex[:12]}"

    if item.item_type == "app":
        asset = UserWorkflowAsset(
            asset_id=asset_id,
            template_id=item.source_template_id or "",
            user_id=user_id,
            display_name=item.name,
            installed_from_market_id=item.market_id
        )
        existing = workflow_store.get_user_workflow_assets(user_id)
        if any(a.installed_from_market_id == item.market_id for a in existing):
            raise HTTPException(status_code=400, detail="Already installed")
        workflow_store.save_user_workflow_asset(asset)
    else:
        asset = UserSkillAsset(
            asset_id=asset_id,
            skill_id=item.source_skill_id or "",
            user_id=user_id,
            display_name=item.name,
            installed_from_market_id=item.market_id
        )
        existing = workflow_store.get_user_skill_assets(user_id)
        if any(a.installed_from_market_id == item.market_id for a in existing):
            raise HTTPException(status_code=400, detail="Already installed")
        workflow_store.save_user_skill_asset(asset)

    return AssetResponse(status="success", asset_id=asset_id)

# --- Audit & Tasks API ---
@app.get("/tasks")
async def list_all_tasks(limit: int = 50):
    tasks = workflow_store.get_all_tasks(limit)
    return {"ok": True, "tasks": tasks}

@app.get("/tasks/{task_id}/traces")
async def get_task_traces(task_id: str):
    traces = workflow_store.list_traces(task_id)
    return {"ok": True, "traces": traces}

# --- Background Jobs API ---
@app.post("/jobs", response_model=JobResponse)
async def create_background_job(request: CreateJobRequest):
    job_id = f"job_{uuid.uuid4().hex[:12]}"
    user_id = "default_user"
    job = BackgroundJob(
        job_id=job_id,
        template_id=request.template_id,
        user_id=user_id,
        name=request.name,
        schedule_type=request.schedule_type,
        schedule_config_json=request.schedule_config_json
    )
    workflow_store.save_background_job(job)
    return JobResponse(status="success", job_id=job_id)

@app.get("/jobs", response_model=ListJobsResponse)
async def list_background_jobs():
    user_id = "default_user"
    jobs = workflow_store.get_background_jobs(user_id)
    return ListJobsResponse(items=jobs)

@app.post("/jobs/{job_id}/{action}")
async def control_background_job(job_id: str, action: str):
    if action not in ["pause", "resume", "terminate"]:
        raise HTTPException(status_code=400, detail="invalid action")

    status_map = {"pause": "paused", "resume": "running", "terminate": "terminated"}
    workflow_store.update_background_job_status(job_id, status_map[action])
    return {"ok": True, "status": status_map[action]}

# --- Settings & Management ---
@app.get("/settings/datasources")
async def list_datasources():
    return {
        "ok": True,
        "datasources": [
            {"name": "Local File System", "status": "connected", "description": "Access local files"},
            {"name": "Web Crawler", "status": "connected", "description": "General web scraping"}
        ]
    }
