from __future__ import annotations

from datetime import datetime, timezone

import pytest

from modules.task_triggers.service import TaskTriggerService
from modules.task_triggers.store import TaskTriggerStore
from shared.schemas.personal_space import (
    PersonalAssetDetailResult,
    PersonalAssetExecutionResult,
    PersonalAssetFailure,
    PersonalAssetFailureStage,
    PersonalAssetStatus,
    PersonalSpaceSecondLevelSkillAsset,
)
from shared.schemas.second_level_skill import SecondLevelSkillExecutionResult
from shared.schemas.second_level_skill import SecondLevelFailureStage, SecondLevelSkillFailure
from shared.schemas.task_triggers import (
    RunDueTaskTriggersResult,
    TaskTriggerFailure,
    TaskTriggerFireResult,
    TaskTriggerListResult,
    TaskTriggerResult,
    TaskTriggerRunStatus,
    TaskTriggerStatus,
    TaskTriggerType,
)


def _asset(status: PersonalAssetStatus = PersonalAssetStatus.ACTIVE):
    return PersonalSpaceSecondLevelSkillAsset(
        asset_id="psa_weather",
        user_id="user_a",
        display_name="Shanghai Weather",
        description="Weather asset",
        tags=["weather"],
        status=status,
        source_second_level_skill_id="sls_weather",
        default_inputs={"query": "上海亲子两日游安排", "trip_dates": "下周末"},
        last_successful_inputs={
            "query": "上海亲子两日游安排",
            "city": "上海",
            "trip_dates": "下周末",
        },
    )


class FakePersonalSpace:
    def __init__(self) -> None:
        self.assets = {"psa_weather": _asset()}
        self.execute_calls = []

    def get(self, asset_id: str, user_id: str):
        asset = self.assets.get(asset_id)
        if asset is None or asset.user_id != user_id:
            return PersonalAssetFailure(
                stage=PersonalAssetFailureStage.ASSET_NOT_FOUND,
                error_code="PERSONAL_ASSET_NOT_FOUND",
                message="missing",
                details={"asset_id": asset_id, "user_id": user_id},
                recoverable=True,
            )
        return PersonalAssetDetailResult(asset=asset)

    async def execute(self, request: dict):
        self.execute_calls.append(request)
        return PersonalAssetExecutionResult(
            asset=self.assets[request["asset_id"]],
            execution=SecondLevelSkillExecutionResult(
                second_level_skill_id="sls_weather",
                run_id="run_trigger_exec",
                output_summary={
                    "success": True,
                    "provider": "open_meteo",
                    "query": request["inputs"].get("query"),
                },
                artifact_refs=[],
            ),
        )


class FailingPersonalSpace(FakePersonalSpace):
    async def execute(self, request: dict):
        self.execute_calls.append(request)
        return PersonalAssetExecutionResult(
            asset=self.assets[request["asset_id"]],
            execution=SecondLevelSkillFailure(
                stage=SecondLevelFailureStage.EXECUTION_FAILED,
                error_code="FIRST_LEVEL_EXECUTION_FAILED",
                message="provider down",
                details={"skill_id": "weather_forecast", "provider": "open_meteo"},
                run_id="run_failed_trigger",
                recoverable=True,
            ),
        )


class PartialPersonalSpace(FakePersonalSpace):
    async def execute(self, request: dict):
        self.execute_calls.append(request)
        return PersonalAssetExecutionResult(
            asset=self.assets[request["asset_id"]],
            execution=SecondLevelSkillExecutionResult(
                second_level_skill_id="sls_weather",
                run_id="run_partial_trigger",
                output_summary={
                    "success": False,
                    "provider": "open_meteo",
                    "first_level_results": [
                        {"first_level_skill_id": "weather", "status": "completed"},
                        {
                            "first_level_skill_id": "local_life",
                            "status": "failed",
                            "error_summary": "provider timeout",
                        },
                    ],
                },
            ),
        )


