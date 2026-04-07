import pytest

from modules.audit_trace.store import workflow_store
from modules.orchestration.api.api import (
    extract_dependencies_from_traces,
    install_market_item,
    list_market_items,
    publish_market_item,
    save_second_level_skill,
)
from modules.orchestration.api.asset_models import SaveSecondLevelSkillRequest
from modules.orchestration.api.market_models import InstallRequest, PublishRequest
from shared.schemas.run import RunState


class DummyTrace:
    def __init__(self, tool_or_skill_id):
        self.tool_or_skill_id = tool_or_skill_id


@pytest.mark.asyncio
async def test_p4_trace_extraction():
    # Verify Phase 4 real trace extraction heuristic
    traces = [
        DummyTrace("data_ingest_github"),
        DummyTrace("normalize_data"),
        DummyTrace("web_searchTool"),
        DummyTrace("tool_calculator"),
        DummyTrace("summarize_skill"),
    ]
    deps = extract_dependencies_from_traces(traces)
    assert set(deps["data_ingest_sources"]) == {"data_ingest_github", "normalize_data"}
    assert set(deps["used_tools"]) == {"web_searchTool", "tool_calculator"}
    assert set(deps["used_skills"]) == {"summarize_skill"}


@pytest.mark.asyncio
async def test_p4_api_market_loop():
    # 1. Create a fake completed run with some shared context
    from modules.orchestration.api.api import run_engine

    run = run_engine.create_run(entry_type="api_submit", goal="Phase 4 Test Goal")
    run.status = RunState.completed
    run.shared_context.used_skills = ["skill_A", "skill_B"]
    run.shared_context.data_ingest_sources = ["data_ingest_normalize"]
    run_engine.store.update_run(run)

    # 2. Save as second_level_skill
    req_save = SaveSecondLevelSkillRequest(
        run_id=run.run_id,
        name="Test Phase 4 App",
        description="A test app for P4",
        category="test",
        tags=["p4", "test"],
    )
    res_save = await save_second_level_skill(req_save)
    assert res_save.status == "success"
    asset_id = res_save.asset_id

    # 3. Publish to market
    req_pub = PublishRequest(
        asset_id=asset_id,
        item_type="second_level_skill",
        name="Test Market Item",
        description="Test market item description",
        category="test",
    )
    res_pub = await publish_market_item(req_pub)
    assert res_pub.status == "success"
    market_id = res_pub.asset_id

    # 4. List market items
    res_list = await list_market_items()
    assert any(item.market_id == market_id for item in res_list.items)

    # Before installing, delete the original asset to simulate another user installing
    # or the same user who deleted their local copy.
    user_id = "default_user"
    workflow_store.delete_second_level_skill_asset(asset_id, user_id)

    # 5. Install from market
    req_install = InstallRequest(market_id=market_id)
    res_install = await install_market_item(req_install)
    assert res_install.status == "success"

    # 6. Verify duplicate installation fails
    with pytest.raises(Exception) as exc:
        await install_market_item(req_install)
    assert "Already installed" in str(exc.value)

    # 7. Check asset details contain data ingest sources
    asset = workflow_store.get_second_level_skill_asset(res_install.asset_id, user_id)
    template = workflow_store.get_second_level_skill_template(
        asset.second_level_skill_id
    )
    assert template is not None
    assert "data_ingest_normalize" in template.dependency_summary.get(
        "data_ingest_sources", []
    )
