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
from shared.config.backend_config import config
from shared.schemas.run import (
    Plan,
    PlanStatus,
    PlanStep,
    PlanStepStatus,
    PlannerFallbackReason,
    PlannerMode,
)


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
) -> PlannerInput:
    return PlannerInput(
        task=_bound_text(user_request, limit=800),
        normalized_goal=_bound_text(semantics.goal or user_request, limit=400),
        domain=semantics.domain,
        resource_needs=list(semantics.resource_needs or []),
        constraints=dict(semantics.constraints or {}),
        missing_info=list(semantics.missing_info or []),
        mode="initial_plan",
        version=version,
    )


def extract_plan_candidate(raw_text: str) -> PlanCandidate:
    if not raw_text or not raw_text.strip():
        raise PlannerLLMError(PlannerFallbackReason.invalid_json, "empty model output")

    text = raw_text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 3:
            text = "\n".join(lines[1:-1]).strip()

    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise PlannerLLMError(PlannerFallbackReason.invalid_json, "no JSON object")

    try:
        payload = json.loads(text[start : end + 1])
    except json.JSONDecodeError as exc:
        raise PlannerLLMError(
            PlannerFallbackReason.invalid_json, "invalid JSON plan output"
        ) from exc

    if not isinstance(payload, dict):
        raise PlannerLLMError(PlannerFallbackReason.invalid_json, "plan root must be object")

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


def candidate_to_plan(run_id: str, version: int, candidate: PlanCandidate) -> Plan:
    steps: list[PlanStep] = []
    known_step_ids: set[str] = set()

    for index, candidate_step in enumerate(candidate.steps, start=1):
        step_id = f"step_{index}"
        depends_on = _normalize_dependencies(candidate_step.depends_on, known_step_ids)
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


def _normalize_dependencies(raw_dependencies: list[str], known_step_ids: set[str]) -> list[str]:
    normalized: list[str] = []
    for dependency in raw_dependencies:
        dep = (dependency or "").strip()
        if not dep:
            continue
        if dep.isdigit():
            dep = f"step_{dep}"
        if dep not in known_step_ids:
            raise PlannerLLMError(
                PlannerFallbackReason.invalid_plan,
                f"unknown dependency reference: {dep}",
            )
        normalized.append(dep)
    return normalized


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
    config_name: str = "default"
    llm_factory: Callable[[str], Any] = LLM

    def _configuration_reason(self) -> Optional[PlannerFallbackReason]:
        if self.llm_factory is not LLM:
            return None

        llm_config = config.llm.get(self.config_name)
        if llm_config is None and self.config_name == "default":
            llm_config = config.llm.get("default")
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
        reason = self._configuration_reason()
        if reason is not None:
            raise PlannerLLMError(reason, "planner LLM configuration unavailable")

        try:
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
                    "Return JSON only with keys: summary, steps, risks. "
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
                lambda: llm.ask(
                    messages=messages,
                    system_msgs=system_msgs,
                    stream=False,
                    temperature=0,
                )
            )
        except TimeoutError as exc:
            raise PlannerLLMError(PlannerFallbackReason.timeout, "planner LLM timeout") from exc
        except PlannerLLMError:
            raise
        except Exception as exc:
            raise PlannerLLMError(PlannerFallbackReason.model_error, "planner LLM error") from exc
