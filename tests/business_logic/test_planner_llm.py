import json

import pytest

from modules.business_logic.services.planner import PlannerService
from modules.business_logic.services import planner_llm
from modules.business_logic.services.planner_llm import (
    PlannerInput,
    PlannerLLMClient,
    PlannerLLMError,
    build_planner_input,
    extract_plan_candidate,
    summarize_plan_for_replan,
)
from shared.config.backend_config import LLMSettings
from shared.schemas.run import Plan, PlanStatus, PlanStep, PlannerFallbackReason


class _FakeLLM:
    def __init__(self, _: str):
        self.called = True

    async def ask(self, messages, system_msgs=None, stream=False, temperature=None):
        assert stream is False
        assert temperature == 0
        assert messages
        assert system_msgs
        return json.dumps(
            {
                "summary": "Plan a Shanghai family itinerary with museums and food.",
                "steps": [
                    {
                        "title": "Review trip constraints",
                        "description": "Confirm destination, family needs, and pacing.",
                        "depends_on": [],
                        "assigned_role": "planner",
                        "expected_output": "Trip assumptions confirmed",
                    },
                    {
                        "title": "Outline daily structure",
                        "description": "Group activities and meals into a three-day structure.",
                        "depends_on": ["1"],
                        "assigned_role": "planner",
                        "expected_output": "A day-by-day itinerary draft",
                    },
                ],
                "risks": ["Travel dates are still implicit."],
            }
        )


class _CapturingLLM:
    captured_messages = None
    captured_system_msgs = None

    def __init__(self, _: str):
        pass

    async def ask(self, messages, system_msgs=None, stream=False, temperature=None):
        _CapturingLLM.captured_messages = messages
        _CapturingLLM.captured_system_msgs = system_msgs
        return json.dumps(
            {
                "summary": "Captured replan payload.",
                "steps": [{"title": "Inspect payload", "depends_on": []}],
                "risks": [],
            }
        )


class _TimeoutLLM:
    def __init__(self, _: str):
        pass

    async def ask(self, messages, system_msgs=None, stream=False, temperature=None):
        raise TimeoutError("planner timed out")


class _HangingLLM:
    def __init__(self, _: str):
        pass

    async def ask(self, messages, system_msgs=None, stream=False, temperature=None):
        import asyncio

        await asyncio.sleep(0.2)
        return json.dumps(
            {
                "summary": "This should never be returned.",
                "steps": [{"title": "Impossible", "depends_on": []}],
                "risks": [],
            }
        )


class _ErrorLLM:
    def __init__(self, _: str):
        pass

    async def ask(self, messages, system_msgs=None, stream=False, temperature=None):
        raise RuntimeError("provider error")


class _InvalidJsonLLM:
    def __init__(self, _: str):
        pass

    async def ask(self, messages, system_msgs=None, stream=False, temperature=None):
        return "not-json"


class _InvalidPlanLLM:
    def __init__(self, _: str):
        pass

    async def ask(self, messages, system_msgs=None, stream=False, temperature=None):
        return json.dumps(
            {
                "summary": "Invalid dependency plan",
                "steps": [
                    {
                        "title": "Start with an impossible dependency",
                        "description": "This should fail validation.",
                        "depends_on": ["step_99"],
                    }
                ],
                "risks": [],
            }
        )


def test_planner_llm_adapter_returns_raw_json_text():
    planner_input = PlannerInput(
        task="Plan a three-day Shanghai family trip",
        normalized_goal="Plan a three-day Shanghai family trip",
        domain="travel",
        resource_needs=["content", "food"],
        constraints={"to_city": "上海", "days": 3},
        missing_info=[],
        version=1,
    )
    client = PlannerLLMClient(llm_factory=_FakeLLM)

    text = client.generate_plan_text(planner_input)

    assert '"summary"' in text
    assert '"steps"' in text


def test_planner_llm_adapter_includes_bounded_replan_fields_in_model_payload():
    planner_input = PlannerInput(
        task="Plan a three-day Shanghai family trip",
        normalized_goal="Plan a three-day Shanghai family trip",
        domain="travel",
        resource_needs=["content"],
        constraints={"to_city": "上海", "days": 3},
        missing_info=[],
        mode="replan",
        version=2,
        replan_reason_summary="Reduce walking and add explicit booking checks.",
        previous_plan_id="plan_prev",
        previous_plan_version=1,
        previous_plan_summary="summary=Initial trip draft | steps=Review requirements; Draft itinerary",
    )
    client = PlannerLLMClient(llm_factory=_CapturingLLM)

    client.generate_plan_text(planner_input)

    assert _CapturingLLM.captured_messages is not None
    payload = json.loads(_CapturingLLM.captured_messages[0]["content"])
    assert payload["mode"] == "replan"
    assert payload["replan_reason_summary"] == (
        "Reduce walking and add explicit booking checks."
    )
    assert payload["previous_plan_id"] == "plan_prev"
    assert payload["previous_plan_version"] == 1
    assert payload["previous_plan_summary"].startswith("summary=Initial trip draft")
    assert _CapturingLLM.captured_system_msgs is not None
    system_prompt = _CapturingLLM.captured_system_msgs[0]["content"]
    assert "summary must be a string" in system_prompt
    assert "steps must be an array of objects" in system_prompt
    assert "risks must be an array of strings" in system_prompt
    assert "Do not return nested objects inside risks" in system_prompt
    assert '"risks":["Dates are still implicit."]' in system_prompt


