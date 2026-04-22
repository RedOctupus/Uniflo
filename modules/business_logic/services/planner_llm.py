from __future__ import annotations

import asyncio
import json
import threading
import uuid
from dataclasses import dataclass
from typing import Any, Callable, Optional

from pydantic import BaseModel, Field, ValidationError

from modules.business_logic.models import PlannerOutput
from modules.orchestration.runtime.llm_impl import LLM
from shared.config.backend_config import LLMSettings, config
from shared.schemas.run import (
    Plan,
    PlanStatus,
    PlanStep,
    PlanStepStatus,
    PlannerFallbackReason,
    PlannerMode,
)
from shared.utils.structured_output import StructuredOutputError, parse_json_object_text


class PlannerLLMError(RuntimeError):
    def __init__(self, reason: PlannerFallbackReason, message: str = "") -> None:
        super().__init__(message or reason.value)
        self.reason = reason


class PlannerInput(BaseModel):
    task: str
    normalized_goal: str
    domain: str
    resource_needs: list[str] = Field(default_factory=list)
    constraints: dict[str, Any] = Field(default_factory=dict)
    missing_info: list[str] = Field(default_factory=list)
    mode: str = "initial_plan"
    version: int = 1
    replan_reason_summary: Optional[str] = None
    previous_plan_id: Optional[str] = None
    previous_plan_version: Optional[int] = None
    previous_plan_summary: Optional[str] = None


class PlanCandidateStep(BaseModel):
    title: str
    description: Optional[str] = None
    depends_on: list[str] = Field(default_factory=list)
    assigned_role: Optional[str] = None
    expected_output: Optional[str] = None


class PlanCandidate(BaseModel):
    summary: str
    steps: list[PlanCandidateStep]
    risks: list[str] = Field(default_factory=list)


def build_planner_input(
    user_request: str,
    semantics: PlannerOutput,
    *,
    version: int = 1,
    mode: str = "initial_plan",
    replan_reason_summary: Optional[str] = None,
    previous_plan_id: Optional[str] = None,
    previous_plan_version: Optional[int] = None,
    previous_plan_summary: Optional[str] = None,
) -> PlannerInput:
    return PlannerInput(
        task=_bound_text(user_request, limit=800),
        normalized_goal=_bound_text(semantics.goal or user_request, limit=400),
        domain=semantics.domain,
        resource_needs=list(semantics.resource_needs or []),
        constraints=dict(semantics.constraints or {}),
        missing_info=list(semantics.missing_info or []),
        mode=mode,
        version=version,
        replan_reason_summary=(
            _validated_optional_text(
                replan_reason_summary,
                field_name="replan reason summary",
                limit=240,
            )
            if replan_reason_summary is not None
            else None
        ),
        previous_plan_id=_bound_text(previous_plan_id or "", limit=80) or None,
        previous_plan_version=previous_plan_version,
        previous_plan_summary=(
            _validated_optional_text(
                previous_plan_summary,
                field_name="previous plan summary",
                limit=400,
            )
            if previous_plan_summary is not None
            else None
        ),
    )


def summarize_plan_for_replan(plan: Plan) -> str:
    step_titles = [
        _validated_text(step.title, field_name="previous step title", limit=80)
        for step in plan.steps[:6]
    ]
    summary_parts = [
        f"summary={_validated_text(plan.summary, field_name='previous plan summary', limit=180)}"
    ]
    if step_titles:
        summary_parts.append(f"steps={'; '.join(step_titles)}")
    return _validated_text(
        " | ".join(summary_parts),
        field_name="previous plan compact summary",
        limit=400,
    )


def extract_plan_candidate(raw_text: str) -> PlanCandidate:
    try:
        payload = parse_json_object_text(raw_text, normalizer=_normalize_plan_payload)
    except StructuredOutputError as exc:
        reason = (
            PlannerFallbackReason.invalid_json
            if exc.code == "invalid_json"
            else PlannerFallbackReason.invalid_plan
        )
        raise PlannerLLMError(reason, str(exc)) from exc

    try:
        candidate = PlanCandidate.model_validate(payload)
    except ValidationError as exc:
        raise PlannerLLMError(
            PlannerFallbackReason.invalid_plan, "invalid plan candidate"
        ) from exc

    if not candidate.steps:
        raise PlannerLLMError(PlannerFallbackReason.invalid_plan, "plan candidate must have steps")

    _assert_safe_text(candidate.summary, field_name="plan summary")
    for index, step in enumerate(candidate.steps, start=1):
        _assert_safe_text(step.title, field_name=f"step {index} title")
        if step.description is not None:
            _assert_safe_text(step.description, field_name=f"step {index} description")
        if step.assigned_role is not None:
            _assert_safe_text(step.assigned_role, field_name=f"step {index} assigned role")
        if step.expected_output is not None:
            _assert_safe_text(
                step.expected_output, field_name=f"step {index} expected output"
            )
    for index, risk in enumerate(candidate.risks, start=1):
        _assert_safe_text(risk, field_name=f"risk {index}")

    return candidate


