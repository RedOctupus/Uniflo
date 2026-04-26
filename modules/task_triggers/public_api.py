from __future__ import annotations

from typing import Any

from modules.task_triggers.service import TaskTriggerService
from shared.schemas.task_triggers import (
    CreateTaskTriggerRequest,
    RunDueTaskTriggersRequest,
)

task_trigger_service = TaskTriggerService()


def create_task_trigger(request: CreateTaskTriggerRequest | dict[str, Any]):
    return task_trigger_service.create_task_trigger(request)


def list_task_triggers(user_id: str):
    return task_trigger_service.list_task_triggers(user_id)


def get_task_trigger(trigger_id: str, user_id: str):
    return task_trigger_service.get_task_trigger(trigger_id, user_id)


def pause_task_trigger(trigger_id: str, user_id: str):
    return task_trigger_service.pause_task_trigger(trigger_id, user_id)


def resume_task_trigger(trigger_id: str, user_id: str):
    return task_trigger_service.resume_task_trigger(trigger_id, user_id)


def disable_task_trigger(trigger_id: str, user_id: str):
    return task_trigger_service.disable_task_trigger(trigger_id, user_id)


def delete_task_trigger(trigger_id: str, user_id: str):
    return task_trigger_service.delete_task_trigger(trigger_id, user_id)


async def fire_task_trigger(trigger_id: str, user_id: str, **kwargs: Any):
    return await task_trigger_service.fire_task_trigger(trigger_id, user_id, **kwargs)


async def run_due_task_triggers(
    request: RunDueTaskTriggersRequest | dict[str, Any] | None = None
):
    return await task_trigger_service.run_due_task_triggers(request)


__all__ = [
    "create_task_trigger",
    "delete_task_trigger",
    "disable_task_trigger",
    "fire_task_trigger",
    "get_task_trigger",
    "list_task_triggers",
    "pause_task_trigger",
    "resume_task_trigger",
    "run_due_task_triggers",
    "task_trigger_service",
]
