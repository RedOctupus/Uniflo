from __future__ import annotations

from typing import Any, Dict, Optional

from modules.skill_lifecycle.public_api import (
    acquire_first_level_skill,
    assemble_second_level_skill,
    auto_compose_second_level_skill,
    create_skill,
    execute_second_level_skill,
    list_skill_manifests,
    route_natural_language_interaction,
)
from modules.personal_space.public_api import execute_second_level_skill_asset
from modules.task_triggers.public_api import (
    create_task_trigger,
    disable_task_trigger,
    fire_task_trigger,
    get_task_trigger,
    list_task_triggers,
    pause_task_trigger,
    resume_task_trigger,
    run_due_task_triggers,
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


class SecondLevelSkillAssembleTool(BaseTool):
    name: str = "second_level_skill_assemble"
    description: str = (
        "Assemble explicit runnable first-level skill refs into a local executable second-level skill definition."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "name": {"type": "string"},
            "description": {"type": "string"},
            "user_goal": {"type": "string"},
            "intent": {"type": "string"},
            "first_level_skill_ids": {
                "type": "array",
                "items": {"type": "string"},
            },
            "acquisition_result": {"type": "object"},
            "acquisition_results": {
                "type": "array",
                "items": {"type": "object"},
            },
            "execution_policy": {"type": "object"},
            "input_contract": {"type": "object"},
            "output_contract": {"type": "object"},
            "created_by": {"type": "string"},
            "source_run_id": {"type": "string"},
        },
        "required": ["name", "description", "user_goal"],
    }

    async def execute(
        self,
        name: str,
        description: str,
        user_goal: str,
        intent: str = "",
        first_level_skill_ids: Optional[list[str]] = None,
        acquisition_result: Optional[Dict[str, Any]] = None,
        acquisition_results: Optional[list[Dict[str, Any]]] = None,
        execution_policy: Optional[Dict[str, Any]] = None,
        input_contract: Optional[Dict[str, Any]] = None,
        output_contract: Optional[Dict[str, Any]] = None,
        created_by: str = "runtime_tool",
        source_run_id: str = "",
        **kwargs: Any,
    ) -> ToolResult:
        result = await assemble_second_level_skill(
            {
                "name": name,
                "description": description,
                "user_goal": user_goal,
                "intent": intent,
                "first_level_skill_ids": first_level_skill_ids or [],
                "acquisition_result": acquisition_result,
                "acquisition_results": acquisition_results or [],
                "execution_policy": execution_policy
                or {"mode": "single_first_level_skill", "expected_first_level_skill_count": 1},
                "input_contract": input_contract or {"required": ["query"]},
                "output_contract": output_contract or {"schema": "DataResult@v1"},
                "created_by": created_by,
                "source_run_id": source_run_id or None,
            }
        )
        return self.success_response(result.model_dump(mode="json"))


class SecondLevelSkillExecuteTool(BaseTool):
    name: str = "second_level_skill_execute"
    description: str = (
        "Execute a local second-level skill by invoking its explicit first-level skill refs in order."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "second_level_skill_id": {"type": "string"},
            "inputs": {"type": "object"},
            "user_id": {"type": "string"},
            "source_run_id": {"type": "string"},
        },
        "required": ["second_level_skill_id", "inputs"],
    }

    async def execute(
        self,
        second_level_skill_id: str,
        inputs: Dict[str, Any],
        user_id: str = "",
        source_run_id: str = "",
        **kwargs: Any,
    ) -> ToolResult:
        result = await execute_second_level_skill(
            {
                "second_level_skill_id": second_level_skill_id,
                "inputs": inputs,
                "user_id": user_id or None,
                "source_run_id": source_run_id or None,
            }
        )
        return self.success_response(result.model_dump(mode="json"))


class PersonalSpaceSecondLevelSkillExecuteTool(BaseTool):
    name: str = "personal_space_second_level_skill_execute"
    description: str = (
        "Execute an active personal-space second-level skill asset by delegating to its referenced second-level skill."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "asset_id": {"type": "string"},
            "user_id": {"type": "string"},
            "inputs": {"type": "object"},
            "source_run_id": {"type": "string"},
        },
        "required": ["asset_id", "user_id", "inputs"],
    }

    async def execute(
        self,
        asset_id: str,
        user_id: str,
        inputs: Dict[str, Any],
        source_run_id: str = "",
        **kwargs: Any,
    ) -> ToolResult:
        result = await execute_second_level_skill_asset(
            {
                "asset_id": asset_id,
                "user_id": user_id,
                "inputs": inputs,
                "source_run_id": source_run_id or None,
            }
        )
        return self.success_response(result.model_dump(mode="json"))


