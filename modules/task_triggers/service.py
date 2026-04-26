from __future__ import annotations

import uuid
from datetime import datetime, time, timedelta, timezone
from typing import Any, Callable, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import ValidationError

from modules.task_triggers.store import TaskTriggerStore
from shared.schemas.personal_space import (
    PersonalAssetDetailResult,
    PersonalAssetExecutionResult,
    PersonalAssetFailure,
    PersonalAssetStatus,
)
from shared.schemas.task_triggers import (
    CreateTaskTriggerRequest,
    RunDueTaskTriggersRequest,
    RunDueTaskTriggersResult,
    TaskTrigger,
    TaskTriggerFailure,
    TaskTriggerFailureStage,
    TaskTriggerFireResult,
    TaskTriggerListResult,
    TaskTriggerResult,
    TaskTriggerRunStatus,
    TaskTriggerStatus,
    TaskTriggerType,
    utc_now,
)

GetPersonalAsset = Callable[[str, str], PersonalAssetDetailResult | PersonalAssetFailure]
ExecutePersonalAsset = Callable[[dict[str, Any]], Any]


class TaskTriggerService:
    def __init__(
        self,
        store: Optional[TaskTriggerStore] = None,
        *,
        get_personal_asset: Optional[GetPersonalAsset] = None,
        execute_personal_asset: Optional[ExecutePersonalAsset] = None,
    ) -> None:
        self.store = store or TaskTriggerStore()
        self._get_personal_asset = get_personal_asset
        self._execute_personal_asset = execute_personal_asset

    def create_task_trigger(
        self, request: CreateTaskTriggerRequest | dict[str, Any]
    ) -> TaskTriggerResult | TaskTriggerFailure:
        try:
            payload = (
                request
                if isinstance(request, CreateTaskTriggerRequest)
                else CreateTaskTriggerRequest(**request)
            )
        except (ValidationError, ValueError) as exc:
            return self._failure(
                TaskTriggerFailureStage.CONTRACT_VALIDATION_FAILED,
                "INVALID_TRIGGER_REQUEST",
                "Task trigger create request is invalid.",
                {"reason": self._safe_error(exc)},
                recoverable=True,
            )

        if payload.trigger_type == TaskTriggerType.CONDITION:
            return self._failure(
                TaskTriggerFailureStage.SCHEDULE_VALIDATION_FAILED,
                "CONDITION_TRIGGERS_NOT_IMPLEMENTED",
                "Condition triggers are reserved but not implemented in P2-7.",
                {"trigger_type": payload.trigger_type.value},
                recoverable=True,
            )

        asset_result = self._get_asset(payload.asset_id, payload.user_id)
        if isinstance(asset_result, PersonalAssetFailure):
            return self._asset_failure(asset_result)
        if asset_result.asset.status != PersonalAssetStatus.ACTIVE:
            return self._failure(
                TaskTriggerFailureStage.ASSET_VALIDATION_FAILED,
                "PERSONAL_ASSET_DISABLED",
                "Only active personal-space assets can be triggered.",
                {"asset_id": payload.asset_id, "status": asset_result.asset.status.value},
                recoverable=True,
            )

        now = utc_now()
        next_run_at_or_failure = self.compute_next_run_at(
            payload.trigger_type, payload.schedule, payload.timezone, now=now
        )
        if isinstance(next_run_at_or_failure, TaskTriggerFailure):
            return next_run_at_or_failure

        trigger = TaskTrigger(
            trigger_id=f"trg_{uuid.uuid4().hex[:12]}",
            user_id=payload.user_id,
            asset_id=payload.asset_id,
            trigger_type=payload.trigger_type,
            schedule=payload.schedule,
            condition=payload.condition,
            timezone=payload.timezone,
            input_values=payload.input_values,
            status=payload.status,
            next_run_at=next_run_at_or_failure
            if payload.status == TaskTriggerStatus.ACTIVE
            else None,
            created_at=now,
            updated_at=now,
        )
        try:
            self.store.save(trigger)
        except Exception as exc:
            return self._failure(
                TaskTriggerFailureStage.PERSISTENCE_FAILED,
                "TRIGGER_PERSISTENCE_FAILED",
                "Failed to persist task trigger.",
                {"reason": self._safe_error(exc)},
                recoverable=True,
            )
        return TaskTriggerResult(trigger=trigger)

    def list_task_triggers(self, user_id: str) -> TaskTriggerListResult:
        return TaskTriggerListResult(items=self.store.list_by_user(user_id))

    def get_task_trigger(
        self, trigger_id: str, user_id: str
    ) -> TaskTriggerResult | TaskTriggerFailure:
        trigger = self.store.get(trigger_id, user_id)
        if trigger is None:
            return self._not_found(trigger_id, user_id)
        return TaskTriggerResult(trigger=trigger)

    def pause_task_trigger(
        self, trigger_id: str, user_id: str
    ) -> TaskTriggerResult | TaskTriggerFailure:
        return self._set_status(trigger_id, user_id, TaskTriggerStatus.PAUSED)

    def resume_task_trigger(
        self, trigger_id: str, user_id: str
    ) -> TaskTriggerResult | TaskTriggerFailure:
        trigger = self.store.get(trigger_id, user_id)
        if trigger is None:
            return self._not_found(trigger_id, user_id)
        if trigger.status == TaskTriggerStatus.DISABLED:
            return self._inactive(trigger, "TRIGGER_DISABLED", recoverable=True)
        next_run_at = self.compute_next_run_at(
            trigger.trigger_type, trigger.schedule, trigger.timezone, now=utc_now()
        )
        if isinstance(next_run_at, TaskTriggerFailure):
            return next_run_at
        updated = trigger.model_copy(
            update={
                "status": TaskTriggerStatus.ACTIVE,
                "next_run_at": next_run_at,
                "last_error": {},
                "updated_at": utc_now(),
            }
        )
        self.store.update(updated)
        return TaskTriggerResult(trigger=updated)

    def disable_task_trigger(
        self, trigger_id: str, user_id: str
    ) -> TaskTriggerResult | TaskTriggerFailure:
        return self._set_status(trigger_id, user_id, TaskTriggerStatus.DISABLED)

    def delete_task_trigger(self, trigger_id: str, user_id: str) -> TaskTriggerResult | TaskTriggerFailure:
        trigger = self.store.get(trigger_id, user_id)
        if trigger is None:
            return self._not_found(trigger_id, user_id)
        if not self.store.delete(trigger_id, user_id):
            return self._not_found(trigger_id, user_id)
        return TaskTriggerResult(trigger=trigger)

    async def fire_task_trigger(
        self, trigger_id: str, user_id: str, *, now: Optional[datetime] = None
    ) -> TaskTriggerFireResult | TaskTriggerFailure:
        trigger = self.store.get(trigger_id, user_id)
        if trigger is None:
            return self._not_found(trigger_id, user_id)
        return await self._fire(trigger, now=now or utc_now(), manual=True)

    async def run_due_task_triggers(
        self, request: RunDueTaskTriggersRequest | dict[str, Any] | None = None
    ) -> RunDueTaskTriggersResult | TaskTriggerFailure:
        try:
            payload = (
                request
                if isinstance(request, RunDueTaskTriggersRequest)
                else RunDueTaskTriggersRequest(**(request or {}))
            )
        except (ValidationError, ValueError) as exc:
            return self._failure(
                TaskTriggerFailureStage.CONTRACT_VALIDATION_FAILED,
                "INVALID_RUN_DUE_REQUEST",
                "Run-due trigger request is invalid.",
                {"reason": self._safe_error(exc)},
                recoverable=True,
            )
        now = (payload.now or utc_now()).astimezone(timezone.utc)
        attempted: list[TaskTriggerFireResult] = []
        skipped: list[TaskTriggerFireResult] = []
        for trigger in self.store.due(now, user_id=payload.user_id, limit=payload.limit):
            result = await self._fire(trigger, now=now, manual=False)
            if isinstance(result, TaskTriggerFailure):
                attempted.append(
                    TaskTriggerFireResult(
                        trigger_id=trigger.trigger_id,
                        status=TaskTriggerRunStatus.FAILED,
                        fired_at=now,
                        error=result.model_dump(mode="json"),
                    )
                )
            elif result.status == TaskTriggerRunStatus.SKIPPED:
                skipped.append(result)
            else:
                attempted.append(result)
        return RunDueTaskTriggersResult(now=now, attempted=attempted, skipped=skipped)

    def compute_next_run_at(
        self,
        trigger_type: TaskTriggerType,
        schedule: dict[str, Any],
        timezone_name: str,
        *,
        now: Optional[datetime] = None,
    ) -> datetime | TaskTriggerFailure:
        now_utc = (now or utc_now()).astimezone(timezone.utc)
        try:
            tz = ZoneInfo(timezone_name or "UTC")
        except ZoneInfoNotFoundError:
            return self._failure(
                TaskTriggerFailureStage.SCHEDULE_VALIDATION_FAILED,
                "INVALID_TIMEZONE",
                "Trigger timezone is invalid.",
                {"timezone": timezone_name},
                recoverable=True,
            )
        local_now = now_utc.astimezone(tz)
        try:
            if trigger_type == TaskTriggerType.ONE_SHOT:
                run_at_raw = schedule.get("run_at")
                if not run_at_raw:
                    raise ValueError("run_at is required")
                run_at = self._parse_datetime(run_at_raw).astimezone(timezone.utc)
                return run_at
            if trigger_type == TaskTriggerType.DAILY:
                tod = self._parse_time(schedule.get("time_of_day"))
                candidate = datetime.combine(local_now.date(), tod, tzinfo=tz)
                if candidate <= local_now:
                    candidate += timedelta(days=1)
                return candidate.astimezone(timezone.utc)
            if trigger_type == TaskTriggerType.WEEKLY:
                tod = self._parse_time(schedule.get("time_of_day"))
                weekday = int(schedule.get("weekday"))
                if weekday < 0 or weekday > 6:
                    raise ValueError("weekday must be 0-6")
                days = (weekday - local_now.weekday()) % 7
                candidate = datetime.combine(
                    local_now.date() + timedelta(days=days), tod, tzinfo=tz
                )
                if candidate <= local_now:
                    candidate += timedelta(days=7)
                return candidate.astimezone(timezone.utc)
        except Exception as exc:
            return self._failure(
                TaskTriggerFailureStage.SCHEDULE_VALIDATION_FAILED,
                "INVALID_TRIGGER_SCHEDULE",
                "Trigger schedule is invalid.",
                {"reason": self._safe_error(exc), "schedule": schedule},
                recoverable=True,
            )
        return self._failure(
            TaskTriggerFailureStage.SCHEDULE_VALIDATION_FAILED,
            "UNSUPPORTED_TRIGGER_TYPE",
            "Trigger type is not supported by P2-7.",
            {"trigger_type": trigger_type.value},
            recoverable=True,
        )

    async def _fire(
        self, trigger: TaskTrigger, *, now: datetime, manual: bool
    ) -> TaskTriggerFireResult | TaskTriggerFailure:
        if trigger.status != TaskTriggerStatus.ACTIVE:
            result = TaskTriggerFireResult(
                trigger_id=trigger.trigger_id,
                status=TaskTriggerRunStatus.SKIPPED,
                fired_at=now,
                error={
                    "error_code": "TRIGGER_NOT_ACTIVE",
                    "status": trigger.status.value,
                    "manual": manual,
                },
                next_run_at=trigger.next_run_at,
            )
            return result

        asset_result = self._get_asset(trigger.asset_id, trigger.user_id)
        if isinstance(asset_result, PersonalAssetFailure):
            failure = self._asset_failure(asset_result)
            return self._record_failure(trigger, failure, now)
        if asset_result.asset.status != PersonalAssetStatus.ACTIVE:
            failure = self._failure(
                TaskTriggerFailureStage.ASSET_VALIDATION_FAILED,
                "PERSONAL_ASSET_DISABLED",
                "Personal-space asset is disabled and cannot be triggered.",
                {"asset_id": trigger.asset_id, "status": asset_result.asset.status.value},
                recoverable=True,
            )
            return self._record_failure(trigger, failure, now)
        if not trigger.input_values:
            failure = self._failure(
                TaskTriggerFailureStage.EXECUTION_FAILED,
                "TRIGGER_INPUTS_MISSING",
                "Trigger execution inputs are missing.",
                {"asset_id": trigger.asset_id, "trigger_id": trigger.trigger_id},
                recoverable=True,
            )
            return self._record_failure(trigger, failure, now)

        execute = self._get_execute()
        try:
            raw = await execute(
                {
                    "asset_id": trigger.asset_id,
                    "user_id": trigger.user_id,
                    "inputs": trigger.input_values,
                    "source_run_id": f"trigger:{trigger.trigger_id}",
                }
            )
        except Exception as exc:
            failure = self._failure(
                TaskTriggerFailureStage.EXECUTION_FAILED,
                "TRIGGER_EXECUTION_EXCEPTION",
                "Trigger execution raised before a result was returned.",
                {"reason": self._safe_error(exc)},
                recoverable=True,
            )
            return self._record_failure(trigger, failure, now)

        payload = raw.model_dump(mode="json") if hasattr(raw, "model_dump") else dict(raw)
        execution = payload.get("execution") or {}
        run_id = execution.get("run_id") or payload.get("run_id")
        summary = execution.get("output_summary") or payload.get("output_summary") or payload
        artifact_refs = self._extract_artifact_refs(execution)
        evidence = self._classify_downstream_result(payload)
        failed = evidence["status"] == TaskTriggerRunStatus.FAILED
        partial = evidence["status"] == TaskTriggerRunStatus.PARTIAL
        error = evidence["error"] if failed or partial else {}
        next_run_at = self._next_after_fire(trigger, now)
        updated = trigger.model_copy(
            update={
                "status": TaskTriggerStatus.DISABLED
                if trigger.trigger_type == TaskTriggerType.ONE_SHOT
                else trigger.status,
                "last_run_at": now,
                "last_run_id": run_id,
                "last_result_summary": summary if not failed else {},
                "last_artifact_refs": artifact_refs,
                "last_error": error,
                "next_run_at": next_run_at,
                "updated_at": utc_now(),
            }
        )
        self.store.update(updated)
        return TaskTriggerFireResult(
            trigger_id=trigger.trigger_id,
            status=evidence["status"],
            fired_at=now,
            run_id=run_id,
            result_summary=summary if not failed else {},
            artifact_refs=artifact_refs,
            error=error,
            failed_step=evidence["failed_step"],
            provider=evidence["provider"],
            source=evidence["source"],
            downstream_statuses=evidence["downstream_statuses"],
            next_run_at=next_run_at,
        )

    def _record_failure(
        self, trigger: TaskTrigger, failure: TaskTriggerFailure, now: datetime
    ) -> TaskTriggerFireResult:
        next_run_at = self._next_after_fire(trigger, now)
        updated = trigger.model_copy(
            update={
                "status": TaskTriggerStatus.DISABLED
                if trigger.trigger_type == TaskTriggerType.ONE_SHOT
                else trigger.status,
                "last_run_at": now,
                "last_run_id": None,
                "last_result_summary": {},
                "last_artifact_refs": [],
                "last_error": failure.model_dump(mode="json"),
                "next_run_at": next_run_at,
                "updated_at": utc_now(),
            }
        )
        self.store.update(updated)
        return TaskTriggerFireResult(
            trigger_id=trigger.trigger_id,
            status=TaskTriggerRunStatus.FAILED,
            fired_at=now,
            error=failure.model_dump(mode="json"),
            next_run_at=next_run_at,
        )

    def _classify_downstream_result(self, payload: dict[str, Any]) -> dict[str, Any]:
        execution = payload.get("execution") or {}
        summary = execution.get("output_summary") or payload.get("output_summary") or {}
        downstream_statuses = self._downstream_statuses(execution, summary, payload)
        provider = self._provider_from_payload(execution, summary, payload)
        source = self._source_from_payload(execution, summary, payload)
        failed_step = next(
            (
                item
                for item in downstream_statuses
                if str(item.get("status") or "").lower()
                in {"failed", "error", "timeout", "degraded", "partial"}
            ),
            {},
        )
        error = self._error_from_payload(payload, execution, summary, failed_step)

        if payload.get("status") == "failed" or execution.get("status") == "failed":
            return {
                "status": TaskTriggerRunStatus.FAILED,
                "error": error or payload or execution,
                "failed_step": failed_step,
                "provider": provider,
                "source": source,
                "downstream_statuses": downstream_statuses,
            }
        if self._has_provider_errors(execution, summary, payload):
            return {
                "status": TaskTriggerRunStatus.FAILED,
                "error": error,
                "failed_step": failed_step,
                "provider": provider,
                "source": source,
                "downstream_statuses": downstream_statuses,
            }
        if self._has_partial_downstream(summary, downstream_statuses):
            return {
                "status": TaskTriggerRunStatus.PARTIAL,
                "error": error,
                "failed_step": failed_step,
                "provider": provider,
                "source": source,
                "downstream_statuses": downstream_statuses,
            }
        if self._provider_backed_empty_result(execution, summary, payload):
            return {
                "status": TaskTriggerRunStatus.FAILED,
                "error": {
                    "error_code": "PROVIDER_EMPTY_RESULT",
                    "message": "Provider-backed trigger execution returned no usable records.",
                    "provider": provider,
                    "source": source,
                },
                "failed_step": failed_step,
                "provider": provider,
                "source": source,
                "downstream_statuses": downstream_statuses,
            }
        return {
            "status": TaskTriggerRunStatus.SUCCESS,
            "error": {},
            "failed_step": {},
            "provider": provider,
            "source": source,
            "downstream_statuses": downstream_statuses,
        }

    def _downstream_statuses(
        self,
        execution: dict[str, Any],
        summary: dict[str, Any],
        payload: dict[str, Any],
    ) -> list[dict[str, Any]]:
        statuses: list[dict[str, Any]] = []
        if execution.get("status"):
            statuses.append(
                {
                    "scope": "second_level",
                    "status": execution.get("status"),
                    "run_id": execution.get("run_id"),
                    "error_code": execution.get("error_code"),
                }
            )
        for index, result in enumerate(summary.get("first_level_results") or [], start=1):
            status = result.get("status") or result.get("state") or (
                "failed" if result.get("success") is False else ""
            )
            item = {
                "scope": "first_level",
                "order": index,
                "status": status or "completed",
                "skill_id": result.get("first_level_skill_id") or result.get("skill_id"),
                "provider": result.get("provider"),
            }
            if result.get("error") or result.get("error_summary"):
                item["error"] = result.get("error_summary") or result.get("error")
                if not status:
                    item["status"] = "failed"
            statuses.append(item)
            for step_index, step in enumerate(result.get("steps") or [], start=1):
                step_data = self._json_dict(step.get("output"))
                errors = step_data.get("errors") or []
                if errors:
                    statuses.append(
                        {
                            "scope": "provider_step",
                            "order": index,
                            "step": step_index,
                            "status": "failed",
                            "provider": step_data.get("provider"),
                            "error": errors[0],
                        }
                    )
        if payload.get("status") == "failed" and not statuses:
            statuses.append({"scope": "personal_space", "status": "failed"})
        return statuses

    def _provider_from_payload(
        self, execution: dict[str, Any], summary: dict[str, Any], payload: dict[str, Any]
    ) -> str:
        for source in [summary, execution, payload]:
            provider = source.get("provider") if isinstance(source, dict) else ""
            if provider:
                return str(provider)
        for result in summary.get("first_level_results") or []:
            if result.get("provider"):
                return str(result.get("provider"))
            for step in result.get("steps") or []:
                data = self._json_dict(step.get("output"))
                if data.get("provider"):
                    return str(data.get("provider"))
                for record in data.get("records") or []:
                    extra = record.get("extra") or {}
                    if extra.get("provider"):
                        return str(extra.get("provider"))
        return ""

    def _source_from_payload(
        self, execution: dict[str, Any], summary: dict[str, Any], payload: dict[str, Any]
    ) -> str:
        for source in [summary, execution, payload]:
            value = source.get("source") if isinstance(source, dict) else ""
            if value:
                return str(value)
        return ""

    def _error_from_payload(
        self,
        payload: dict[str, Any],
        execution: dict[str, Any],
        summary: dict[str, Any],
        failed_step: dict[str, Any],
    ) -> dict[str, Any]:
        for source in [execution, payload, summary]:
            if source.get("error_code") or source.get("message") or source.get("details"):
                return {
                    "error_code": source.get("error_code") or "DOWNSTREAM_EXECUTION_FAILED",
                    "message": source.get("message") or source.get("summary") or "Downstream execution failed.",
                    "details": source.get("details") or {},
                }
        if failed_step:
            return {
                "error_code": "DOWNSTREAM_STEP_FAILED",
                "message": str(failed_step.get("error") or failed_step.get("status") or "Downstream step failed."),
                "details": failed_step,
            }
        provider_errors = self._provider_errors(summary)
        if provider_errors:
            return {
                "error_code": "PROVIDER_ERROR",
                "message": provider_errors[0],
                "details": {"errors": provider_errors[:3]},
            }
        return {}

    def _has_provider_errors(
        self, execution: dict[str, Any], summary: dict[str, Any], payload: dict[str, Any]
    ) -> bool:
        return bool(self._provider_errors(summary)) or bool(
            payload.get("provider_error") or execution.get("provider_error")
        )

    def _provider_errors(self, summary: dict[str, Any]) -> list[str]:
        errors: list[str] = []
        for result in summary.get("first_level_results") or []:
            for step in result.get("steps") or []:
                data = self._json_dict(step.get("output"))
                errors.extend(str(item) for item in data.get("errors") or [])
        return errors

    def _has_partial_downstream(
        self, summary: dict[str, Any], downstream_statuses: list[dict[str, Any]]
    ) -> bool:
        if str(summary.get("status") or "").lower() == "partial":
            return True
        if summary.get("success") is False and summary.get("first_level_results"):
            return True
        statuses = {str(item.get("status") or "").lower() for item in downstream_statuses}
        return bool(statuses & {"partial", "degraded"}) or (
            "failed" in statuses and "completed" in statuses
        )

    def _provider_backed_empty_result(
        self, execution: dict[str, Any], summary: dict[str, Any], payload: dict[str, Any]
    ) -> bool:
        provider = self._provider_from_payload(execution, summary, payload)
        if not provider:
            return False
        if "mock" in provider.lower():
            return True
        if summary.get("first_level_results") and not self._records_from_summary(summary):
            return True
        return False

    def _records_from_summary(self, summary: dict[str, Any]) -> list[dict[str, Any]]:
        records: list[dict[str, Any]] = []
        for result in summary.get("first_level_results") or []:
            for step in result.get("steps") or []:
                data = self._json_dict(step.get("output"))
                records.extend(data.get("records") or [])
        return records

    def _next_after_fire(self, trigger: TaskTrigger, now: datetime) -> Optional[datetime]:
        if trigger.trigger_type == TaskTriggerType.ONE_SHOT:
            return None
        value = self.compute_next_run_at(
            trigger.trigger_type,
            trigger.schedule,
            trigger.timezone,
            now=now + timedelta(seconds=1),
        )
        return None if isinstance(value, TaskTriggerFailure) else value

    def _set_status(
        self, trigger_id: str, user_id: str, status: TaskTriggerStatus
    ) -> TaskTriggerResult | TaskTriggerFailure:
        trigger = self.store.get(trigger_id, user_id)
        if trigger is None:
            return self._not_found(trigger_id, user_id)
        next_run_at = trigger.next_run_at if status == TaskTriggerStatus.ACTIVE else None
        updated = trigger.model_copy(
            update={"status": status, "next_run_at": next_run_at, "updated_at": utc_now()}
        )
        self.store.update(updated)
        return TaskTriggerResult(trigger=updated)

    def _get_asset(self, asset_id: str, user_id: str) -> PersonalAssetDetailResult | PersonalAssetFailure:
        get_asset = self._get_personal_asset
        if get_asset is None:
            from modules.personal_space.public_api import get_second_level_skill_asset

            get_asset = get_second_level_skill_asset
        return get_asset(asset_id, user_id)

    def _get_execute(self) -> ExecutePersonalAsset:
        if self._execute_personal_asset is not None:
            return self._execute_personal_asset
        from modules.personal_space.public_api import execute_second_level_skill_asset

        return execute_second_level_skill_asset

    def _asset_failure(self, failure: PersonalAssetFailure) -> TaskTriggerFailure:
        return self._failure(
            TaskTriggerFailureStage.ASSET_VALIDATION_FAILED,
            failure.error_code,
            failure.message,
            failure.model_dump(mode="json"),
            recoverable=failure.recoverable,
        )

    def _inactive(
        self, trigger: TaskTrigger, error_code: str, *, recoverable: bool
    ) -> TaskTriggerFailure:
        return self._failure(
            TaskTriggerFailureStage.TRIGGER_INACTIVE,
            error_code,
            "Trigger is not active.",
            {"trigger_id": trigger.trigger_id, "status": trigger.status.value},
            recoverable=recoverable,
        )

    def _not_found(self, trigger_id: str, user_id: str) -> TaskTriggerFailure:
        return self._failure(
            TaskTriggerFailureStage.TRIGGER_NOT_FOUND,
            "TRIGGER_NOT_FOUND",
            "Task trigger was not found for the requested user.",
            {"trigger_id": trigger_id, "user_id": user_id},
            recoverable=True,
        )

    def _failure(
        self,
        stage: TaskTriggerFailureStage,
        error_code: str,
        message: str,
        details: Optional[dict[str, Any]] = None,
        *,
        recoverable: bool = False,
    ) -> TaskTriggerFailure:
        return TaskTriggerFailure(
            stage=stage,
            error_code=error_code,
            message=message,
            details=details or {},
            recoverable=recoverable,
        )

    @staticmethod
    def _parse_datetime(value: Any) -> datetime:
        if isinstance(value, datetime):
            dt_value = value
        else:
            dt_value = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if dt_value.tzinfo is None:
            dt_value = dt_value.replace(tzinfo=timezone.utc)
        return dt_value

    @staticmethod
    def _parse_time(value: Any) -> time:
        if isinstance(value, time):
            return value
        text = str(value or "").strip()
        parts = text.split(":")
        if len(parts) < 2:
            raise ValueError("time_of_day must be HH:MM")
        return time(hour=int(parts[0]), minute=int(parts[1]))

    @staticmethod
    def _extract_artifact_refs(execution: dict[str, Any]) -> list[str]:
        refs = execution.get("artifact_refs") or []
        output: list[str] = []
        for item in refs:
            if isinstance(item, str):
                output.append(item)
            elif isinstance(item, dict):
                ref = item.get("artifact_id") or item.get("id")
                if ref:
                    output.append(str(ref))
        return output

    @staticmethod
    def _json_dict(value: Any) -> dict[str, Any]:
        if isinstance(value, dict):
            return value
        try:
            import json

            parsed = json.loads(str(value))
        except Exception:
            return {}
        return parsed if isinstance(parsed, dict) else {}

    @staticmethod
    def _safe_error(exc: Exception) -> str:
        return str(exc).splitlines()[0][:300]
