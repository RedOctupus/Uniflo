import asyncio

from shared.utils.exceptions import ToolError

from modules.business_logic.tools.normalize import DataNormalizeTool
from modules.data_ingest.core import data_ingest_service
from modules.data_ingest.core.models import Category, Platform
from modules.data_ingest.skill_registry import skill_library
from modules.data_ingest.tools.data_ingest_fetch import DataIngestFetchTool
from modules.orchestration.runtime.tools.command_execute import CommandExecute
from modules.orchestration.runtime.tools.skill_registry import (
    SkillFactoryCreateTool,
    SkillRegistryListTool,
)
from modules.orchestration.runtime.tools.tool_collection import ToolCollection
from modules.orchestration.workflow import DataWorkflowRunner
from modules.orchestration.workflow.skill_resolution import SkillResolutionService


async def _run_workflow():
    runner = DataWorkflowRunner(
        ToolCollection(
            DataIngestFetchTool(),
            DataNormalizeTool(),
            SkillFactoryCreateTool(),
            SkillRegistryListTool(),
            CommandExecute(),
        )
    )

    result = await runner.run("task_test_runner", "帮我做一个香港酒店和小红书攻略整理")

    assert result.task_id == "task_test_runner"
    assert result.state.collected_data
    assert result.state.final_result["total_records"] >= 1
    assert any(trace.step_id == "normalize_results" for trace in result.traces)


def test_workflow_runner_collects_and_normalizes():
    asyncio.run(_run_workflow())


async def _run_weather_workflow_with_auto_skill(monkeypatch, tmp_path):
    original_root = skill_library.root
    skill_library.root = tmp_path / "skills"
    skill_library.root.mkdir(parents=True, exist_ok=True)

    try:
        resolver = SkillResolutionService()

        async def fail_remote_install(capability):
            raise ToolError("remote skill unavailable in test")

        monkeypatch.setattr(resolver, "_install_remote_skill", fail_remote_install)
        monkeypatch.setattr(
            "modules.orchestration.workflow.runner.SkillResolutionService",
            lambda: resolver,
        )

        weather_connector = data_ingest_service._connectors[
            (Platform.WEATHER, Category.FORECAST)
        ]

        async def fake_fetch_adapter(query, adapter_name, adapter_config):
            return (
                [
                    {
                        "id": "weather_forecast_shanghai_2026-03-30",
                        "source_url": "https://open-meteo.com/",
                        "title": "上海 2026-03-30 天气预报",
                        "location": "上海",
                        "tags": ["weather", "forecast"],
                        "extra": {
                            "date": "2026-03-30",
                            "temperature_max": 21,
                            "temperature_min": 13,
                            "provider": "open-meteo",
                        },
                    }
                ],
                [],
            )

        monkeypatch.setattr(weather_connector, "_fetch_adapter", fake_fetch_adapter)

        runner = DataWorkflowRunner(
            ToolCollection(
                DataIngestFetchTool(),
                DataNormalizeTool(),
                SkillFactoryCreateTool(),
                SkillRegistryListTool(),
                CommandExecute(),
            )
        )
        result = await runner.run("task_weather_runner", "帮我查询上海未来3天天气")

        assert any(
            trace.step_id.startswith("create_local_skill_weather_forecast")
            for trace in result.traces
        )
        assert any(
            trace.step_id.startswith("retry_workflow_weather_forecast")
            for trace in result.traces
        )
        assert result.state.final_result["total_records"] >= 1
        manifests = skill_library.list_manifests(
            platform="weather",
            category="forecast",
            workflow_compatible=True,
        )
        assert manifests
    finally:
        skill_library.root = original_root


def test_workflow_runner_auto_creates_missing_weather_skill(monkeypatch, tmp_path):
    asyncio.run(_run_weather_workflow_with_auto_skill(monkeypatch, tmp_path))
