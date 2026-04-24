from __future__ import annotations

from typing import Any, Dict, Optional

from modules.data_ingest import (
    acquire_first_level_skill,
    create_skill,
    list_skill_manifests,
)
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


class SkillFirstLevelAcquireTool(BaseTool):
    name: str = "skill_first_level_acquire"
    description: str = (
        "Acquire a first-level skill through local search, remote install, or controlled local creation fallback."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "query": {"type": "string"},
            "platform": {"type": "string"},
            "category": {"type": "string"},
            "limit": {"type": "integer", "default": 5},
            "remote_sources": {
                "type": "array",
                "items": {"type": "string"},
                "default": ["skillsmp", "skillhub"],
            },
            "remote_source_ref": {"type": "string"},
            "allow_local_search": {"type": "boolean", "default": True},
            "allow_remote_search": {"type": "boolean", "default": True},
            "allow_create_fallback": {"type": "boolean", "default": True},
            "remote_confirmation": {
                "type": "string",
                "enum": ["none", "confirm", "reject"],
                "default": "none",
            },
            "confirmed_source_type": {"type": "string"},
            "confirmed_source_ref": {"type": "string"},
            "dependency_confirmation": {
                "type": "string",
                "enum": ["none", "confirm", "reject"],
                "default": "none",
            },
            "confirmed_dependency_plan_id": {"type": "string"},
            "confirmed_skill_id": {"type": "string"},
            "allow_dependency_install": {"type": "boolean", "default": True},
            "verification_inputs": {"type": "object"},
            "creation_request": {"type": "object"},
        },
        "required": ["query"],
    }

    async def execute(
        self,
        query: str,
        platform: str = "",
        category: str = "",
        limit: int = 5,
        remote_sources: Optional[list[str]] = None,
        remote_source_ref: str = "",
        allow_local_search: bool = True,
        allow_remote_search: bool = True,
        allow_create_fallback: bool = True,
        remote_confirmation: str = "none",
        confirmed_source_type: str = "",
        confirmed_source_ref: str = "",
        dependency_confirmation: str = "none",
        confirmed_dependency_plan_id: str = "",
        confirmed_skill_id: str = "",
        allow_dependency_install: bool = True,
        verification_inputs: Optional[Dict[str, Any]] = None,
        creation_request: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> ToolResult:
        result = await acquire_first_level_skill(
            {
                "query": query,
                "platform": platform or None,
                "category": category or None,
                "limit": limit,
                "remote_sources": remote_sources or ["skillsmp", "skillhub"],
                "remote_source_ref": remote_source_ref,
                "allow_local_search": allow_local_search,
                "allow_remote_search": allow_remote_search,
                "allow_create_fallback": allow_create_fallback,
                "remote_confirmation": remote_confirmation,
                "confirmed_source_type": confirmed_source_type or None,
                "confirmed_source_ref": confirmed_source_ref,
                "dependency_confirmation": dependency_confirmation,
                "confirmed_dependency_plan_id": confirmed_dependency_plan_id,
                "confirmed_skill_id": confirmed_skill_id,
                "allow_dependency_install": allow_dependency_install,
                "verification_inputs": verification_inputs or {},
                "creation_request": creation_request,
            }
        )
        return self.success_response(result.model_dump(mode="json"))


__all__ = [
    "SkillFactoryCreateTool",
    "SkillFirstLevelAcquireTool",
    "SkillRegistryListTool",
]
