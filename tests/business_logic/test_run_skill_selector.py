from modules.business_logic.services.run_skill_selector import RunSkillSelectorService
from shared.schemas.run import (
    PlanStep,
    SharedContext,
    SkillSelectionFailureCategory,
)
from shared.schemas.skill_manifest import (
    SkillCapabilityManifest,
    SkillManifest,
    SkillStatus,
)


def _manifest(
    *,
    skill_id: str,
    platform: str,
    category: str,
    status: SkillStatus = SkillStatus.ACTIVE,
    workflow_compatible: bool = True,
    description: str = "",
    capabilities: SkillCapabilityManifest | None = None,
    source_type: str = "local_factory",
) -> SkillManifest:
    return SkillManifest(
        skill_id=skill_id,
        name=skill_id.split("/")[-1],
        platform=platform,
        category=category,
        created_at="2026-04-22T00:00:00Z",
        updated_at="2026-04-22T00:00:00Z",
        status=status,
        workflow_compatible=workflow_compatible,
        description=description,
        capabilities=capabilities,
        source_type=source_type,
        source_ref=skill_id,
        installed_by="test",
    )


def test_build_selection_input_uses_minimum_bounded_sources():
    selection_input = RunSkillSelectorService.build_selection_input(
        run_goal="上海按摩店推荐",
        plan_summary="Find one local leisure option",
        plan_steps=[
            PlanStep(
                step_id="step_1",
                title="Review local leisure intent",
                description="Keep the request bounded\nand safe.",
                expected_output="One executable local skill",
            )
        ],
        shared_context=SharedContext(
            goal="上海按摩店推荐",
            confirmed_facts={"city": "上海"},
            used_skills=["skills/default/meituan-travel"],
            used_tools=["data_ingest_fetch"],
            data_ingest_sources=["local_registry"],
        ),
        normalized_semantics={
            "goal": "上海按摩店推荐",
            "domain": "local_life",
            "resource_needs": ["leisure"],
            "constraints": {"city": "上海"},
            "missing_info": [],
        },
    )

    assert selection_input.domain == "local_life"
    assert selection_input.resource_needs == ["leisure"]
    assert selection_input.plan_steps == [
        "Review local leisure intent Keep the request bounded and safe. One executable local skill"
    ]
    assert selection_input.shared_context_summary["confirmed_fact_keys"] == ["city"]
    assert selection_input.shared_context_summary["used_skills"] == [
        "skills/default/meituan-travel"
    ]


def test_select_skill_returns_single_clear_match_for_meituan_travel():
    outcome = RunSkillSelectorService.select_for_run(
        run_goal="上海按摩店推荐",
        plan_summary="Choose one local-life skill",
        plan_steps=["Resolve a single executable local skill"],
        shared_context=SharedContext(goal="上海按摩店推荐"),
        normalized_semantics={
            "goal": "上海按摩店推荐",
            "domain": "local_life",
            "resource_needs": ["leisure"],
            "constraints": {"city": "上海"},
            "missing_info": [],
        },
        manifests=[
            _manifest(
                skill_id="skills/default/meituan-travel",
                platform="meituan",
                category="food",
                source_type="local_default",
                capabilities=SkillCapabilityManifest(
                    domains=["local_life", "travel"],
                    resources=["food", "leisure", "product"],
                    intents=["search"],
                    executable_modes=["single_skill_run"],
                ),
            ),
            _manifest(
                skill_id="skills/user/weather_forecast_test-skill",
                platform="weather",
                category="forecast",
                capabilities=SkillCapabilityManifest(
                    domains=["weather"],
                    resources=["forecast"],
                    intents=["search"],
                    executable_modes=["single_skill_run"],
                ),
            ),
        ],
    )

    assert outcome.selected is True
    assert outcome.selected_skill_id == "skills/default/meituan-travel"
    assert outcome.failure_category is None
    assert outcome.candidate_summaries[0].skill_id == "skills/default/meituan-travel"


