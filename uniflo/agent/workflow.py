"""Deterministic workflow planning helpers."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


ALLOWED_STEP_KINDS = frozenset({"skill", "tool", "reasoning"})


@dataclass(slots=True)
class WorkflowStep:
    id: str
    kind: str
    name: str
    input: Any
    expected_output: str
    depends_on: list[str] = field(default_factory=list)


@dataclass(slots=True)
class WorkflowPlan:
    title: str
    goal: str
    steps: list[WorkflowStep]
    workflow_id: str | None = None
    status: str | None = None
    result_summary: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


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
    """Validate and normalize a workflow plan dictionary."""
    errors: list[str] = []
    if not isinstance(plan, dict):
        return None, ["plan must be an object"]

    title = str(plan.get("title") or "").strip()
    goal = str(plan.get("goal") or "").strip()
    if not title:
        errors.append("title is required")
    if not goal:
        errors.append("goal is required")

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
        kind = str(raw_step.get("kind") or "").strip()
        name = str(raw_step.get("name") or "").strip()
        expected_output = str(raw_step.get("expected_output") or "").strip()
        step_input = raw_step.get("input")

        if not step_id:
            errors.append(f"{step_label}.id is required")
        elif step_id in seen_ids:
            errors.append(f"{step_label}.id duplicates '{step_id}'")

        if kind not in ALLOWED_STEP_KINDS:
            errors.append(
                f"{step_label}.kind must be one of {sorted(ALLOWED_STEP_KINDS)}"
            )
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

        if step_id and kind in ALLOWED_STEP_KINDS and name and _non_empty_input(step_input) and expected_output:
            steps.append(
                WorkflowStep(
                    id=step_id,
                    kind=kind,
                    name=name,
                    input=step_input,
                    expected_output=expected_output,
                    depends_on=depends_on,
                )
            )

    if errors:
        return None, errors

    normalized = WorkflowPlan(
        workflow_id=(
            str(plan.get("workflow_id")).strip()
            if _non_empty_string(plan.get("workflow_id"))
            else None
        ),
        title=title,
        goal=goal,
        steps=steps,
        status=str(plan.get("status")).strip() if _non_empty_string(plan.get("status")) else None,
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
            f"   - Depends on: {', '.join(step.depends_on) if step.depends_on else 'none'}"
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
