import asyncio

from shared.utils.exceptions import ToolError

from modules.business_logic.tools.normalize import DataNormalizeTool
from modules.data_ingest.core import data_ingest_service
from modules.data_ingest.core.models import Category, Platform
from modules.skill_lifecycle.skill_registry import skill_library
from modules.orchestration.runtime.tools.data_ingest_fetch import DataIngestFetchTool
from modules.orchestration.runtime.tools.command_execute import CommandExecute
from modules.orchestration.runtime.tools.skill_registry import (
    SkillFactoryCreateTool,
    SkillRegistryListTool,
)
from modules.orchestration.runtime.tools.tool_collection import ToolCollection
from modules.orchestration.workflow import DataWorkflowRunner
from modules.orchestration.workflow.skill_resolution import SkillResolutionService


def _write_skill_bundle(root, skill_id: str, platform: str, category: str, adapter_name: str = "mock"):
    skill_dir = root / skill_id
    skill_dir.mkdir(parents=True, exist_ok=False)
    manifest = f"""{{
  "skill_id": "{skill_id}",
  "name": "{skill_id}",
  "platform": "{platform}",
  "category": "{category}",
  "version": "1.0.0",
  "created_at": "2026-03-30T00:00:00Z",
  "updated_at": "2026-03-30T00:00:00Z",
  "status": "active",
  "entrypoint": "skill.json",
  "output_schema": "DataResult@v1",
  "input_schema": {{
    "query": {{
      "type": "string",
      "description": "Search query"
    }}
  }},
  "workflow_compatible": true,
  "description": "{skill_id} test skill",
  "adapter_name": "{adapter_name}",
  "source_type": "github",
  "source_ref": "https://github.com/example/{skill_id}",
  "installed_at": "2026-03-30T00:00:00Z",
  "installed_by": "test",
  "skill_dir": "{skill_dir}"
}}"""
    skill_json = f"""{{
  "name": "{skill_id}",
  "description": "{skill_id} test skill",
  "steps": [
    {{
      "id": "collect_data",
      "tool": "data_ingest_fetch",
      "args": {{
        "platform": "{platform}",
        "category": "{category}",
        "query": "{{{{query}}}}",
        "ttl_seconds": 1800,
        "adapter_name": "{adapter_name}"
      }},
      "description": "Fetch data for tests."
    }}
  ],
  "parameters": {{
    "query": {{
      "type": "string",
      "description": "Search query"
    }}
  }}
}}"""
    skill_md = f"""---
name: "{skill_id}"
description: "{skill_id} test skill"
---

```json
{skill_json}
```
"""
    (skill_dir / "manifest.json").write_text(manifest, encoding="utf-8")
    (skill_dir / "skill.json").write_text(skill_json, encoding="utf-8")
    (skill_dir / "SKILL.md").write_text(skill_md, encoding="utf-8")
    (skill_dir / "adapter_config.json").write_text(
        f'{{\n  "adapter_name": "{adapter_name}"\n}}\n',
        encoding="utf-8",
    )


async def _run_workflow():
    original_root = skill_library.root
    skill_library.root = original_root.parent / f"{original_root.name}_test_local"
    if skill_library.root.exists():
        import shutil

        shutil.rmtree(skill_library.root)
    skill_library.root.mkdir(parents=True, exist_ok=True)
    _write_skill_bundle(skill_library.root, "ctrip_hotel_remote_ready", "ctrip", "hotel")
    _write_skill_bundle(
        skill_library.root,
        "xiaohongshu_content_remote_ready",
        "xiaohongshu",
        "content",
    )

    runner = DataWorkflowRunner(
        ToolCollection(
            DataIngestFetchTool(),
            DataNormalizeTool(),
            SkillFactoryCreateTool(),
            SkillRegistryListTool(),
            CommandExecute(),
        )
    )

    try:
        result = await runner.run("task_test_runner", "帮我做一个香港酒店和小红书攻略整理")

        assert result.task_id == "task_test_runner"
        assert result.state.collected_data
        assert result.state.final_result["total_records"] >= 1
        assert any(trace.step_id == "normalize_results" for trace in result.traces)
    finally:
        skill_library.root = original_root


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


async def _run_mock_capability_does_not_auto_create_local_skill(monkeypatch, tmp_path):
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

        runner = DataWorkflowRunner(
            ToolCollection(
                DataIngestFetchTool(),
                DataNormalizeTool(),
                SkillFactoryCreateTool(),
                SkillRegistryListTool(),
                CommandExecute(),
            )
        )
        result = await runner.run("task_mock_runner", "帮我做一个香港酒店和小红书攻略整理")

        assert not any(
            trace.step_id.startswith("create_local_skill_ctrip_hotel")
            or trace.step_id.startswith("create_local_skill_xiaohongshu_content")
            for trace in result.traces
        )
        assert result.state.final_result["total_records"] == 0
        assert skill_library.list_manifests() == []
    finally:
        skill_library.root = original_root


def test_mock_capability_does_not_auto_create_local_skill(monkeypatch, tmp_path):
    asyncio.run(_run_mock_capability_does_not_auto_create_local_skill(monkeypatch, tmp_path))