def test_select_skill_allows_one_meituan_skill_to_cover_multiple_local_life_needs():
    outcome = RunSkillSelectorService.select_for_run(
        run_goal="上海适合约会的餐厅团购",
        plan_summary="Use one executable Meituan skill for real local-life lookup",
        plan_steps=["Query restaurant deals with price, rating, and package details"],
        normalized_semantics={
            "goal": "上海适合约会的餐厅团购",
            "domain": "local_life",
            "resource_needs": ["food", "product"],
            "constraints": {"city": "上海"},
            "missing_info": [],
        },
        manifests=[
            _manifest(
                skill_id="skills/default/meituan-travel",
                platform="meituan",
                category="food",
                source_type="local_default",
                capabilities=SkillCapabilityManifest(
                    domains=["local_life"],
                    resources=["food", "product", "leisure"],
                    intents=["search"],
                    executable_modes=["single_skill_run"],
                ),
            ),
            _manifest(
                skill_id="skills/user/weather_forecast_test-skill",
                platform="weather",
                category="forecast",
                description="Weather only.",
            ),
        ],
    )

    assert outcome.selected is True
    assert outcome.selected_skill_id == "skills/default/meituan-travel"
    assert outcome.failure_category is None


def test_select_skill_returns_no_skill_match_when_no_candidate_scores():
    outcome = RunSkillSelectorService.select_for_run(
        run_goal="整理这份会议纪要并写成周报",
        plan_summary="Summarize an internal meeting note",
        plan_steps=["Draft a summary for the weekly update"],
        manifests=[
            _manifest(
                skill_id="skills/user/weather_forecast_test-skill",
                platform="weather",
                category="forecast",
            )
        ],
    )

    assert outcome.selected is False
    assert outcome.selected_skill_id is None
    assert outcome.failure_category == SkillSelectionFailureCategory.no_skill_match
    assert outcome.candidate_summaries == []


def test_select_skill_returns_ambiguous_for_tied_executable_candidates():
    outcome = RunSkillSelectorService.select_for_run(
        run_goal="上海好吃的餐厅团购",
        plan_summary="Pick one local food skill",
        plan_steps=["Find one executable local food skill"],
        normalized_semantics={
            "goal": "上海好吃的餐厅团购",
            "domain": "local_life",
            "resource_needs": ["food"],
            "constraints": {"city": "上海"},
            "missing_info": [],
        },
        manifests=[
            _manifest(
                skill_id="skills/default/meituan-travel",
                platform="meituan",
                category="food",
                source_type="local_default",
                capabilities=SkillCapabilityManifest(
                    domains=["local_life"],
                    resources=["food"],
                    intents=["search"],
                    executable_modes=["single_skill_run"],
                ),
            ),
            _manifest(
                skill_id="skills/user/local_food_backup",
                platform="other",
                category="food",
                capabilities=SkillCapabilityManifest(
                    domains=["local_life"],
                    resources=["food"],
                    intents=["search"],
                    executable_modes=["single_skill_run"],
                ),
            ),
        ],
    )

    assert outcome.selected is True
    assert outcome.selected_skill_id == "skills/default/meituan-travel"
    assert outcome.failure_category is None


def test_select_skill_returns_unsupported_when_no_single_skill_covers_scope():
    outcome = RunSkillSelectorService.select_for_run(
        run_goal="帮我同时查上海天气和附近餐厅团购",
        plan_summary="Needs forecast and local dining together",
        plan_steps=["Select one skill if possible"],
        normalized_semantics={
            "goal": "帮我同时查上海天气和附近餐厅团购",
            "domain": "general",
            "resource_needs": ["food", "forecast"],
            "constraints": {"city": "上海"},
            "missing_info": [],
        },
        manifests=[
            _manifest(
                skill_id="skills/default/meituan-travel",
                platform="meituan",
                category="food",
                capabilities=SkillCapabilityManifest(
                    domains=["local_life"],
                    resources=["food"],
                    intents=["search"],
                    executable_modes=["single_skill_run"],
                ),
            ),
            _manifest(
                skill_id="skills/user/weather_forecast_test-skill",
                platform="weather",
                category="forecast",
                capabilities=SkillCapabilityManifest(
                    domains=["weather"],
                    resources=["forecast"],
                    intents=["search"],
                    executable_modes=["single_skill_run"],
                ),
            )
        ],
    )

    assert outcome.selected is False
    assert outcome.failure_category == (
        SkillSelectionFailureCategory.unsupported_for_execution
    )
    assert "covers the current run needs" in outcome.reason_summary


