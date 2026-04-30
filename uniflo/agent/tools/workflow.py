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
                enum=["validate_plan", "render_second_level_skill"],
            ),
            "plan": ObjectSchema(
                description="Workflow plan object to validate or render",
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

    def __init__(self, workspace: Path) -> None:
        self.workspace = workspace

    @property
    def name(self) -> str:
        return "workflow"

    @property
    def description(self) -> str:
        return (
            "Validate temporary multi-step workflows and render confirmed workflow "
            "Applications as second-level skills. This tool never writes files; "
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