class SecondLevelSkillAutoComposeCreateTool(BaseTool):
    name: str = "second_level_skill_auto_compose_create"
    description: str = (
        "Automatically compose, validate, and optionally save a reusable second-level skill from a natural-language need."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "user_need": {"type": "string"},
            "user_id": {"type": "string"},
            "validation_inputs": {"type": "object"},
            "auto_save": {"type": "boolean", "default": True},
            "display_name": {"type": "string"},
            "description": {"type": "string"},
            "tags": {"type": "array", "items": {"type": "string"}},
            "allow_local_search": {"type": "boolean", "default": True},
            "allow_remote_search": {"type": "boolean", "default": True},
            "allow_create_fallback": {"type": "boolean", "default": True},
            "remote_sources": {
                "type": "array",
                "items": {"type": "string"},
                "default": ["skillsmp", "skillhub"],
            },
            "remote_source_ref": {"type": "string"},
            "max_first_level_skills": {"type": "integer", "default": 3},
            "source_run_id": {"type": "string"},
        },
        "required": ["user_need", "user_id"],
    }

    async def execute(
        self,
        user_need: str,
        user_id: str,
        validation_inputs: Optional[Dict[str, Any]] = None,
        auto_save: bool = True,
        display_name: str = "",
        description: str = "",
        tags: Optional[list[str]] = None,
        allow_local_search: bool = True,
        allow_remote_search: bool = True,
        allow_create_fallback: bool = True,
        remote_sources: Optional[list[str]] = None,
        remote_source_ref: str = "",
        max_first_level_skills: int = 3,
        source_run_id: str = "",
        **kwargs: Any,
    ) -> ToolResult:
        result = await auto_compose_second_level_skill(
            {
                "user_need": user_need,
                "user_id": user_id,
                "validation_inputs": validation_inputs or {},
                "auto_save": auto_save,
                "display_name": display_name,
                "description": description,
                "tags": tags or [],
                "allow_local_search": allow_local_search,
                "allow_remote_search": allow_remote_search,
                "allow_create_fallback": allow_create_fallback,
                "remote_sources": remote_sources or ["skillsmp", "skillhub"],
                "remote_source_ref": remote_source_ref,
                "max_first_level_skills": max_first_level_skills,
                "source_run_id": source_run_id or None,
            }
        )
        return self.success_response(result.model_dump(mode="json"))


class NaturalLanguageInteractionRouteTool(BaseTool):
    name: str = "natural_language_interaction_route"
    description: str = (
        "Route a natural-language user request as chat-only, first-level route, "
        "second-level candidate confirmation, clarification, or P2-5 fallback."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "user_input": {"type": "string"},
            "user_id": {"type": "string", "default": "default_user"},
            "candidate_limit": {"type": "integer", "default": 3},
            "min_candidate_score": {"type": "number", "default": 0.24},
            "allow_auto_compose_fallback": {"type": "boolean", "default": True},
            "auto_compose_validation_inputs": {"type": "object"},
            "source_run_id": {"type": "string"},
        },
        "required": ["user_input"],
    }

    async def execute(
        self,
        user_input: str,
        user_id: str = "default_user",
        candidate_limit: int = 3,
        min_candidate_score: float = 0.24,
        allow_auto_compose_fallback: bool = True,
        auto_compose_validation_inputs: Optional[Dict[str, Any]] = None,
        source_run_id: str = "",
        **kwargs: Any,
    ) -> ToolResult:
        result = await route_natural_language_interaction(
            {
                "user_input": user_input,
                "user_id": user_id or "default_user",
                "candidate_limit": candidate_limit,
                "min_candidate_score": min_candidate_score,
                "allow_auto_compose_fallback": allow_auto_compose_fallback,
                "auto_compose_validation_inputs": auto_compose_validation_inputs or {},
                "source_run_id": source_run_id or None,
            }
        )
        return self.success_response(result.model_dump(mode="json"))


