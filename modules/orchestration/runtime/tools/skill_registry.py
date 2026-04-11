from __future__ import annotations

from typing import Any, Dict, Optional

from modules.data_ingest import create_skill, list_skill_manifests
from modules.orchestration.runtime.tools.base import BaseTool, ToolResult


class SkillFactoryCreateTool(BaseTool):
    name: str = "skill_factory_create"
    description: str = (
        "Create and persist a workflow-compatible data-collection skill in the local skill library."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "platform": {"type": "string"},
            "category": {"type": "string"},
            "description": {"type": "string"},
            "name": {"type": "string"},
            "adapter_spec": {"type": "object"},
        },
        "required": ["platform", "category", "description"],
    }

    async def execute(
        self,
        platform: str,
        category: str,
        description: str,
        name: str = "",
        adapter_spec: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> ToolResult:
        bundle = create_skill(
            platform=platform,
            category=category,
            description=description,
            adapter_spec=adapter_spec or {},
            name=name or None,
        )
        return self.success_response(
            {
                "manifest": bundle.manifest.model_dump(mode="json"),
                "skill_path": str(bundle.skill_path),
            }
        )


class SkillRegistryListTool(BaseTool):
    name: str = "skill_registry_list"
    description: str = (
        "List locally persisted workflow-compatible skills from the skill library."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "platform": {"type": "string"},
            "category": {"type": "string"},
            "workflow_compatible": {"type": "boolean"},
        },
    }

    async def execute(
        self,
        platform: str = "",
        category: str = "",
        workflow_compatible: Optional[bool] = None,
        **kwargs: Any,
    ) -> ToolResult:
        manifests = list_skill_manifests(
            platform=platform or None,
            category=category or None,
            workflow_compatible=workflow_compatible,
        )
        return self.success_response(
            [manifest.model_dump(mode="json") for manifest in manifests]
        )


__all__ = ["SkillFactoryCreateTool", "SkillRegistryListTool"]