class EmptyProviderPersonalSpace(FakePersonalSpace):
    async def execute(self, request: dict):
        self.execute_calls.append(request)
        return PersonalAssetExecutionResult(
            asset=self.assets[request["asset_id"]],
            execution=SecondLevelSkillExecutionResult(
                second_level_skill_id="sls_weather",
                run_id="run_empty_trigger",
                output_summary={
                    "success": True,
                    "first_level_results": [
                        {
                            "provider": "open_meteo",
                            "steps": [
                                {
                                    "output": '{"provider":"open_meteo","records":[],"errors":[]}'
                                }
                            ],
                        }
                    ],
                },
            ),
        )


def _service(tmp_path, fake: FakePersonalSpace | None = None) -> TaskTriggerService:
    fake = fake or FakePersonalSpace()
    return TaskTriggerService(
        store=TaskTriggerStore(tmp_path / "triggers.db"),
        get_personal_asset=fake.get,
        execute_personal_asset=fake.execute,
    )


def _create_one_shot(service: TaskTriggerService, run_at: str = "2026-04-25T01:00:00Z"):
    result = service.create_task_trigger(
        {
            "user_id": "user_a",
            "asset_id": "psa_weather",
            "trigger_type": "one_shot",
            "schedule": {"run_at": run_at},
            "timezone": "Asia/Shanghai",
            "input_values": {"query": "上海明天天气"},
        }
    )
    assert isinstance(result, TaskTriggerResult)
    return result.trigger


def test_create_list_detail_and_missing_asset_validation(tmp_path):
    fake = FakePersonalSpace()
    service = _service(tmp_path, fake)

    trigger = _create_one_shot(service)

    assert trigger.trigger_id.startswith("trg_")
    assert trigger.status == TaskTriggerStatus.ACTIVE
    assert trigger.next_run_at == datetime(2026, 4, 25, 1, 0, tzinfo=timezone.utc)
    listed = service.list_task_triggers("user_a")
    assert isinstance(listed, TaskTriggerListResult)
    assert [item.trigger_id for item in listed.items] == [trigger.trigger_id]
    detail = service.get_task_trigger(trigger.trigger_id, "user_a")
    assert isinstance(detail, TaskTriggerResult)
    assert detail.trigger.input_values["query"] == "上海明天天气"

    missing = service.create_task_trigger(
        {
            "user_id": "user_a",
            "asset_id": "missing",
            "trigger_type": "one_shot",
            "schedule": {"run_at": "2026-04-25T01:00:00Z"},
        }
    )
    assert isinstance(missing, TaskTriggerFailure)
    assert missing.error_code == "PERSONAL_ASSET_NOT_FOUND"


def test_disabled_asset_rejected_on_create(tmp_path):
    fake = FakePersonalSpace()
    fake.assets["psa_weather"] = _asset(PersonalAssetStatus.DISABLED)
    service = _service(tmp_path, fake)

    result = service.create_task_trigger(
        {
            "user_id": "user_a",
            "asset_id": "psa_weather",
            "trigger_type": "one_shot",
            "schedule": {"run_at": "2026-04-25T01:00:00Z"},
        }
    )

    assert isinstance(result, TaskTriggerFailure)
    assert result.error_code == "PERSONAL_ASSET_DISABLED"


def test_next_run_calculation_daily_and_weekly(tmp_path):
    service = _service(tmp_path)
    now = datetime(2026, 4, 25, 0, 30, tzinfo=timezone.utc)

    daily = service.compute_next_run_at(
        TaskTriggerType.DAILY,
        {"time_of_day": "08:00"},
        "Asia/Shanghai",
        now=now,
    )
    weekly = service.compute_next_run_at(
        TaskTriggerType.WEEKLY,
        {"weekday": 0, "time_of_day": "09:00"},
        "Asia/Shanghai",
        now=now,
    )

    assert daily == datetime(2026, 4, 26, 0, 0, tzinfo=timezone.utc)
    assert weekly == datetime(2026, 4, 27, 1, 0, tzinfo=timezone.utc)