class TaskTriggerCreateTool(BaseTool):
    name: str = "task_trigger_create"
    description: str = "Create a confirmed trigger for an active personal-space second-level skill asset."
    parameters: dict = {
        "type": "object",
        "properties": {
            "user_id": {"type": "string", "default": "default_user"},
            "asset_id": {"type": "string"},
            "trigger_type": {"type": "string", "enum": ["one_shot", "daily", "weekly"]},
            "schedule": {"type": "object"},
            "timezone": {"type": "string", "default": "UTC"},
            "input_values": {"type": "object"},
        },
        "required": ["user_id", "asset_id", "trigger_type", "schedule"],
    }

    async def execute(
        self,
        user_id: str,
        asset_id: str,
        trigger_type: str,
        schedule: Dict[str, Any],
        timezone: str = "UTC",
        input_values: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> ToolResult:
        result = create_task_trigger(
            {
                "user_id": user_id or "default_user",
                "asset_id": asset_id,
                "trigger_type": trigger_type,
                "schedule": schedule,
                "timezone": timezone or "UTC",
                "input_values": input_values or {},
            }
        )
        return self.success_response(result.model_dump(mode="json"))


class TaskTriggerListTool(BaseTool):
    name: str = "task_trigger_list"
    description: str = "List task triggers owned by a user."
    parameters: dict = {
        "type": "object",
        "properties": {"user_id": {"type": "string", "default": "default_user"}},
        "required": ["user_id"],
    }

    async def execute(self, user_id: str = "default_user", **kwargs: Any) -> ToolResult:
        result = list_task_triggers(user_id or "default_user")
        return self.success_response(result.model_dump(mode="json"))


class TaskTriggerGetTool(BaseTool):
    name: str = "task_trigger_get"
    description: str = "Get one task trigger by user and trigger id."
    parameters: dict = {
        "type": "object",
        "properties": {
            "user_id": {"type": "string", "default": "default_user"},
            "trigger_id": {"type": "string"},
        },
        "required": ["user_id", "trigger_id"],
    }

    async def execute(self, user_id: str, trigger_id: str, **kwargs: Any) -> ToolResult:
        result = get_task_trigger(trigger_id, user_id or "default_user")
        return self.success_response(result.model_dump(mode="json"))


class TaskTriggerControlTool(BaseTool):
    name: str = "task_trigger_control"
    description: str = "Pause, resume, or disable a task trigger."
    parameters: dict = {
        "type": "object",
        "properties": {
            "user_id": {"type": "string", "default": "default_user"},
            "trigger_id": {"type": "string"},
            "action": {"type": "string", "enum": ["pause", "resume", "disable"]},
        },
        "required": ["user_id", "trigger_id", "action"],
    }

    async def execute(
        self, user_id: str, trigger_id: str, action: str, **kwargs: Any
    ) -> ToolResult:
        if action == "pause":
            result = pause_task_trigger(trigger_id, user_id or "default_user")
        elif action == "resume":
            result = resume_task_trigger(trigger_id, user_id or "default_user")
        elif action == "disable":
            result = disable_task_trigger(trigger_id, user_id or "default_user")
        else:
            return self.fail_response(f"unsupported trigger action: {action}")
        return self.success_response(result.model_dump(mode="json"))


class TaskTriggerRunDueTool(BaseTool):
    name: str = "task_trigger_run_due"
    description: str = "Run active due task triggers through personal-space execution."
    parameters: dict = {
        "type": "object",
        "properties": {
            "user_id": {"type": "string"},
            "now": {"type": "string"},
            "limit": {"type": "integer", "default": 50},
        },
    }

    async def execute(
        self,
        user_id: str = "",
        now: str = "",
        limit: int = 50,
        **kwargs: Any,
    ) -> ToolResult:
        result = await run_due_task_triggers(
            {"user_id": user_id or None, "now": now or None, "limit": limit}
        )
        return self.success_response(result.model_dump(mode="json"))


class TaskTriggerFireTool(BaseTool):
    name: str = "task_trigger_fire"
    description: str = "Manually fire one active task trigger through personal-space execution."
    parameters: dict = {
        "type": "object",
        "properties": {
            "user_id": {"type": "string", "default": "default_user"},
            "trigger_id": {"type": "string"},
        },
        "required": ["user_id", "trigger_id"],
    }

    async def execute(self, user_id: str, trigger_id: str, **kwargs: Any) -> ToolResult:
        result = await fire_task_trigger(trigger_id, user_id or "default_user")
        return self.success_response(result.model_dump(mode="json"))


__all__ = [
    "NaturalLanguageInteractionRouteTool",
    "SkillFactoryCreateTool",
    "SkillFirstLevelAcquireTool",
    "SkillRegistryListTool",
    "SecondLevelSkillAssembleTool",
    "SecondLevelSkillAutoComposeCreateTool",
    "SecondLevelSkillExecuteTool",
    "PersonalSpaceSecondLevelSkillExecuteTool",
    "TaskTriggerControlTool",
    "TaskTriggerCreateTool",
    "TaskTriggerFireTool",
    "TaskTriggerGetTool",
    "TaskTriggerListTool",
    "TaskTriggerRunDueTool",
]
