import asyncio
import json
from unittest.mock import AsyncMock, patch

import pytest

from modules.skill_lifecycle.skill_registry.parser import parse_skill_markdown
from modules.skill_lifecycle.skill_registry.parser_utils import extract_cli_commands_from_skill_md
from modules.skill_lifecycle.skill_registry.registry import LocalSkillLibrary
from modules.skill_lifecycle.skill_registry.sources.local import LocalSkillSource
from modules.skill_lifecycle.skill_registry.sources.manager import skill_source_manager
from modules.skill_lifecycle.skill_registry.sources.skillsmp import SkillsMPSource
from modules.orchestration.runtime.tools.base import ToolResult
from shared.schemas.skill_source import (
    EligibilityCheckSchema,
    InspectResultSchema,
    InstallResultSchema,
    SearchResultSchema,
    SkillSourceState,
    SkillSourceType,
)


def test_cli_command_extraction_skips_option_snippets():
    markdown = """
```bash
curl -s "https://example.com/data"
```

```bash
&forecast_days=3
&timezone=auto
```
"""

    assert extract_cli_commands_from_skill_md(markdown, max_commands=10) == [
        'curl -s "https://example.com/data"'
    ]


def test_skillsmp_child_ranking_requires_concrete_source_ref_child_match(tmp_path):
    wrong_dir = tmp_path / "weather-fetch"
    wrong_dir.mkdir()
    (wrong_dir / "SKILL.md").write_text(
        """---
name: weather-fetch
description: Fetch weather forecast from wttr.in.
---

```bash
curl -s "wttr.in/San+Diego?format=4"
```
""",
        encoding="utf-8",
    )
    right_dir = tmp_path / "weather_forecast"
    right_dir.mkdir()
    (right_dir / "SKILL.md").write_text(
        """---
name: weather-forecast
description: Get current weather and forecast for any location worldwide.
---

```bash
python forecast.py Shanghai
```
""",
        encoding="utf-8",
    )

    ranked = LocalSkillLibrary._rank_remote_skill_items(
        [
            {"name": "weather-fetch", "skillDir": str(wrong_dir)},
            {"name": "weather-forecast", "skillDir": str(right_dir)},
        ],
        source_ref="https://github.com/IBM/CodeEngine/tree/main/ai/langchain-skills-agent/src/skills/weather_forecast",
        candidate_name="weather-forecast",
        candidate_description="Get current weather and forecast for any location worldwide",
        need_terms=["weather", "forecast"],
    )

    assert [item["name"] for _, item in ranked] == ["weather-forecast"]


@pytest.mark.asyncio
async def test_local_skill_source_schemas():
    source = skill_source_manager.get_source(SkillSourceType.LOCAL)

    assert source.source_type == SkillSourceType.LOCAL

    res = await source.search("collect")
    assert isinstance(res, SearchResultSchema)

    # Check if there are local skills to test inspect, if not, create a mock or test a failure
    if len(res.items) > 0:
        ref = res.items[0].source_ref
        inspect_res = await source.inspect(ref)
        assert isinstance(inspect_res, InspectResultSchema)
        assert inspect_res.source_type == SkillSourceType.LOCAL

        install_res = await source.install(ref)
        assert isinstance(install_res, InstallResultSchema)
        assert install_res.state == SkillSourceState.RUNNABLE

        elig_res = await source.check_eligibility(ref)
        assert isinstance(elig_res, EligibilityCheckSchema)
        assert elig_res.state == SkillSourceState.RUNNABLE
        assert elig_res.is_runnable is True
    else:
        ref = "fake_ref"
        inspect_res = await source.inspect(ref)
        assert inspect_res.state == SkillSourceState.BLOCKED

        install_res = await source.install(ref)
        assert install_res.state == SkillSourceState.BLOCKED

        elig_res = await source.check_eligibility(ref)
        assert elig_res.state == SkillSourceState.BLOCKED