@pytest.mark.asyncio
async def test_manual_fire_executes_and_disables_one_shot(tmp_path):
    fake = FakePersonalSpace()
    service = _service(tmp_path, fake)
    trigger = _create_one_shot(service, "2026-04-25T00:00:00Z")

    result = await service.fire_task_trigger(
        trigger.trigger_id,
        "user_a",
        now=datetime(2026, 4, 25, 0, 0, tzinfo=timezone.utc),
    )

    assert result.status == TaskTriggerRunStatus.SUCCESS
    assert result.run_id == "run_trigger_exec"
    assert result.result_summary["provider"] == "open_meteo"
    assert fake.execute_calls[0]["asset_id"] == "psa_weather"
    assert fake.execute_calls[0]["source_run_id"].startswith("trigger:")
    assert fake.execute_calls[0]["inputs"] == {"query": "上海明天天气"}
    detail = service.get_task_trigger(trigger.trigger_id, "user_a")
    assert detail.trigger.status == TaskTriggerStatus.DISABLED
    assert detail.trigger.last_run_id == "run_trigger_exec"
    assert detail.trigger.next_run_at is None


@pytest.mark.asyncio
async def test_run_due_recurring_updates_next_run(tmp_path):
    fake = FakePersonalSpace()
    service = _service(tmp_path, fake)
    created = service.create_task_trigger(
        {
            "user_id": "user_a",
            "asset_id": "psa_weather",
            "trigger_type": "daily",
            "schedule": {"time_of_day": "08:00"},
            "timezone": "Asia/Shanghai",
            "input_values": {"query": "上海天气"},
        }
    )
    assert isinstance(created, TaskTriggerResult)
    trigger = created.trigger.model_copy(
        update={"next_run_at": datetime(2026, 4, 25, 0, 0, tzinfo=timezone.utc)}
    )
    service.store.update(trigger)

    result = await service.run_due_task_triggers(
        {"user_id": "user_a", "now": "2026-04-25T00:00:00Z"}
    )

    assert result.attempted[0].status == TaskTriggerRunStatus.SUCCESS
    assert fake.execute_calls[0]["inputs"] == {"query": "上海天气"}
    detail = service.get_task_trigger(trigger.trigger_id, "user_a")
    assert detail.trigger.status == TaskTriggerStatus.ACTIVE
    assert detail.trigger.next_run_at == datetime(2026, 4, 26, 0, 0, tzinfo=timezone.utc)


@pytest.mark.asyncio
async def test_pause_resume_disable_delete_lifecycle(tmp_path):
    fake = FakePersonalSpace()
    service = _service(tmp_path, fake)
    trigger = _create_one_shot(service, "2026-04-25T00:00:00Z")

    paused = service.pause_task_trigger(trigger.trigger_id, "user_a")
    assert paused.trigger.status == TaskTriggerStatus.PAUSED
    due = await service.run_due_task_triggers({"user_id": "user_a", "now": "2026-04-25T00:00:00Z"})
    assert due.attempted == []
    assert fake.execute_calls == []

    resumed = service.resume_task_trigger(trigger.trigger_id, "user_a")
    assert resumed.trigger.status == TaskTriggerStatus.ACTIVE
    disabled = service.disable_task_trigger(trigger.trigger_id, "user_a")
    assert disabled.trigger.status == TaskTriggerStatus.DISABLED
    fire = await service.fire_task_trigger(trigger.trigger_id, "user_a")
    assert fire.status == TaskTriggerRunStatus.SKIPPED

    deleted = service.delete_task_trigger(trigger.trigger_id, "user_a")
    assert deleted.trigger.trigger_id == trigger.trigger_id
    missing = service.get_task_trigger(trigger.trigger_id, "user_a")
    assert isinstance(missing, TaskTriggerFailure)


