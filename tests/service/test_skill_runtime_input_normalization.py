import asyncio

from modules.orchestration.skill_runtime.engine import SkillExecutionEngine
from modules.skill_lifecycle.skill_registry.models import ParsedSkill, SkillStepSpec
from shared.schemas.llm_agent_policy import ToolArgumentPolicyDecision, PolicySource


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


async def _run_normalizer_applies_geo_resolver(monkeypatch):
    from modules.orchestration.skill_runtime.input_normalization import normalize_tool_args_with_policy

    async def fake_apply_resolvers(*, inputs, manifest=None, resolver_declarations=None):
        resolved = dict(inputs)
        resolved["adapter_config"] = {
            **(resolved.get("adapter_config") or {}),
            "location": "Tianjin",
            "latitude": 39.3434,
            "longitude": 117.3616,
            "timezone": "Asia/Shanghai",
        }
        return resolved, [
            {
                "resolver_type": "geo_coordinates",
                "canonical_name": "Tianjin",
                "latitude": 39.3434,
                "longitude": 117.3616,
                "timezone": "Asia/Shanghai",
                "confidence": 0.91,
                "source": "test_fake_geo",
            }
        ], []

    monkeypatch.setattr(
        "modules.orchestration.skill_runtime.input_normalization.apply_resolvers",
        fake_apply_resolvers,
    )

    normalized, evidence = await normalize_tool_args_with_policy(
        tool_name="data_ingest_fetch",
        args={
            "platform": "weather",
            "category": "forecast",
            "query": "查一下天津明天天气",
            "adapter_name": "open_meteo",
            "adapter_config": {},
            "resolvers": [
                {
                    "type": "geo_coordinates",
                    "source_fields": ["location", "query"],
                    "target_fields": ["latitude", "longitude", "timezone"],
                    "required": True,
                }
            ],
        },
        user_inputs={"query": "查一下天津明天天气"},
    )

    assert normalized["adapter_config"]["latitude"] == 39.3434
    assert normalized["adapter_config"]["longitude"] == 117.3616
    assert evidence["provider_config"]["location"] == "Tianjin"
    assert evidence["resolver_evidence"][0]["resolver_type"] == "geo_coordinates"


def test_normalizer_applies_geo_resolver(monkeypatch):
    asyncio.run(_run_normalizer_applies_geo_resolver(monkeypatch))


async def _run_normalizer_uses_arbitrary_contract_fields(monkeypatch):
    from modules.orchestration.skill_runtime.input_normalization import normalize_tool_args_with_policy

    seen = {}

    async def fake_normalize_arguments(context, fallback_inputs):
        seen["allowed_fields"] = context.tool_context["allowed_fields"]
        seen["schema_contract"] = context.tool_context["schema_contract"]
        return ToolArgumentPolicyDecision(
            normalized_inputs={
                "query": "prepare launch package",
                "briefing_spec": {
                    "audience_segments": ["press", "partners"],
                    "priority": "high",
                },
            },
            provider_config={
                "payload": {
                    "audiences": ["press", "partners"],
                    "priority": "high",
                }
            },
            confidence=0.91,
            source=PolicySource.LLM_AGENT,
        )

    monkeypatch.setattr(
        "modules.orchestration.skill_runtime.input_normalization.policy_service.normalize_arguments",
        fake_normalize_arguments,
    )

    normalized, evidence = await normalize_tool_args_with_policy(
        tool_name="data_ingest_fetch",
        args={
            "query": "帮我准备发布会资料",
            "adapter_config": {},
            "provider_config_schema": {
                "required": ["briefing_spec.audience_segments"],
                "fields": {
                    "briefing_spec": {
                        "type": "object",
                        "properties": {
                            "audience_segments": {"type": "array"},
                            "priority": {"type": "string", "enum": ["low", "high"]},
                        },
                    },
                    "payload": {"type": "object"},
                },
                "mappings": [
                    {
                        "target": "adapter_config.payload",
                        "sources": ["payload", "adapter_config.payload"],
                    }
                ],
            },
        },
        user_inputs={"query": "帮我准备发布会资料"},
    )

    assert "briefing_spec" in seen["allowed_fields"]
    assert seen["schema_contract"]["provider_config_schema"]["fields"]["briefing_spec"]["type"] == "object"
    assert normalized["briefing_spec"]["audience_segments"] == ["press", "partners"]
    assert normalized["adapter_config"]["payload"]["priority"] == "high"
    assert evidence["policy_source"] == "llm_agent"


def test_normalizer_uses_arbitrary_contract_fields(monkeypatch):
    asyncio.run(_run_normalizer_uses_arbitrary_contract_fields(monkeypatch))


async def _run_normalizer_accepts_required_alternative_group(monkeypatch):
    from modules.orchestration.skill_runtime.input_normalization import normalize_tool_args_with_policy

    async def fake_normalize_arguments(context, fallback_inputs):
        return ToolArgumentPolicyDecision(
            normalized_inputs={
                "query": "range request",
                "scope": {"start": "2026-05-02", "end": "2026-05-03"},
            },
            confidence=0.9,
            source=PolicySource.LLM_AGENT,
        )

    monkeypatch.setattr(
        "modules.orchestration.skill_runtime.input_normalization.policy_service.normalize_arguments",
        fake_normalize_arguments,
    )

    normalized, evidence = await normalize_tool_args_with_policy(
        tool_name="data_ingest_fetch",
        args={
            "query": "range request",
            "adapter_config": {},
            "provider_config_schema": {
                "required_one_of": [
                    ["single_value"],
                    ["scope.start", "scope.end"],
                ],
                "fields": {
                    "single_value": {"type": "string"},
                    "scope": {"type": "object"},
                },
            },
        },
        user_inputs={"query": "range request"},
    )

    assert normalized["scope"]["start"] == "2026-05-02"
    assert not evidence.get("safety_blocks")


def test_normalizer_accepts_required_alternative_group(monkeypatch):
    asyncio.run(_run_normalizer_accepts_required_alternative_group(monkeypatch))
