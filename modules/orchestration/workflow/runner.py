from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

from modules.business_logic.tools.normalize import DataNormalizeTool
from modules.data_ingest.core.models import Category, DataResult, Platform
from modules.data_ingest.skill_registry import skill_library
from modules.orchestration.runtime.tools.tool_collection import ToolCollection
from modules.orchestration.skill_runtime.tools import SkillEngineExecuteTool
from modules.orchestration.workflow.models import (
    WorkflowRunResult,
    WorkflowState,
    WorkflowStepStatus,
    WorkflowTrace,
)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace(
        "+00:00", "Z"
    )


class DataWorkflowRunner:
    def __init__(self, collection: ToolCollection) -> None:
        self._collection = collection
        self._skill_engine = SkillEngineExecuteTool()
        self._skill_engine.bind_tool_collection(collection)
        self._normalizer = DataNormalizeTool()

    async def run(self, task_id: str, request: str) -> WorkflowRunResult:
        workflow_id = f"wf_{uuid.uuid4().hex[:10]}"
        traces: List[WorkflowTrace] = []
        state = WorkflowState(request_context={"request": request})

        selected_skills = self._select_skills(request)
        for manifest in selected_skills:
            step_id = f"collect_{manifest.skill_id}"
            trace = WorkflowTrace(
                task_id=task_id,
                workflow_id=workflow_id,
                step_id=step_id,
                tool_or_skill_id=manifest.skill_id,
                input_summary=request,
                status=WorkflowStepStatus.RUNNING,
                started_at=utc_now_iso(),
            )
            traces.append(trace)
            try:
                report = await self._skill_engine.execute(
                    skill_id=manifest.skill_id,
                    inputs={"query": request},
                    run_id=f"{task_id}_{manifest.skill_id}",
                )
                payload = json.loads(str(report.output))
                last_output = payload["steps"][-1]["output"]
                data_result = DataResult(**json.loads(last_output))
                state.collected_data.append(data_result)
                trace.status = WorkflowStepStatus.COMPLETED
                trace.output_summary = f"{data_result.platform.value}:{data_result.total}"
                trace.artifact_path = payload.get("result_path", "")
            except Exception as exc:
                trace.status = WorkflowStepStatus.FAILED
                trace.output_summary = str(exc)
            trace.finished_at = utc_now_iso()
            state.trace_refs.append(trace.step_id)

        normalize_trace = WorkflowTrace(
            task_id=task_id,
            workflow_id=workflow_id,
            step_id="normalize_results",
            tool_or_skill_id="data_ingest_normalize",
            input_summary=f"{len(state.collected_data)} data batches",
            status=WorkflowStepStatus.RUNNING,
            started_at=utc_now_iso(),
        )
        traces.append(normalize_trace)
        normalized = await self._normalizer.execute(
            data_results=[item.model_dump(mode="json") for item in state.collected_data]
        )
        state.normalized_entities = json.loads(str(normalized.output))
        state.final_result = self._build_final_result(request, state.collected_data, state.normalized_entities)
        normalize_trace.status = WorkflowStepStatus.COMPLETED
        normalize_trace.output_summary = f"{state.final_result.get('total_records', 0)} aggregated records"
        normalize_trace.finished_at = utc_now_iso()
        state.trace_refs.append(normalize_trace.step_id)

        return WorkflowRunResult(
            workflow_id=workflow_id,
            task_id=task_id,
            state=state,
            traces=traces,
        )

    def _select_skills(self, request: str):
        text = request.lower()
        manifests = skill_library.list_manifests(workflow_compatible=True)
        selected = []
        for manifest in manifests:
            if manifest.platform == Platform.CTRIP.value and any(
                token in text for token in ["酒店", "hotel", "住宿", "trip", "旅行"]
            ):
                selected.append(manifest)
            elif manifest.platform == Platform.XIAOHONGSHU.value and any(
                token in text for token in ["小红书", "攻略", "content", "笔记"]
            ):
                selected.append(manifest)
            elif manifest.platform == Platform.TAOBAO.value and any(
                token in text for token in ["淘宝", "商品", "购买", "iphone", "比价", "price"]
            ):
                selected.append(manifest)

        if not selected:
            by_priority = {
                (Platform.TAOBAO.value, Category.PRODUCT.value),
                (Platform.CTRIP.value, Category.HOTEL.value),
                (Platform.XIAOHONGSHU.value, Category.CONTENT.value),
            }
            for manifest in manifests:
                if (manifest.platform, manifest.category) in by_priority:
                    selected.append(manifest)
        return selected

    def _build_final_result(
        self,
        request: str,
        collected: List[DataResult],
        normalized: Dict[str, Any],
    ) -> Dict[str, Any]:
        return {
            "request": request,
            "sources": [
                {
                    "platform": item.platform.value,
                    "category": item.category.value,
                    "records": item.total,
                    "batch_id": item.batch_id,
                }
                for item in collected
            ],
            "total_records": normalized.get("total_records", 0),
            "grouped_records": normalized.get("grouped_records", {}),
            "summary": f"Collected {len(collected)} batches and normalized {normalized.get('total_records', 0)} records.",
        }