@pytest.mark.asyncio
async def test_local_skill_source_supports_injected_library(tmp_path):
    user_root = tmp_path / "skills" / "user"
    default_root = tmp_path / "skills" / "default"
    library = LocalSkillLibrary(user_root, default_root=default_root)
    source = LocalSkillSource(library)
    skill_dir = user_root / "controlled_weather"
    skill_dir.mkdir(parents=True)
    (skill_dir / "manifest.json").write_text(
        json.dumps(
            {
                "skill_id": "controlled_weather",
                "name": "controlled_weather",
                "platform": "weather",
                "category": "forecast",
                "created_at": "2026-01-01T00:00:00Z",
                "updated_at": "2026-01-01T00:00:00Z",
                "status": "active",
                "entrypoint": "skill.json",
                "output_schema": "DataResult@v1",
                "workflow_compatible": True,
                "description": "controlled sample",
                "capabilities": {
                    "domains": ["weather"],
                    "resources": ["forecast"],
                    "intents": ["search"],
                    "executable_modes": ["single_skill_run"],
                },
            }
        ),
        encoding="utf-8",
    )
    (skill_dir / "SKILL.md").write_text(
        "---\nname: controlled_weather\ndescription: controlled sample\n---\n",
        encoding="utf-8",
    )
    (skill_dir / "skill.json").write_text(
        json.dumps({"steps": [{"id": "collect", "tool": "data_ingest_fetch", "args": {}}]}),
        encoding="utf-8",
    )

    search_res = await source.search("controlled")
    assert any(item.source_ref == "controlled_weather" for item in search_res.items)

    elig_res = await source.check_eligibility("controlled_weather")
    assert elig_res.state == SkillSourceState.RUNNABLE
    assert elig_res.is_runnable is True


@pytest.mark.asyncio
async def test_github_skill_source_schemas():
    source = skill_source_manager.get_source(SkillSourceType.GITHUB)

    assert source.source_type == SkillSourceType.GITHUB

    res = await source.search("query")
    assert isinstance(res, SearchResultSchema)

    with patch(
        "modules.skill_lifecycle.providers.skillsmp_client.load_skill_md_from_github"
    ) as mock_load:
        mock_load.return_value = (
            "---\nname: Test\ndescription: Test Desc\n---\n```bash\necho hi\n```"
        )
        eligibility = await source.check_eligibility(
            "https://github.com/fake/repo/tree/main/path"
        )
        assert isinstance(eligibility, EligibilityCheckSchema)
        assert eligibility.state == SkillSourceState.INSTALLABLE
        assert eligibility.is_runnable is False

        inspect_res = await source.inspect(
            "https://github.com/fake/repo/tree/main/path"
        )
        assert isinstance(inspect_res, InspectResultSchema)
        assert inspect_res.state == SkillSourceState.INSTALLABLE
        assert inspect_res.name == "Test"


@pytest.mark.asyncio
async def test_skillsmp_skill_source_schemas():
    source = skill_source_manager.get_source(SkillSourceType.SKILLSMP)

    assert source.source_type == SkillSourceType.SKILLSMP

    with patch(
        "modules.skill_lifecycle.skill_registry.sources.skillsmp.skillsmp_request_json",
    ) as mock_search:
        mock_search.return_value = {
            "data": {
                "skills": [
                    {
                        "id": "1",
                        "name": "Fake Skill",
                        "description": "Desc",
                        "githubUrl": "https://github.com/fake/repo",
                    }
                ]
            },
            "meta": {"total": 1},
        }

        res = await source.search("fake")
        assert isinstance(res, SearchResultSchema)
        assert len(res.items) == 1
        assert res.items[0].name == "Fake Skill"
        assert res.items[0].source_ref == "https://github.com/fake/repo"

    eligibility = await source.check_eligibility("openclaw/openclaw")
    assert isinstance(eligibility, EligibilityCheckSchema)
    # NS-4 fix: is_runnable should be False for uninstalled SkillsMP skills
    assert eligibility.state == SkillSourceState.INSTALLABLE
    assert eligibility.is_runnable is False


