"""Workflow planning tool."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from uniflo.agent.tools.base import Tool, tool_parameters
from uniflo.agent.tools.schema import ObjectSchema, StringSchema, tool_parameters_schema
from uniflo.agent.workflow import (
    render_second_level_skill,
    second_level_skill_path,
    validate_workflow_plan,
)


@tool_parameters(
    ObjectSchema(
        {
            "action": StringSchema(
                "Workflow action to run",
                enum=["plan_capabilities", "validate_plan", "render_second_level_skill"],
            ),
            "plan": ObjectSchema(
                description=(
                    "Workflow plan object to validate or render, or a capability "
                    "planning request for action='plan_capabilities'"
                ),
                additional_properties=True,
            ),
            "name": StringSchema("Application name for render_second_level_skill"),
            "description": StringSchema("Application description for render_second_level_skill"),
            "result_summary": StringSchema("Summary of the completed workflow result"),
        },
        required=["action", "plan"],
    )
    .to_json_schema()
)
class WorkflowTool(Tool):
    """Validate temporary workflows and render second-level workflow Applications."""

    def __init__(
        self,
        workspace: Path,
        *,
        sessions: Any = None,
        guard_second_level_writes: bool = False,
    ) -> None:
        self.workspace = workspace
        self._sessions = sessions
        self._guard_sl = bool(guard_second_level_writes)

    @property
    def name(self) -> str:
        return "workflow"

    @property
    def description(self) -> str:
        return (
            "Plan capabilities, validate temporary multi-step workflows, and render "
            "confirmed workflow Applications as second-level skills. This tool never writes files; "
            "rendering returns path/content for write_file. Use action='render_second_level_skill' "
            "only after the user has explicitly confirmed saving the completed workflow as an Application."
        )

    async def execute(
        self,
        action: str,
        plan: dict[str, Any],
        name: str | None = None,
        description: str | None = None,
        result_summary: str | None = None,
        **kwargs: Any,
    ) -> str:
        session_key = kwargs.pop("_runtime_session_key", None)
        if action == "plan_capabilities":
            capability_plan, errors = self._plan_capabilities(plan)
            return json.dumps(
                {
                    "ok": not errors,
                    "errors": errors,
                    "plan": capability_plan if not errors else None,
                },
                ensure_ascii=False,
            )

        if action == "validate_plan":
            normalized, errors = validate_workflow_plan(plan)
            return json.dumps(
                {
                    "ok": not errors,
                    "errors": errors,
                    "plan": normalized.to_dict() if normalized else None,
                },
                ensure_ascii=False,
            )

        if action == "render_second_level_skill":
            normalized, errors = validate_workflow_plan(plan)
            app_name = (name or "").strip()
            app_description = (description or "").strip()
            summary = (result_summary or "").strip()
            if not app_name:
                errors.append("name is required")
            if not app_description:
                errors.append("description is required")
            if normalized is None or errors:
                return json.dumps(
                    {"ok": False, "errors": errors, "path": None, "content": None},
                    ensure_ascii=False,
                )

            path = second_level_skill_path(self.workspace, app_name)
            content = render_second_level_skill(
                normalized,
                app_name,
                app_description,
                summary,
            )
            if self._guard_sl and self._sessions is not None and session_key:
                from uniflo.agent.tools.second_level_guard import grant_second_level_write_path

                sess = self._sessions.get_or_create(session_key)
                grant_second_level_write_path(sess, self.workspace, str(path))
            return json.dumps(
                {
                    "ok": True,
                    "errors": [],
                    "path": str(path),
                    "content": content,
                },
                ensure_ascii=False,
            )

        return json.dumps(
            {
                "ok": False,
                "errors": [f"unknown action: {action}"],
                "plan": None,
            },
            ensure_ascii=False,
        )

    @staticmethod
    def _text_field(plan: dict[str, Any], *keys: str) -> str:
        for key in keys:
            value = plan.get(key)
            if isinstance(value, str) and value.strip():
                return " ".join(value.split())
        return ""

    @classmethod
    def _plan_capabilities(cls, plan: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        if not isinstance(plan, dict):
            return None, ["plan must be an object"]

        task = cls._text_field(plan, "task", "goal")
        if not task:
            return None, ["plan.task or plan.goal is required"]

        context = cls._text_field(plan, "context")
        task_query = task[:120]
        local_queries = [
            task_query,
            f"{task_query} analysis",
            f"{task_query} report",
        ]
        if context:
            local_queries.append(context[:120])

        capability_plan = {
            "task_type": "multi_step_task",
            "stages": [
                {
                    "id": "inspect_inputs",
                    "purpose": "Identify available inputs, constraints, and existing reusable local capabilities.",
                },
                {
                    "id": "apply_capabilities",
                    "purpose": "Use the selected skills, tools, or reasoning steps to complete the task.",
                },
                {
                    "id": "synthesize_output",
                    "purpose": "Combine intermediate results into the final user-facing output.",
                },
            ],
            "required_capabilities": [
                "input inspection",
                "task-specific analysis",
                "output synthesis",
            ],
            "local_skill_queries": local_queries,
            "tool_candidates": [
                "list_dir",
                "glob",
                "grep",
                "read_file",
            ],
            "reasoning_steps": [
                "Map the request to first-level capabilities.",
                "Decide whether local skills and tools fully cover those capabilities.",
                "If capabilities are complete, validate a temporary workflow before execution.",
                "If a first-level capability is missing, follow skill-lifecycle before workflow validation.",
            ],
            "missing_inputs": [],
        }
        return capability_plan, []