@pytest.mark.asyncio
async def test_manual_fire_uses_persisted_complex_trigger_inputs(tmp_path):
    fake = FakePersonalSpace()
    service = _service(tmp_path, fake)
    created = service.create_task_trigger(
        {
            "user_id": "user_a",
            "asset_id": "psa_weather",
            "trigger_type": "daily",
            "schedule": {"time_of_day": "08:00"},
            "timezone": "Asia/Shanghai",
            "input_values": {
                "query": "上海亲子两日游安排",
                "city": "上海",
                "trip_dates": "下周末",
            },
        }
    )
    assert isinstance(created, TaskTriggerResult)

    result = await service.fire_task_trigger(
        created.trigger.trigger_id,
        "user_a",
        now=datetime(2026, 4, 25, 0, 0, tzinfo=timezone.utc),
    )

    assert result.status == TaskTriggerRunStatus.SUCCESS
    assert fake.execute_calls[0]["inputs"]["trip_dates"] == "下周末"
    assert fake.execute_calls[0]["inputs"]["city"] == "上海"


@pytest.mark.asyncio
async def test_manual_fire_reports_nested_downstream_failure(tmp_path):
    fake = FailingPersonalSpace()
    service = _service(tmp_path, fake)
    trigger = _create_one_shot(service, "2026-04-25T00:00:00Z")

    result = await service.fire_task_trigger(
        trigger.trigger_id,
        "user_a",
        now=datetime(2026, 4, 25, 0, 0, tzinfo=timezone.utc),
    )

    assert result.status == TaskTriggerRunStatus.FAILED
    assert result.run_id == "run_failed_trigger"
    assert result.error["error_code"] == "FIRST_LEVEL_EXECUTION_FAILED"
    assert result.downstream_statuses[0]["status"] == "failed"
    detail = service.get_task_trigger(trigger.trigger_id, "user_a")
    assert detail.trigger.last_result_summary == {}
    assert detail.trigger.last_error["error_code"] == "FIRST_LEVEL_EXECUTION_FAILED"


@pytest.mark.asyncio
async def test_manual_fire_reports_partial_downstream_result(tmp_path):
    fake = PartialPersonalSpace()
    service = _service(tmp_path, fake)
    trigger = _create_one_shot(service, "2026-04-25T00:00:00Z")

    result = await service.fire_task_trigger(
        trigger.trigger_id,
        "user_a",
        now=datetime(2026, 4, 25, 0, 0, tzinfo=timezone.utc),
    )

    assert result.status == TaskTriggerRunStatus.PARTIAL
    assert result.run_id == "run_partial_trigger"
    assert result.failed_step["status"] == "failed"
    assert result.provider == "open_meteo"
    assert result.error["error_code"] == "DOWNSTREAM_STEP_FAILED"


@pytest.mark.asyncio
async def test_manual_fire_reports_empty_provider_result_as_failure(tmp_path):
    fake = EmptyProviderPersonalSpace()
    service = _service(tmp_path, fake)
    trigger = _create_one_shot(service, "2026-04-25T00:00:00Z")

    result = await service.fire_task_trigger(
        trigger.trigger_id,
        "user_a",
        now=datetime(2026, 4, 25, 0, 0, tzinfo=timezone.utc),
    )

    assert result.status == TaskTriggerRunStatus.FAILED
    assert result.error["error_code"] == "PROVIDER_EMPTY_RESULT"
    assert result.provider == "open_meteo"


@pytest.mark.asyncio
async def test_manual_fire_rejects_missing_trigger_inputs(tmp_path):
    fake = FakePersonalSpace()
    service = _service(tmp_path, fake)
    created = service.create_task_trigger(
        {
            "user_id": "user_a",
            "asset_id": "psa_weather",
            "trigger_type": "daily",
            "schedule": {"time_of_day": "08:00"},
            "timezone": "Asia/Shanghai",
            "input_values": {},
        }
    )
    assert isinstance(created, TaskTriggerResult)

    result = await service.fire_task_trigger(
        created.trigger.trigger_id,
        "user_a",
        now=datetime(2026, 4, 25, 0, 0, tzinfo=timezone.utc),
    )

    assert result.status == TaskTriggerRunStatus.FAILED
    assert result.error["error_code"] == "TRIGGER_INPUTS_MISSING"
    assert fake.execute_calls == []