def test_planner_client_prefers_deepseek_chat_when_default_is_reasoner(monkeypatch):
    original_default = planner_llm.config._config.llm.get("default")
    monkeypatch.delitem(planner_llm.config._config.llm, "planner", raising=False)
    monkeypatch.setitem(
        planner_llm.config._config.llm,
        "default",
        LLMSettings(
            model="deepseek-reasoner",
            base_url="https://api.deepseek.com",
            api_key="sk-test",
            max_tokens=8192,
            max_input_tokens=None,
            temperature=0.0,
            api_type="openai",
            api_version="",
        ),
    )

    client = PlannerLLMClient()
    resolved_name, resolved_settings = client._resolved_settings()

    assert resolved_name == "planner_default"
    assert resolved_settings is not None
    assert resolved_settings.model == "deepseek-chat"
    assert resolved_settings.base_url == "https://api.deepseek.com"


def test_build_planner_input_uses_normalized_task_semantics():
    semantics = PlannerService.plan("广州出发上海三日游")

    planner_input = build_planner_input(
        "广州出发上海三日游",
        semantics,
        version=1,
    )

    assert planner_input.task == "广州出发上海三日游"
    assert planner_input.domain == "travel"
    assert planner_input.constraints["from_city"] == "广州"
    assert planner_input.constraints["to_city"] == "上海"


def test_build_planner_input_bounds_replan_context():
    previous_plan = Plan(
        plan_id="plan_prev",
        run_id="run_prev",
        version=2,
        status=PlanStatus.awaiting_confirmation,
        summary="Previous replan summary " + ("detail " * 60),
        steps=[
            PlanStep(step_id="step_1", title="Collect requirements " + ("x" * 120)),
            PlanStep(step_id="step_2", title="Design API contract"),
        ],
    )
    semantics = PlannerService.plan("帮我规划一个三天上海亲子旅行，包含美食和博物馆")

    planner_input = build_planner_input(
        "帮我规划一个三天上海亲子旅行，包含美食和博物馆",
        semantics,
        version=3,
        mode="replan",
        replan_reason_summary="Add API validation and better museum pacing. " + ("detail " * 40),
        previous_plan_id=previous_plan.plan_id,
        previous_plan_version=previous_plan.version,
        previous_plan_summary=summarize_plan_for_replan(previous_plan),
    )

    assert planner_input.mode == "replan"
    assert planner_input.previous_plan_id == "plan_prev"
    assert planner_input.previous_plan_version == 2
    assert planner_input.replan_reason_summary is not None
    assert len(planner_input.replan_reason_summary) <= 240
    assert planner_input.previous_plan_summary is not None
    assert len(planner_input.previous_plan_summary) <= 400
    assert "Collect requirements" in planner_input.previous_plan_summary
    assert "step_id" not in planner_input.previous_plan_summary
    assert "{" not in planner_input.previous_plan_summary


def test_extract_candidate_and_build_plan_success():
    plan = PlannerService.build_plan(
        "run_test",
        "Plan a three-day Shanghai family trip with food and museums",
        llm_client=PlannerLLMClient(llm_factory=_FakeLLM),
    )

    assert plan.run_id == "run_test"
    assert plan.status.value == "awaiting_confirmation"
    assert plan.planner_mode.value == "llm"
    assert plan.steps[0].step_id == "step_1"
    assert plan.steps[1].depends_on == ["step_1"]
    assert "Shanghai" in plan.summary


def test_candidate_to_plan_accepts_dependencies_by_prior_step_title():
    candidate = extract_plan_candidate(
        json.dumps(
            {
                "summary": "A valid plan summary",
                "steps": [
                    {
                        "title": "确定搜索关键词和筛选条件",
                        "description": "先明确搜索条件",
                        "depends_on": [],
                    },
                    {
                        "title": "调用本地生活服务API搜索团购信息",
                        "description": "再调用服务获取结果",
                        "depends_on": ["确定搜索关键词和筛选条件"],
                    },
                ],
                "risks": ["API数据可能不完整或过时"],
            }
        )
    )

    plan = planner_llm.candidate_to_plan("run_test", 1, candidate)

    assert plan.steps[1].depends_on == ["step_1"]