@pytest.mark.asyncio
async def test_skillsmp_install_prefers_skill_named_by_source_ref(tmp_path):
    library = LocalSkillLibrary(
        tmp_path / "skills" / "user",
        default_root=tmp_path / "skills" / "default",
    )
    remote_root = tmp_path / "remote_package" / ".agents" / "skills"
    agent_browser = remote_root / "agent-browser"
    weather = remote_root / "weather"
    agent_browser.mkdir(parents=True)
    weather.mkdir(parents=True)
    (agent_browser / "SKILL.md").write_text(
        "---\nname: agent-browser\ndescription: browser helper\n---\n```bash\necho browser\n```",
        encoding="utf-8",
    )
    (weather / "SKILL.md").write_text(
        "---\nname: weather\ndescription: weather forecast\n---\n```bash\necho weather\n```",
        encoding="utf-8",
    )

    async def fake_install_skill_zip(source, cache_dir="", timeout=300.0, max_skills=30):
        return {
            "skills": [
                {"name": "agent-browser", "skillDir": str(agent_browser)},
                {"name": "weather", "skillDir": str(weather)},
            ]
        }

    with patch(
        "modules.skill_lifecycle.providers.skillsmp_client.install_skill_zip",
        side_effect=fake_install_skill_zip,
    ):
        manifest = await library.install_remote_skill(
            platform="weather",
            category="forecast",
            source_type="skillsmp",
            source_ref="https://github.com/yeheng/gasket/tree/main/workspace/skills/weather",
            installed_by="test",
        )

    assert manifest.skill_id == "weather_forecast_weather"
    assert manifest.name == "weather"
    bundle = library.load_bundle(manifest.skill_id)
    assert parse_skill_markdown(bundle.skill_markdown).name == "weather"


@pytest.mark.asyncio
async def test_skillsmp_install_rejects_unmatched_find_skills_child(tmp_path):
    library = LocalSkillLibrary(
        tmp_path / "skills" / "user",
        default_root=tmp_path / "skills" / "default",
    )
    remote_root = tmp_path / "remote_package" / ".agents" / "skills"
    find_skills = remote_root / "find-skills"
    find_skills.mkdir(parents=True)
    (find_skills / "SKILL.md").write_text(
        "---\n"
        "name: find-skills\n"
        "description: Helps users discover and install agent skills.\n"
        "---\n"
        "```bash\n"
        "npx skills find [query]\n"
        "```",
        encoding="utf-8",
    )

    async def fake_install_skill_zip(source, cache_dir="", timeout=300.0, max_skills=30):
        return {"skills": [{"name": "find-skills", "skillDir": str(find_skills)}]}

    with patch(
        "modules.skill_lifecycle.providers.skillsmp_client.install_skill_zip",
        side_effect=fake_install_skill_zip,
    ):
        with pytest.raises(Exception) as exc:
            await library.install_remote_skill(
                platform="weather",
                category="forecast",
                source_type="skillsmp",
                source_ref="https://github.com/anzx01/LocalClaw/tree/main/bundled_skills/weather.forecast",
                installed_by="test",
                candidate_name="weather-forecast",
                candidate_description="Weather forecast for locations.",
                need_terms=["weather forecast", "Shanghai", "forecast"],
            )

    assert "installed_skill_mismatch" in str(exc.value)


@pytest.mark.asyncio
async def test_skillsmp_source_install_uses_injected_target_library(tmp_path):
    library = LocalSkillLibrary(
        tmp_path / "skills" / "user",
        default_root=tmp_path / "skills" / "default",
    )
    remote_root = tmp_path / "remote_package" / ".agents" / "skills"
    weather = remote_root / "weather"
    weather.mkdir(parents=True)
    (weather / "SKILL.md").write_text(
        "---\nname: weather\ndescription: weather forecast\n---\n```bash\necho weather\n```",
        encoding="utf-8",
    )

    async def fake_install_skill_zip(source, cache_dir="", timeout=300.0, max_skills=30):
        return {"skills": [{"name": "weather", "skillDir": str(weather)}]}

    with patch(
        "modules.skill_lifecycle.providers.skillsmp_client.install_skill_zip",
        side_effect=fake_install_skill_zip,
    ):
        install = await SkillsMPSource().install(
            "https://github.com/yeheng/gasket/tree/main/workspace/skills/weather",
            platform="weather",
            category="forecast",
            target_library=library,
        )

    assert install.state == SkillSourceState.RUNNABLE
    manifest = library.get_manifest(install.skill_id)
    assert manifest.skill_id == "weather_forecast_weather"
    assert manifest.skill_dir.startswith(str(library.root))
    assert install.metadata["manifest_name"] == "weather"
    assert install.metadata["manifest_platform"] == "weather"