@pytest.mark.asyncio
async def test_disabled_asset_at_fire_records_structured_error(tmp_path):
    fake = FakePersonalSpace()
    service = _service(tmp_path, fake)
    trigger = _create_one_shot(service, "2026-04-25T00:00:00Z")
    fake.assets["psa_weather"] = _asset(PersonalAssetStatus.DISABLED)

    result = await service.fire_task_trigger(
        trigger.trigger_id,
        "user_a",
        now=datetime(2026, 4, 25, 0, 0, tzinfo=timezone.utc),
    )

    assert result.status == TaskTriggerRunStatus.FAILED
    assert result.error["error_code"] == "PERSONAL_ASSET_DISABLED"
    detail = service.get_task_trigger(trigger.trigger_id, "user_a")
    assert detail.trigger.last_error["error_code"] == "PERSONAL_ASSET_DISABLED"
    assert fake.execute_calls == []


@pytest.mark.asyncio
async def test_runtime_trigger_tools_return_structured_output(tmp_path, monkeypatch):
    from modules.orchestration.runtime.tools import skill_registry
    from modules.orchestration.runtime.tools.skill_registry import (
        TaskTriggerControlTool,
        TaskTriggerCreateTool,
        TaskTriggerFireTool,
        TaskTriggerGetTool,
        TaskTriggerListTool,
        TaskTriggerRunDueTool,
    )

    trigger = _create_one_shot(_service(tmp_path / "tools"))

    monkeypatch.setattr(
        skill_registry,
        "create_task_trigger",
        lambda request: TaskTriggerResult(trigger=trigger),
    )
    monkeypatch.setattr(
        skill_registry,
        "list_task_triggers",
        lambda user_id: TaskTriggerListResult(items=[trigger]),
    )
    monkeypatch.setattr(
        skill_registry,
        "get_task_trigger",
        lambda trigger_id, user_id: TaskTriggerResult(trigger=trigger),
    )
    monkeypatch.setattr(
        skill_registry,
        "pause_task_trigger",
        lambda trigger_id, user_id: TaskTriggerResult(
            trigger=trigger.model_copy(update={"status": TaskTriggerStatus.PAUSED})
        ),
    )

    async def fake_run_due(request):
        return RunDueTaskTriggersResult(now=datetime(2026, 4, 25, tzinfo=timezone.utc))

    async def fake_fire(trigger_id, user_id):
        return TaskTriggerFireResult(
            trigger_id=trigger_id,
            status=TaskTriggerRunStatus.SUCCESS,
            run_id="run_tool",
        )

    monkeypatch.setattr(skill_registry, "run_due_task_triggers", fake_run_due)
    monkeypatch.setattr(skill_registry, "fire_task_trigger", fake_fire)

    created = await TaskTriggerCreateTool().execute(
        user_id="user_a",
        asset_id="psa_weather",
        trigger_type="one_shot",
        schedule={"run_at": "2026-04-25T00:00:00Z"},
    )
    listed = await TaskTriggerListTool().execute(user_id="user_a")
    detail = await TaskTriggerGetTool().execute(user_id="user_a", trigger_id="trg_tool")
    paused = await TaskTriggerControlTool().execute(
        user_id="user_a", trigger_id="trg_tool", action="pause"
    )
    due = await TaskTriggerRunDueTool().execute(user_id="user_a")
    fired = await TaskTriggerFireTool().execute(user_id="user_a", trigger_id="trg_tool")

    assert created.success is True
    assert listed.success is True
    assert detail.success is True
    assert paused.success is True
    assert due.success is True
    assert fired.success is True
