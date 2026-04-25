import asyncio

from modules.orchestration.skill_runtime.engine import SkillExecutionEngine
from modules.skill_lifecycle.skill_registry.models import ParsedSkill, SkillStepSpec


class CapturingRegistry:
    def __init__(self):
        self.args = None

    async def invoke(self, logical_name, args):
        self.args = args
        return {"ok": True}


async def _run_engine_normalizes_step_args(monkeypatch):
    async def fake_normalize_tool_args_with_llm(**kwargs):
        args = dict(kwargs["args"])
        args["adapter_config"] = {"location": "Luzhou"}
        return args

    monkeypatch.setattr(
        "modules.orchestration.skill_runtime.engine.normalize_tool_args_with_llm",
        fake_normalize_tool_args_with_llm,
    )
    registry = CapturingRegistry()
    engine = SkillExecutionEngine(registry)
    parsed = ParsedSkill(
        name="Weather skill",
        description="Fetch weather for a user request",
        steps=[
            SkillStepSpec(
                id="fetch",
                tool="data_ingest_fetch",
                args={
                    "platform": "weather",
                    "category": "forecast",
                    "query": "{{query}}",
                    "adapter_name": "open_meteo",
                    "adapter_config": {},
                },
            )
        ],
    )

    report = await engine.run(parsed, inputs={"query": "查一下泸州明天天气"}, run_id="test_norm")

    assert report.success is True
    assert registry.args["adapter_config"]["location"] == "Luzhou"


def test_engine_normalizes_step_args(monkeypatch):
    asyncio.run(_run_engine_normalizes_step_args(monkeypatch))