@pytest.mark.asyncio
async def test_skillhub_skill_source_schemas():
    source = skill_source_manager.get_source(SkillSourceType.SKILLHUB)

    assert source.source_type == SkillSourceType.SKILLHUB

    # Mock search
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        import httpx

        mock_resp = httpx.Response(
            200,
            json={
                "data": {
                    "skills": [
                        {
                            "slug": "test-slug",
                            "name": "Test Name",
                            "description": "Desc",
                        }
                    ],
                    "total": 1,
                }
            },
            request=httpx.Request("GET", "https://api.skillhub.tencent.com/api/skills"),
        )
        mock_get.return_value = mock_resp

        res = await source.search("query")
        assert isinstance(res, SearchResultSchema)
        assert len(res.items) == 1
        assert res.items[0].source_ref == "test-slug"
        assert res.items[0].name == "Test Name"
        assert "total" in res.meta

    # Mock inspect
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_resp = httpx.Response(
            200,
            json={
                "skill": {
                    "slug": "test-slug",
                    "displayName": "Test Name",
                    "summary": "Desc",
                    "tags": {"tag1": "1"},
                },
                "owner": {"displayName": "Test Owner"},
            },
            request=httpx.Request(
                "GET", "https://api.skillhub.tencent.com/api/v1/skills/test-slug"
            ),
        )
        mock_get.return_value = mock_resp

        inspect_res = await source.inspect("test-slug")
        assert isinstance(inspect_res, InspectResultSchema)
        assert inspect_res.state == SkillSourceState.INSTALLABLE
        assert inspect_res.name == "Test Name"
        assert inspect_res.publisher == "Test Owner"

    # Mock install
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_resp = httpx.Response(
            200,
            content=b"fake_zip_content",
            request=httpx.Request(
                "GET", "https://api.skillhub.tencent.com/api/v1/download?slug=test-slug"
            ),
        )
        mock_get.return_value = mock_resp
        with patch("shutil.unpack_archive") as mock_unpack, patch(
            "modules.skill_lifecycle.skill_registry.registry.skill_library.import_skill_from_path"
        ) as mock_import:

            def side_effect_unpack(filename, extract_dir):
                import os

                os.makedirs(extract_dir, exist_ok=True)

            mock_unpack.side_effect = side_effect_unpack

            class FakeManifest:
                skill_id = "fake_id"
                skill_dir = "/fake/dir"

            mock_import.return_value = FakeManifest()

            install_res = await source.install("test-slug")
            assert isinstance(install_res, InstallResultSchema)
            assert install_res.state == SkillSourceState.RUNNABLE
            assert install_res.skill_id == "fake_id"

    # Mock check_eligibility
    with patch(
        "modules.skill_lifecycle.skill_registry.registry.skill_library.list_manifests"
    ) as mock_list:

        class FakeManifest:
            source_type = SkillSourceType.SKILLHUB
            source_ref = "test-slug"
            skill_dir = "/fake/dir"

        mock_list.return_value = [FakeManifest()]

        with patch("pathlib.Path.exists") as mock_exists:
            mock_exists.return_value = True  # Pretend all exist

            elig_res = await source.check_eligibility("test-slug")
            assert isinstance(elig_res, EligibilityCheckSchema)
            assert elig_res.state == SkillSourceState.RUNNABLE
            assert elig_res.is_runnable is True
