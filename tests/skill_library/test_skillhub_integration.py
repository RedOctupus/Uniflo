import asyncio

import pytest

from modules.skill_lifecycle.skill_registry.sources.manager import skill_source_manager
from shared.schemas.skill_source import (
    EligibilityCheckSchema,
    InspectResultSchema,
    InstallResultSchema,
    SearchResultSchema,
    SkillSourceState,
    SkillSourceType,
)


@pytest.mark.asyncio
async def test_skillhub_real_integration():
    source = skill_source_manager.get_source(SkillSourceType.SKILLHUB)

    # 1. Search for a real skill slug
    query = "yahoo-finance"
    res = await source.search(query, limit=20)

    assert isinstance(res, SearchResultSchema)
    assert len(res.items) > 0, "Expected at least one result for query 'yahoo-finance'"

    # We will pick the first item or specifically "yahoo-finance" if it exists
    target_slug = "yahoo-finance"
    found = any(item.source_ref == target_slug for item in res.items)
    if not found:
        print("Available slugs:", [item.source_ref for item in res.items])
        target_slug = res.items[0].source_ref

    print(f"\n--- [1] Search successful. Found target slug: {target_slug} ---")

    # 2. Inspect the real skill
    inspect_res = await source.inspect(target_slug)
    assert isinstance(inspect_res, InspectResultSchema)
    assert inspect_res.state in [SkillSourceState.INSTALLABLE, SkillSourceState.BLOCKED]
    assert inspect_res.source_ref == target_slug
    assert inspect_res.name
    print(
        f"--- [2] Inspect successful. Skill name: {inspect_res.name}, State: {inspect_res.state} ---"
    )

    # 3. Install the real skill
    # Assuming the online environment permits downloading the zip
    install_res = await source.install(
        target_slug, platform="weather", category="forecast"
    )
    assert isinstance(install_res, InstallResultSchema)

    print(
        f"--- [3] Install result: state={install_res.state}, error={install_res.error} ---"
    )
    if install_res.state == SkillSourceState.BLOCKED:
        print(
            f"Skipping eligibility check because installation failed/was blocked: {install_res.error}"
        )
        return

    assert install_res.state == SkillSourceState.RUNNABLE
    assert install_res.installed_path

    # 4. Check eligibility
    elig_res = await source.check_eligibility(target_slug)
    assert isinstance(elig_res, EligibilityCheckSchema)

    print(
        f"--- [4] Eligibility check: state={elig_res.state}, is_runnable={elig_res.is_runnable}, errors={elig_res.errors} ---"
    )
    assert elig_res.state in [SkillSourceState.RUNNABLE, SkillSourceState.BLOCKED]