def test_build_plan_uses_replan_mode_with_bounded_previous_plan_context():
    previous_plan = Plan(
        plan_id="plan_prev",
        run_id="run_test",
        version=1,
        status=PlanStatus.awaiting_confirmation,
        summary="Initial plan summary",
        steps=[
            PlanStep(step_id="step_1", title="Review requirements"),
            PlanStep(step_id="step_2", title="Draft itinerary"),
        ],
    )

    captured = {}

    def fake_generate_plan_text(self, planner_input):
        captured["planner_input"] = planner_input
        return json.dumps(
            {
                "summary": "Updated plan after replan request.",
                "steps": [
                    {"title": "Refine requirements", "depends_on": []},
                    {"title": "Update itinerary draft", "depends_on": ["1"]},
                ],
                "risks": [],
            }
        )

    original = PlannerLLMClient.generate_plan_text
    PlannerLLMClient.generate_plan_text = fake_generate_plan_text
    try:
        plan = PlannerService.build_plan(
            "run_test",
            "Plan a three-day Shanghai family trip with food and museums",
            version=2,
            mode="replan",
            replan_reason="Add museum pacing and API validation",
            previous_plan=previous_plan,
        )
    finally:
        PlannerLLMClient.generate_plan_text = original

    planner_input = captured["planner_input"]
    assert planner_input.mode == "replan"
    assert planner_input.previous_plan_id == "plan_prev"
    assert planner_input.previous_plan_version == 1
    assert planner_input.previous_plan_summary is not None
    assert "Initial plan summary" in planner_input.previous_plan_summary
    assert planner_input.replan_reason_summary == "Add museum pacing and API validation"
    assert plan.version == 2
    assert plan.planner_mode.value == "llm"


def test_build_plan_uses_longer_default_timeout_for_replan(monkeypatch):
    previous_plan = Plan(
        plan_id="plan_prev",
        run_id="run_test",
        version=1,
        status=PlanStatus.awaiting_confirmation,
        summary="Initial plan summary",
        steps=[PlanStep(step_id="step_1", title="Review requirements")],
    )
    captured = {}

    def fake_generate_plan_text(self, planner_input):
        captured["timeout"] = self.request_timeout_seconds
        captured["mode"] = planner_input.mode
        return json.dumps(
            {
                "summary": "Updated replan summary.",
                "steps": [{"title": "Refine requirements", "depends_on": []}],
                "risks": [],
            }
        )

    monkeypatch.setattr(PlannerLLMClient, "generate_plan_text", fake_generate_plan_text)

    plan = PlannerService.build_plan(
        "run_test",
        "Plan a three-day Shanghai family trip with food and museums",
        version=2,
        mode="replan",
        replan_reason="Add museum pacing and API validation",
        previous_plan=previous_plan,
    )

    assert captured["mode"] == "replan"
    assert captured["timeout"] == PlannerService.REPLAN_TIMEOUT_SECONDS
    assert plan.planner_mode.value == "llm"


def test_build_plan_falls_back_when_llm_config_is_missing():
    plan = PlannerService.build_plan(
        "run_fallback",
        "Create a backend-first MVP",
        llm_client=PlannerLLMClient(config_name="missing-config"),
    )

    assert plan.planner_mode.value == "rule_fallback"
    assert plan.planner_fallback_reason == PlannerFallbackReason.missing_config
    assert plan.summary.startswith("Plan for:")


def test_build_plan_falls_back_when_api_key_is_missing(monkeypatch):
    missing_key_config = LLMSettings(
        model="deepseek-chat",
        base_url="https://api.deepseek.com/v1",
        api_key="",
        max_tokens=4096,
        temperature=0.0,
        api_type="openai",
        api_version="",
    )
    monkeypatch.setitem(planner_llm.config._config.llm, "default", missing_key_config)

    plan = PlannerService.build_plan(
        "run_missing_key",
        "Plan a travel task safely",
        llm_client=PlannerLLMClient(),
    )

    assert plan.planner_mode.value == "rule_fallback"
    assert plan.planner_fallback_reason == PlannerFallbackReason.missing_api_key


