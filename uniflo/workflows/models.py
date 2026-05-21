"""Workflow plan v1 models and validation helpers."""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal

WorkflowStepKind = Literal["agent", "skill", "tool", "human", "reflection"]
WorkflowPlanStatus = Literal["draft", "confirmed", "completed", "archived"]
WorkflowRunStatus = Literal["created", "running", "completed", "blocked", "failed", "cancelled"]
WorkflowStepRunStatus = Literal[
    "pending",
    "running",
    "waiting_user",
    "blocked",
    "completed",
    "failed",
]

CANONICAL_STEP_KINDS = frozenset({"agent", "skill", "tool", "human", "reflection"})
LEGACY_STEP_KIND_ALIASES = {
    "reasoning": "reflection",
    "research": "agent",
    "write": "agent",
    "review": "reflection",
    "action": "agent",
}


@dataclass(slots=True)
class WorkflowStep:
    id: str
    kind: str
    name: str
    input: Any
    expected_output: str
    depends_on: list[str] = field(default_factory=list)
    output_key: str | None = None
    teaching_note: str | None = None


@dataclass(slots=True)
class WorkflowPlan:
    id: str
    title: str
    goal: str
    steps: list[WorkflowStep]
    workspace_id: str | None = None
    scenario: str = "general"
    variables: dict[str, Any] = field(default_factory=dict)
    created_from: dict[str, Any] = field(default_factory=dict)
    canvas: dict[str, Any] = field(default_factory=dict)
    status: str = "draft"
    result_summary: str | None = None

    @property
    def workflow_id(self) -> str:
        return self.id

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["workflow_id"] = self.id
        return data


@dataclass(slots=True)
class WorkflowStepRun:
    step_id: str
    status: str = "pending"
    input: Any = None
    output: str | None = None
    error: str | None = None
    attempts: int = 0
    started_at: str | None = None
    completed_at: str | None = None
    last_run_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "WorkflowStepRun":
        return cls(
            step_id=str(data.get("step_id") or ""),
            status=str(data.get("status") or "pending"),
            input=data.get("input"),
            output=data.get("output"),
            error=data.get("error"),
            attempts=int(data.get("attempts") or 0),
            started_at=data.get("started_at"),
            completed_at=data.get("completed_at"),
            last_run_id=data.get("last_run_id"),
        )


@dataclass(slots=True)
class WorkflowRun:
    id: str
    plan_id: str
    workspace_id: str | None
    status: str
    step_runs: list[WorkflowStepRun]
    outputs: dict[str, Any]
    final_output: str | None
    error: str | None
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "WorkflowRun":
        raw_steps = data.get("step_runs") or []
        return cls(
            id=str(data.get("id") or ""),
            plan_id=str(data.get("plan_id") or ""),
            workspace_id=data.get("workspace_id"),
            status=str(data.get("status") or "created"),
            step_runs=[
                WorkflowStepRun.from_dict(item)
                for item in raw_steps
                if isinstance(item, dict)
            ],
            outputs=data.get("outputs") if isinstance(data.get("outputs"), dict) else {},
            final_output=data.get("final_output"),
            error=data.get("error"),
            created_at=str(data.get("created_at") or ""),
            updated_at=str(data.get("updated_at") or ""),
        )


def _non_empty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _non_empty_input(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, tuple, dict, set)):
        return bool(value)
    return True


def _normalize_kind(value: Any) -> str:
    raw = str(value or "").strip()
    return LEGACY_STEP_KIND_ALIASES.get(raw, raw)


def _normalize_depends_on(value: Any, step_label: str, errors: list[str]) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        value = [value] if value.strip() else []
    if not isinstance(value, list):
        errors.append(f"{step_label}.depends_on must be a list of step ids")
        return []

    depends_on: list[str] = []
    for index, item in enumerate(value):
        if not _non_empty_string(item):
            errors.append(f"{step_label}.depends_on[{index}] must be a non-empty string")
            continue
        depends_on.append(item.strip())
    return depends_on