def _normalize_plan_payload(payload: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(payload)
    raw_risks = normalized.get("risks")
    if isinstance(raw_risks, str):
        normalized["risks"] = _split_risk_text(raw_risks)
    elif isinstance(raw_risks, list):
        normalized["risks"] = _normalize_risk_items(raw_risks)
    return normalized


def _split_risk_text(raw_risks: str) -> list[str]:
    text = raw_risks.replace("；", ";").replace("，", ",").replace("\n", ";")
    return [
        item.strip()
        for chunk in text.split(";")
        for item in chunk.split(",")
        if item.strip()
    ]


def _normalize_risk_items(raw_risks: list[Any]) -> list[Any]:
    normalized: list[str] = []
    for item in raw_risks:
        if isinstance(item, str):
            normalized.append(item)
            continue
        if not isinstance(item, dict):
            return raw_risks
        if set(item) - {"risk", "mitigation"}:
            raise StructuredOutputError(
                "invalid_shape",
                "risk objects may only include risk and mitigation fields",
            )
        risk = item.get("risk")
        if not isinstance(risk, str) or not risk.strip():
            raise StructuredOutputError(
                "invalid_shape",
                "risk objects must include a non-empty string risk field",
            )
        normalized.append(risk.strip())
    return normalized


def candidate_to_plan(run_id: str, version: int, candidate: PlanCandidate) -> Plan:
    steps: list[PlanStep] = []
    known_step_ids: set[str] = set()
    known_step_titles: dict[str, str] = {}

    for index, candidate_step in enumerate(candidate.steps, start=1):
        step_id = f"step_{index}"
        depends_on = _normalize_dependencies(
            candidate_step.depends_on,
            known_step_ids=known_step_ids,
            known_step_titles=known_step_titles,
        )
        step = PlanStep(
            step_id=step_id,
            title=_validated_text(candidate_step.title, field_name="step title", limit=120),
            description=_validated_optional_text(
                candidate_step.description, field_name="step description", limit=240
            ),
            depends_on=depends_on,
            status=PlanStepStatus.pending,
            assigned_role=_validated_optional_text(
                candidate_step.assigned_role, field_name="assigned role", limit=40
            ),
            expected_output=_validated_optional_text(
                candidate_step.expected_output, field_name="expected output", limit=160
            ),
        )
        known_step_ids.add(step_id)
        known_step_titles[_dependency_key(candidate_step.title)] = step_id
        steps.append(step)

    return Plan(
        plan_id=f"plan_{uuid.uuid4().hex}",
        run_id=run_id,
        version=version,
        status=PlanStatus.awaiting_confirmation,
        summary=_validated_text(candidate.summary, field_name="plan summary", limit=240),
        steps=steps,
        risks=[
            _validated_text(risk, field_name="risk", limit=180)
            for risk in candidate.risks[:5]
        ],
        confirmation_required=True,
        planner_mode=PlannerMode.llm,
    )


def _normalize_dependencies(
    raw_dependencies: list[str],
    *,
    known_step_ids: set[str],
    known_step_titles: dict[str, str],
) -> list[str]:
    normalized: list[str] = []
    for dependency in raw_dependencies:
        dep = (dependency or "").strip()
        if not dep:
            continue
        if dep.isdigit():
            dep = f"step_{dep}"
        elif dep not in known_step_ids:
            dep = known_step_titles.get(_dependency_key(dep), dep)
        if dep not in known_step_ids:
            raise PlannerLLMError(
                PlannerFallbackReason.invalid_plan,
                f"unknown dependency reference: {dep}",
            )
        normalized.append(dep)
    return normalized


def _dependency_key(value: str) -> str:
    return " ".join((value or "").strip().split()).casefold()


def _validated_text(value: str, *, field_name: str, limit: int) -> str:
    text = _bound_text(value, limit=limit)
    if not text:
        raise PlannerLLMError(
            PlannerFallbackReason.invalid_plan, f"{field_name} cannot be empty"
        )
    _assert_safe_text(text, field_name=field_name)
    return text


def _validated_optional_text(
    value: Optional[str], *, field_name: str, limit: int
) -> Optional[str]:
    if value is None:
        return None
    text = _bound_text(value, limit=limit)
    if not text:
        return None
    _assert_safe_text(text, field_name=field_name)
    return text


def _bound_text(value: str, *, limit: int) -> str:
    return " ".join((value or "").strip().split())[:limit]


def _assert_safe_text(value: str, *, field_name: str) -> None:
    lowered = value.lower()
    suspicious_markers = (
        "chain-of-thought",
        "chain of thought",
        "internal reasoning",
        "system prompt",
        "prompt:",
        "assistant:",
        "user:",
        "api_key=",
        "api key=",
        "api-key=",
        "token=",
        "secret=",
        "traceback",
        "exception:",
        "stack trace",
        "thought:",
        "reasoning:",
        "/users/",
        "file \"",
    )
    if any(marker in lowered for marker in suspicious_markers):
        raise PlannerLLMError(
            PlannerFallbackReason.invalid_plan,
            f"unsafe content detected in {field_name}",
        )


def _run_coro_sync(factory: Callable[[], Any]) -> Any:
    result: dict[str, Any] = {}
    error: dict[str, BaseException] = {}

    def runner() -> None:
        try:
            result["value"] = asyncio.run(factory())
        except BaseException as exc:  # pragma: no cover - surfaced to caller
            error["error"] = exc

    thread = threading.Thread(target=runner, daemon=True)
    thread.start()
    thread.join()

    if "error" in error:
        raise error["error"]
    return result.get("value")


@dataclass
class PlannerLLMClient:
    config_name: str = "planner"
    llm_factory: Callable[[str], Any] = LLM
    request_timeout_seconds: int = 100

    def _resolved_settings(self) -> tuple[str, Optional[LLMSettings]]:
        if self.llm_factory is not LLM:
            return self.config_name, None

        llm_config = config.llm.get(self.config_name)
        resolved_name = self.config_name
        if not llm_config and self.config_name == "planner":
            llm_config = config.llm.get("default")
            resolved_name = "default"

        if not llm_config:
            return resolved_name, None

        if self.config_name == "planner" and resolved_name == "default":
            if llm_config.model == "deepseek-reasoner":
                llm_config = llm_config.model_copy(
                    update={"model": "deepseek-chat", "temperature": 0.0}
                )
                resolved_name = "planner_default"

        return resolved_name, llm_config

    def _configuration_reason(self, llm_config: Optional[LLMSettings]) -> Optional[PlannerFallbackReason]:
        if self.llm_factory is not LLM:
            return None

        if not llm_config:
            return PlannerFallbackReason.missing_config
        if not llm_config.model or not llm_config.base_url:
            return PlannerFallbackReason.missing_config
        is_local = llm_config.base_url.startswith("http://127.0.0.1") or llm_config.base_url.startswith(
            "http://localhost"
        )
        if not llm_config.api_key and llm_config.api_type != "aws" and not is_local:
            return PlannerFallbackReason.missing_api_key
        return None

    def generate_plan_text(self, planner_input: PlannerInput) -> str:
        resolved_name, resolved_settings = self._resolved_settings()
        reason = self._configuration_reason(resolved_settings)
        if reason is not None:
            raise PlannerLLMError(reason, "planner LLM configuration unavailable")

        try:
            if self.llm_factory is LLM:
                llm = self.llm_factory(
                    resolved_name,
                    llm_config={
                        resolved_name: resolved_settings,
                        "default": resolved_settings,
                    },
                )
            else:
                llm = self.llm_factory(self.config_name)
        except PlannerLLMError:
            raise
        except Exception as exc:
            raise PlannerLLMError(
                PlannerFallbackReason.missing_config,
                "planner LLM initialization failed",
            ) from exc
        system_msgs = [
            {
                "role": "system",
                "content": (
                    "You generate structured plans for OpenUniflo. "
                    "Return exactly one JSON object with keys summary, steps, and risks. "
                    "summary must be a string. "
                    "steps must be an array of objects. "
                    "risks must be an array of strings. "
                    "Do not return nested objects inside risks. "
                    "Do not include mitigation, description, or extra fields inside risks. "
                    'Example: {"summary":"Plan summary","steps":[{"title":"Step 1","description":"Do the first task","depends_on":[],"assigned_role":"planner","expected_output":"Structured output"}],"risks":["Dates are still implicit."]}. '
                    "Do not include markdown fences, extra prose, hidden reasoning, "
                    "prompts, credentials, or provider details."
                ),
            }
        ]
        messages = [
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "task": planner_input.task,
                        "normalized_goal": planner_input.normalized_goal,
                        "domain": planner_input.domain,
                        "resource_needs": planner_input.resource_needs,
                        "constraints": planner_input.constraints,
                        "missing_info": planner_input.missing_info,
                        "mode": planner_input.mode,
                        "version": planner_input.version,
                        "replan_reason_summary": planner_input.replan_reason_summary,
                        "previous_plan_id": planner_input.previous_plan_id,
                        "previous_plan_version": planner_input.previous_plan_version,
                        "previous_plan_summary": planner_input.previous_plan_summary,
                        "limits": {
                            "max_steps": 6,
                            "max_summary_chars": 240,
                            "max_step_title_chars": 120,
                            "max_step_description_chars": 240,
                            "max_expected_output_chars": 160,
                        },
                    },
                    ensure_ascii=False,
                ),
            }
        ]

        try:
            return _run_coro_sync(
                lambda: asyncio.wait_for(
                    llm.ask(
                        messages=messages,
                        system_msgs=system_msgs,
                        stream=False,
                        temperature=0,
                    ),
                    timeout=self.request_timeout_seconds,
                )
            )
        except TimeoutError as exc:
            raise PlannerLLMError(PlannerFallbackReason.timeout, "planner LLM timeout") from exc
        except PlannerLLMError:
            raise
        except Exception as exc:
            raise PlannerLLMError(PlannerFallbackReason.model_error, "planner LLM error") from exc
