import asyncio

from modules.business_logic.tools.normalize import DataNormalizeTool
from modules.data_ingest.tools.data_ingest_fetch import DataIngestFetchTool
from modules.orchestration.runtime.tools.command_execute import CommandExecute
from modules.orchestration.runtime.tools.skill_registry import (
    SkillFactoryCreateTool,
    SkillRegistryListTool,
)
from modules.orchestration.runtime.tools.tool_collection import ToolCollection
from modules.orchestration.workflow import DataWorkflowRunner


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
