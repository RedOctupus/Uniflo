from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import List

from modules.business_logic import build_result, normalize, route_data_request
from modules.business_logic.models import DataRequest, ExecutionResult, PlannerOutput
from modules.business_logic.services.executor import ExecutorService
from modules.business_logic.services.planner import PlannerService
from modules.business_logic.services.skill_router import SkillRouterService
from modules.business_logic.services.synthesizer import SynthesizerService
from modules.orchestration.runtime.tools.tool_collection import ToolCollection
from modules.orchestration.skill_runtime.tools import SkillEngineExecuteTool
from modules.orchestration.workflow.models import (
    WorkflowRunResult,
    WorkflowState,
    WorkflowStepStatus,
    WorkflowTrace,
)
from modules.orchestration.workflow.skill_resolution import SkillResolutionService


def utc_now_iso() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


class DataWorkflowRunner:
    def __init__(self, collection: ToolCollection) -> None:
        self._collection = collection
        self._skill_engine = SkillEngineExecuteTool()
        self._skill_engine.bind_tool_collection(collection)
        self._resolver = SkillResolutionService()
        self._executor = ExecutorService(self._skill_engine)

    async def run(self, task_id: str, request: str) -> WorkflowRunResult:
        workflow_id = f"wf_{uuid.uuid4().hex[:10]}"
        traces: List[WorkflowTrace] = []
        state = WorkflowState(request_context={"request": request})

        planner_trace = WorkflowTrace(
            task_id=task_id,
            workflow_id=workflow_id,
            step_id="planner",
            tool_or_skill_id="planner",
            input_summary=request,
            status=WorkflowStepStatus.RUNNING,
            started_at=utc_now_iso(),
        )
        traces.append(planner_trace)
        planner_output = PlannerService.plan(request)
        planner_trace.status = WorkflowStepStatus.COMPLETED
        planner_trace.output_summary = (
            f"domain={planner_output.domain}, resource_needs={planner_output.resource_needs}, "
            f"missing_info={planner_output.missing_info}"
        )
        planner_trace.decision_reason = "Planner normalized request into structured semantics."
        planner_trace.finished_at = utc_now_iso()
        state.trace_refs.append(planner_trace.step_id)
        state.request_context["planner"] = planner_output.model_dump(mode="json")

        routed_plan = []
        for resource in planner_output.resource_needs:
            route_trace = WorkflowTrace(
                task_id=task_id,
                workflow_id=workflow_id,
                step_id=f"data_router_{resource}",
                tool_or_skill_id="data_router",
                input_summary=f"domain={planner_output.domain}, resource={resource}",
                status=WorkflowStepStatus.RUNNING,
                started_at=utc_now_iso(),
            )
            traces.append(route_trace)
            routes = route_data_request(
                DataRequest(
                    domain=planner_output.domain,
                    resource=resource,
                    query=request,
                    constraints=planner_output.constraints,
                )
            )
            route_dump = [route.model_dump(mode="json") for route in routes]
            routed_plan.append({"resource": resource, "routes": route_dump})
            primary = routes[0] if routes else None
            route_trace.status = WorkflowStepStatus.COMPLETED
            route_trace.output_summary = (
                f"primary={primary.platform}/{primary.category}" if primary else "no route"
            )
            route_trace.decision_reason = primary.reason if primary else "No route generated"
            route_trace.route_selected = (
                f"{primary.platform}/{primary.category}" if primary else None
            )
            route_trace.finished_at = utc_now_iso()
            state.trace_refs.append(route_trace.step_id)
        state.request_context["data_routes"] = routed_plan

        selected_skills, resolution_traces = await self._resolver.resolve_required_skills(
            task_id=task_id,
            workflow_id=workflow_id,
            request=request,
            utc_now_iso=utc_now_iso,
        )
        traces.extend(resolution_traces)
        state.trace_refs.extend(trace.step_id for trace in resolution_traces)

        skill_router_trace = WorkflowTrace(
            task_id=task_id,
            workflow_id=workflow_id,
            step_id="skill_router",
            tool_or_skill_id="skill_router",
            input_summary=f"candidates_from_resolver={len(selected_skills)}",
            status=WorkflowStepStatus.RUNNING,
            started_at=utc_now_iso(),
        )
        traces.append(skill_router_trace)
        skill_routing = SkillRouterService.route(
            planner=planner_output,
            manifests=selected_skills,
        )
        executable_candidates = [c for c in skill_routing.candidates if c.executable]
        skill_router_trace.status = WorkflowStepStatus.COMPLETED
        skill_router_trace.output_summary = (
            f"candidates={len(skill_routing.candidates)}, executable={len(executable_candidates)}"
        )
        if executable_candidates:
            skill_router_trace.route_selected = executable_candidates[0].skill_id
            skill_router_trace.decision_reason = executable_candidates[0].reason
        else:
            skill_router_trace.decision_reason = "No executable candidates from skill router"
        skill_router_trace.finished_at = utc_now_iso()
        state.trace_refs.append(skill_router_trace.step_id)
        state.request_context["skill_candidates"] = [
            candidate.model_dump(mode="json") for candidate in skill_routing.candidates
        ]

        execution_results: list[ExecutionResult] = []
        for candidate in executable_candidates:
            step_id = f"executor_{candidate.skill_id}"
            trace = WorkflowTrace(
                task_id=task_id,
                workflow_id=workflow_id,
                step_id=step_id,
                tool_or_skill_id="executor",
                input_summary=(
                    f"skill_id={candidate.skill_id}, score={candidate.score:.2f}, reason={candidate.reason}"
                ),
                status=WorkflowStepStatus.RUNNING,
                started_at=utc_now_iso(),
            )
            traces.append(trace)

            execution_result, data_result = await self._executor.execute_skill_candidate(
                skill_candidate=candidate,
                task_id=task_id,
                request=request,
            )
            execution_results.append(execution_result)

            if data_result is not None:
                state.collected_data.append(data_result)

            trace.status = (
                WorkflowStepStatus.COMPLETED
                if execution_result.success
                else WorkflowStepStatus.FAILED
            )
            trace.output_summary = execution_result.summary
            trace.error_code = execution_result.error_code
            trace.decision_reason = "Executor only runs pre-selected skill candidate"
            trace.route_selected = candidate.skill_id
            trace.artifact_path = str(execution_result.payload.get("result_path", ""))
            trace.degraded = bool(execution_result.payload.get("degraded", False))
            trace.finished_at = utc_now_iso()
            state.trace_refs.append(trace.step_id)

        synth_trace = WorkflowTrace(
            task_id=task_id,
            workflow_id=workflow_id,
            step_id="synthesizer",
            tool_or_skill_id="synthesizer",
            input_summary=(
                f"planner_missing={planner_output.missing_info}, executions={len(execution_results)}"
            ),
            status=WorkflowStepStatus.RUNNING,
            started_at=utc_now_iso(),
        )
        traces.append(synth_trace)
        synthesis = SynthesizerService.synthesize(
            request=request,
            planner=planner_output,
            skill_routing=skill_routing,
            execution_results=execution_results,
        )
        synth_trace.status = WorkflowStepStatus.COMPLETED if synthesis.done else WorkflowStepStatus.DEGRADED
        synth_trace.output_summary = f"done={synthesis.done}, next_action={synthesis.next_action}"
        synth_trace.decision_reason = synthesis.final_answer
        synth_trace.finished_at = utc_now_iso()
        state.trace_refs.append(synth_trace.step_id)
        state.request_context["synthesizer"] = synthesis.model_dump(mode="json")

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

        normalized_result = normalize(state.collected_data)
        state.normalized_entities = normalized_result.model_dump(mode="json")
        state.final_result = build_result(
            normalized=normalized_result,
            request=request,
            collected=state.collected_data,
            context={"collected": state.collected_data},
        ).model_dump(mode="json")

        state.final_result["agentic_chain"] = {
            "planner": planner_output.model_dump(mode="json"),
            "data_routes": routed_plan,
            "skill_router": {
                "candidates": [candidate.model_dump(mode="json") for candidate in skill_routing.candidates]
            },
            "executor": {
                "results": [result.model_dump(mode="json") for result in execution_results]
            },
            "synthesizer": synthesis.model_dump(mode="json"),
        }

        if not synthesis.done:
            state.final_result["summary"] = synthesis.final_answer
            state.final_result["follow_up_questions"] = synthesis.follow_up_questions
            state.final_result["next_action"] = synthesis.next_action

        normalize_trace.status = WorkflowStepStatus.COMPLETED
        normalize_trace.output_summary = (
            f"{state.final_result.get('total_records', 0)} aggregated records"
        )
        normalize_trace.finished_at = utc_now_iso()
        state.trace_refs.append(normalize_trace.step_id)

        return WorkflowRunResult(
            workflow_id=workflow_id,
            task_id=task_id,
            state=state,
            traces=traces,
        )