def test_build_plan_falls_back_when_provider_config_is_incomplete(monkeypatch):
    incomplete_config = LLMSettings(
        model="",
        base_url="http://127.0.0.1:11434/v1",
        api_key="",
        max_tokens=4096,
        temperature=0.0,
        api_type="openai",
        api_version="",
    )
    monkeypatch.setitem(planner_llm.config._config.llm, "default", incomplete_config)

    plan = PlannerService.build_plan(
        "run_missing_provider",
        "Plan a backend task safely",
        llm_client=PlannerLLMClient(),
    )

    assert plan.planner_mode.value == "rule_fallback"
    assert plan.planner_fallback_reason == PlannerFallbackReason.missing_config


def test_build_plan_falls_back_on_invalid_json():
    plan = PlannerService.build_plan(
        "run_invalid_json",
        "Plan a backend task safely",
        llm_client=PlannerLLMClient(llm_factory=_InvalidJsonLLM),
    )

    assert plan.planner_mode.value == "rule_fallback"
    assert plan.planner_fallback_reason == PlannerFallbackReason.invalid_json


def test_build_plan_falls_back_on_invalid_plan_shape():
    plan = PlannerService.build_plan(
        "run_invalid_plan",
        "Plan a backend task safely",
        llm_client=PlannerLLMClient(llm_factory=_InvalidPlanLLM),
    )

    assert plan.planner_mode.value == "rule_fallback"
    assert plan.planner_fallback_reason == PlannerFallbackReason.invalid_plan


def test_build_plan_falls_back_on_timeout():
    plan = PlannerService.build_plan(
        "run_timeout",
        "Plan a backend task safely",
        llm_client=PlannerLLMClient(llm_factory=_TimeoutLLM),
    )

    assert plan.planner_mode.value == "rule_fallback"
    assert plan.planner_fallback_reason == PlannerFallbackReason.timeout


def test_build_plan_times_out_when_llm_call_hangs():
    plan = PlannerService.build_plan(
        "run_timeout_wait_for",
        "Plan a backend task safely",
        llm_client=PlannerLLMClient(
            llm_factory=_HangingLLM,
            request_timeout_seconds=0,
        ),
    )

    assert plan.planner_mode.value == "rule_fallback"
    assert plan.planner_fallback_reason == PlannerFallbackReason.timeout


def test_build_plan_falls_back_on_provider_error():
    plan = PlannerService.build_plan(
        "run_model_error",
        "Plan a backend task safely",
        llm_client=PlannerLLMClient(llm_factory=_ErrorLLM),
    )

    assert plan.planner_mode.value == "rule_fallback"
    assert plan.planner_fallback_reason == PlannerFallbackReason.model_error


def test_extract_plan_candidate_rejects_invalid_json():
    with pytest.raises(PlannerLLMError) as exc_info:
        extract_plan_candidate("not-json")
    assert exc_info.value.reason == PlannerFallbackReason.invalid_json


def test_extract_plan_candidate_accepts_string_risks_from_model_output():
    candidate = extract_plan_candidate(
        json.dumps(
            {
                "summary": "A valid plan summary",
                "steps": [{"title": "Step one", "depends_on": []}],
                "risks": "天气影响户外活动；博物馆需预约；注意孩子体力",
            }
        )
    )

    assert candidate.risks == [
        "天气影响户外活动",
        "博物馆需预约",
        "注意孩子体力",
    ]


def test_extract_plan_candidate_accepts_risk_objects_with_mitigation():
    candidate = extract_plan_candidate(
        json.dumps(
            {
                "summary": "A valid plan summary",
                "steps": [{"title": "Step one", "depends_on": []}],
                "risks": [
                    {
                        "risk": "信息可能过时",
                        "mitigation": "优先参考近期更新",
                    },
                    {
                        "risk": "团购库存变化较快",
                        "mitigation": "下单前再次确认",
                    },
                ],
            }
        )
    )

    assert candidate.risks == ["信息可能过时", "团购库存变化较快"]


def test_extract_plan_candidate_rejects_unknown_risk_object_shape():
    with pytest.raises(PlannerLLMError) as exc_info:
        extract_plan_candidate(
            json.dumps(
                {
                    "summary": "A valid plan summary",
                    "steps": [{"title": "Step one", "depends_on": []}],
                    "risks": [
                        {
                            "risk": "信息可能过时",
                            "severity": "high",
                        }
                    ],
                }
            )
        )

    assert exc_info.value.reason == PlannerFallbackReason.invalid_plan


def test_extract_plan_candidate_rejects_unsafe_chain_of_thought_payload():
    with pytest.raises(PlannerLLMError) as exc_info:
        extract_plan_candidate(
            json.dumps(
                {
                    "summary": "chain-of-thought: private reasoning",
                    "steps": [{"title": "Unsafe output", "depends_on": []}],
                    "risks": [],
                }
            )
        )

    assert exc_info.value.reason == PlannerFallbackReason.invalid_plan