def test_select_skill_rejects_inactive_manifest_as_non_executable_match():
    outcome = RunSkillSelectorService.select_for_run(
        run_goal="上海按摩店推荐",
        plan_summary="Choose one local-life skill",
        plan_steps=["Resolve a single executable local skill"],
        normalized_semantics={
            "goal": "上海按摩店推荐",
            "domain": "local_life",
            "resource_needs": ["leisure"],
            "constraints": {"city": "上海"},
            "missing_info": [],
        },
        manifests=[
            _manifest(
                skill_id="skills/default/meituan-travel",
                platform="meituan",
                category="food",
                status=SkillStatus.DEPRECATED,
                capabilities=SkillCapabilityManifest(
                    domains=["local_life"],
                    resources=["food", "leisure"],
                    intents=["search"],
                    executable_modes=["single_skill_run"],
                ),
            )
        ],
    )

    assert outcome.selected is False
    assert outcome.failure_category == (
        SkillSelectionFailureCategory.unsupported_for_execution
    )
    assert outcome.candidate_summaries[0].executable is False


def test_select_skill_prefers_explicit_capabilities_over_fallback_for_equivalent_coverage():
    outcome = RunSkillSelectorService.select_for_run(
        run_goal="上海好吃的餐厅团购",
        plan_summary="Pick one local food skill",
        plan_steps=["Find one executable local food skill"],
        normalized_semantics={
            "goal": "上海好吃的餐厅团购",
            "domain": "local_life",
            "resource_needs": ["food"],
            "constraints": {"city": "上海"},
            "missing_info": [],
        },
        manifests=[
            _manifest(
                skill_id="skills/user/local_food_explicit",
                platform="generic",
                category="food",
                capabilities=SkillCapabilityManifest(
                    domains=["local_life"],
                    resources=["food"],
                    intents=["search"],
                    executable_modes=["single_skill_run"],
                ),
            ),
            _manifest(
                skill_id="skills/user/local_food_fallback",
                platform="generic",
                category="food",
                description="Local food search skill",
            ),
        ],
    )

    assert outcome.selected is True
    assert outcome.selected_skill_id == "skills/user/local_food_explicit"


def test_select_skill_does_not_reward_platform_name_without_matching_capabilities():
    outcome = RunSkillSelectorService.select_for_run(
        run_goal="上海好吃的餐厅团购",
        plan_summary="Pick one local food skill",
        plan_steps=["Find one executable local food skill"],
        normalized_semantics={
            "goal": "上海好吃的餐厅团购",
            "domain": "local_life",
            "resource_needs": ["food"],
            "constraints": {"city": "上海"},
            "missing_info": [],
        },
        manifests=[
            _manifest(
                skill_id="skills/user/generic_local_food",
                platform="generic",
                category="food",
                capabilities=SkillCapabilityManifest(
                    domains=["local_life"],
                    resources=["food"],
                    intents=["search"],
                    executable_modes=["single_skill_run"],
                ),
            ),
            _manifest(
                skill_id="skills/user/meituan_forecast",
                platform="meituan",
                category="forecast",
                capabilities=SkillCapabilityManifest(
                    domains=["weather"],
                    resources=["forecast"],
                    intents=["search"],
                    executable_modes=["single_skill_run"],
                ),
            ),
        ],
    )

    assert outcome.selected is True
    assert outcome.selected_skill_id == "skills/user/generic_local_food"


def test_select_skill_uses_fallback_for_legacy_manifest_without_capabilities():
    outcome = RunSkillSelectorService.select_for_run(
        run_goal="上海按摩店推荐",
        plan_summary="Choose one local-life skill",
        plan_steps=["Resolve a single executable local skill"],
        normalized_semantics={
            "goal": "上海按摩店推荐",
            "domain": "local_life",
            "resource_needs": ["leisure"],
            "constraints": {"city": "上海"},
            "missing_info": [],
        },
        manifests=[
            _manifest(
                skill_id="skills/user/legacy_local_skill",
                platform="legacy",
                category="food",
                description="Local leisure travel skill.",
            )
        ],
    )

    assert outcome.selected is True
    assert outcome.selected_skill_id == "skills/user/legacy_local_skill"