def validate_workflow_plan(plan: Any) -> tuple[WorkflowPlan | None, list[str]]:
    """Validate and normalize a WorkflowPlan v1 dictionary."""
    errors: list[str] = []
    if not isinstance(plan, dict):
        return None, ["plan must be an object"]

    plan_id = str(plan.get("id") or plan.get("workflow_id") or f"wf_{uuid.uuid4().hex[:12]}").strip()
    title = str(plan.get("title") or "").strip()
    goal = str(plan.get("goal") or "").strip()
    scenario = str(plan.get("scenario") or "general").strip() or "general"
    status = str(plan.get("status") or "draft").strip() or "draft"
    workspace_id = (
        str(plan.get("workspace_id")).strip()
        if _non_empty_string(plan.get("workspace_id"))
        else None
    )
    variables = plan.get("variables") if isinstance(plan.get("variables"), dict) else {}
    created_from = plan.get("created_from") if isinstance(plan.get("created_from"), dict) else {}
    canvas = plan.get("canvas") if isinstance(plan.get("canvas"), dict) else {}

    if not plan_id:
        errors.append("id is required")
    if not title:
        errors.append("title is required")
    if not goal:
        errors.append("goal is required")
    if status not in {"draft", "confirmed", "completed", "archived"}:
        errors.append("status must be one of ['draft', 'confirmed', 'completed', 'archived']")

    raw_steps = plan.get("steps")
    if not isinstance(raw_steps, list) or not raw_steps:
        errors.append("steps must be a non-empty list")
        return None, errors

    steps: list[WorkflowStep] = []
    seen_ids: set[str] = set()
    for index, raw_step in enumerate(raw_steps):
        step_label = f"steps[{index}]"
        if not isinstance(raw_step, dict):
            errors.append(f"{step_label} must be an object")
            continue

        step_id = str(raw_step.get("id") or "").strip()
        kind = _normalize_kind(raw_step.get("kind"))
        name = str(raw_step.get("name") or "").strip()
        expected_output = str(raw_step.get("expected_output") or "").strip()
        step_input = raw_step.get("input")

        if not step_id:
            errors.append(f"{step_label}.id is required")
        elif step_id in seen_ids:
            errors.append(f"{step_label}.id duplicates '{step_id}'")

        if kind not in CANONICAL_STEP_KINDS:
            errors.append(f"{step_label}.kind must be one of {sorted(CANONICAL_STEP_KINDS)}")
        if not name:
            errors.append(f"{step_label}.name is required")
        if not _non_empty_input(step_input):
            errors.append(f"{step_label}.input is required")
        if not expected_output:
            errors.append(f"{step_label}.expected_output is required")

        depends_on = _normalize_depends_on(raw_step.get("depends_on"), step_label, errors)
        for dep in depends_on:
            if dep not in seen_ids:
                errors.append(f"{step_label}.depends_on references unknown step '{dep}'")

        if step_id:
            seen_ids.add(step_id)

        if step_id and kind in CANONICAL_STEP_KINDS and name and _non_empty_input(step_input) and expected_output:
            output_key = str(raw_step.get("output_key") or "").strip() or step_id
            teaching_note = (
                str(raw_step.get("teaching_note")).strip()
                if _non_empty_string(raw_step.get("teaching_note"))
                else None
            )
            steps.append(
                WorkflowStep(
                    id=step_id,
                    kind=kind,
                    name=name,
                    input=step_input,
                    expected_output=expected_output,
                    depends_on=depends_on,
                    output_key=output_key,
                    teaching_note=teaching_note,
                )
            )

    if errors:
        return None, errors

    normalized = WorkflowPlan(
        id=plan_id,
        title=title,
        goal=goal,
        workspace_id=workspace_id,
        scenario=scenario,
        variables=dict(variables),
        created_from=dict(created_from),
        canvas=dict(canvas),
        steps=steps,
        status=status,
        result_summary=(
            str(plan.get("result_summary")).strip()
            if _non_empty_string(plan.get("result_summary"))
            else None
        ),
    )
    return normalized, []


def slugify_workflow_name(title: str) -> str:
    """Convert a workflow title into a filesystem-safe skill name."""
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)
    return slug[:64].strip("-") or "workflow-app"


def second_level_skill_path(workspace: Path, name: str) -> Path:
    slug = slugify_workflow_name(name)
    return workspace / "skills" / "second_level" / slug / "SKILL.md"


def _yaml_scalar(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def render_second_level_skill(
    plan: WorkflowPlan,
    name: str,
    description: str,
    result_summary: str,
) -> str:
    """Render a second-level workflow Application SKILL.md."""
    slug = slugify_workflow_name(name)
    description = description.strip()
    result_summary = result_summary.strip()
    steps = "\n".join(
        (
            f"{index}. `{step.id}` ({step.kind}: `{step.name}`)\n"
            f"   - Input: {step.input}\n"
            f"   - Expected output: {step.expected_output}\n"
            f"   - Depends on: {', '.join(step.depends_on) if step.depends_on else 'none'}\n"
            f"   - Output key: {step.output_key or step.id}"
            + (f"\n   - Teaching note: {step.teaching_note}" if step.teaching_note else "")
        )
        for index, step in enumerate(plan.steps, start=1)
    )
    source_plan = json.dumps(plan.to_dict(), ensure_ascii=False, indent=2)

    return (
        "---\n"
        f"name: {slug}\n"
        f"description: {_yaml_scalar(description or plan.goal)}\n"
        "metadata:\n"
        "  uniflo:\n"
        "    level: 2\n"
        "    kind: workflow_app\n"
        f"    workflow_plan_id: {plan.id}\n"
        f"    scenario: {_yaml_scalar(plan.scenario)}\n"
        "---\n\n"
        f"# {name.strip() or plan.title}\n\n"
        "## When to Use\n\n"
        f"Use this 应用 when the user needs: {description or plan.goal}\n\n"
        "## Workflow\n\n"
        f"{steps}\n\n"
        "## Inputs\n\n"
        f"- User request matching the workflow goal: {plan.goal}\n"
        "- Any files, context, or constraints mentioned by the user.\n\n"
        "## Outputs\n\n"
        f"- Completed task result. Prior successful run summary: {result_summary or 'Not recorded.'}\n\n"
        "## Failure Handling\n\n"
        "- If a required skill or tool is unavailable, explain the blocker and ask for the missing input or permission.\n"
        "- If an intermediate step fails, stop, report the failed step, and do not fabricate downstream results.\n\n"
        "## Source Workflow Plan\n\n"
        "```json\n"
        f"{source_plan}\n"
        "```\n"
    )
