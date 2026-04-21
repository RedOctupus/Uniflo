import json

from modules.business_logic.services.planner import PlannerService
from modules.business_logic.services.planner_llm import (
    PlannerInput,
    PlannerLLMClient,
    build_planner_input,
    extract_plan_candidate,
)
from shared.schemas.run import PlannerFallbackReason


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


def test_build_plan_falls_back_when_llm_config_is_missing():
    plan = PlannerService.build_plan(
        "run_fallback",
        "Create a backend-first MVP",
        llm_client=PlannerLLMClient(config_name="missing-config"),
    )

    assert plan.planner_mode.value == "rule_fallback"
    assert plan.planner_fallback_reason == PlannerFallbackReason.missing_config
    assert plan.summary.startswith("Plan for:")


def test_extract_plan_candidate_rejects_invalid_json():
    try:
        extract_plan_candidate("not-json")
    except Exception as exc:  # noqa: BLE001
        assert getattr(exc, "reason", None) == PlannerFallbackReason.invalid_json
    else:  # pragma: no cover
        raise AssertionError("invalid JSON should raise PlannerLLMError")
