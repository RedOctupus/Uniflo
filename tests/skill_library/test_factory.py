import json

from modules.skill_lifecycle.skill_registry import LocalSkillLibrary, SkillFactory
from modules.skill_lifecycle.public_api import list_skill_manifests, load_skill_bundle
from shared.schemas.skill_manifest import SkillCapabilityManifest


def test_skill_factory_persists_bundle(tmp_path):
    library = LocalSkillLibrary(tmp_path / "user", default_root=tmp_path / "default")
    factory = SkillFactory(library)

    bundle = factory.create_skill(
        platform="taobao",
        category="product",
        description="淘宝商品采集测试 skill",
        name="Taobao Test Skill",
    )

    assert bundle.skill_path is not None
    assert (bundle.skill_path / "SKILL.md").exists()
    assert (bundle.skill_path / "skill.json").exists()
    assert (bundle.skill_path / "manifest.json").exists()

    manifests = library.list_manifests()
    assert len(manifests) == 1
    assert manifests[0].skill_id == bundle.manifest.skill_id

    loaded = library.load_bundle(bundle.manifest.skill_id)
    assert loaded.manifest.output_schema == "DataResult@v1"
    assert loaded.manifest.capabilities is None


def test_skill_lifecycle_public_api_uses_registry_singleton():
    manifests = list_skill_manifests()

    assert isinstance(manifests, list)
    if manifests:
        bundle = load_skill_bundle(manifests[0].skill_id)
        assert bundle.manifest.skill_id == manifests[0].skill_id


def test_data_ingest_compatibility_forwards_to_skill_lifecycle():
    from modules.data_ingest import list_skill_manifests as compat_list_skill_manifests
    from modules.data_ingest.skill_registry import skill_library as compat_skill_library
    from modules.skill_lifecycle.skill_registry import skill_library

    assert compat_list_skill_manifests() == list_skill_manifests()
    assert compat_skill_library is skill_library


def test_skill_factory_can_build_controlled_bundle_without_persisting(tmp_path):
    library = LocalSkillLibrary(tmp_path / "user", default_root=tmp_path / "default")
    factory = SkillFactory(library)

    bundle = factory.build_skill_bundle(
        platform="weather",
        category="forecast",
        description="受控天气预报 skill",
        name="Controlled Weather Skill",
        capabilities=SkillCapabilityManifest(
            domains=["weather"],
            resources=["forecast"],
            intents=["search"],
            executable_modes=["single_skill_run"],
        ),
    )

    assert bundle.skill_path is not None
    assert not bundle.skill_path.exists()
    assert bundle.manifest.capabilities is not None
    assert bundle.manifest.capabilities.executable_modes == ["single_skill_run"]
    assert bundle.skill_definition["steps"][0]["tool"] == "data_ingest_fetch"


def test_library_can_import_skill_from_path(tmp_path):
    library = LocalSkillLibrary(tmp_path / "skills")
    remote_dir = tmp_path / "remote-weather-skill"
    remote_dir.mkdir()
    (remote_dir / "SKILL.md").write_text(
        """---
name: "Weather Forecast"
description: "Fetch weather data"
---

```json
{
  "name": "Weather Forecast",
  "description": "Fetch weather data",
  "steps": [
    {
      "id": "collect_weather",
      "tool": "data_ingest_fetch",
      "args": {
        "platform": "weather",
        "category": "forecast",
        "query": "{{query}}",
        "adapter_name": "open_meteo"
      }
    }
  ],
  "parameters": {
    "query": {
      "type": "string",
      "description": "Weather query"
    }
  }
}
```
""",
        encoding="utf-8",
    )

    manifest = library.import_skill_from_path(
        remote_dir,
        platform="weather",
        category="forecast",
        source_type="github",
        source_ref="https://github.com/example/weather-skill",
    )

    assert manifest.platform == "weather"
    assert manifest.category == "forecast"
    assert manifest.source_type == "github"
    assert manifest.source_ref == "https://github.com/example/weather-skill"
    assert (library.root / manifest.skill_id / "manifest.json").exists()
    loaded = library.load_bundle(manifest.skill_id)
    assert loaded.skill_definition["steps"][0]["tool"] == "data_ingest_fetch"


def test_library_scans_user_and_default_roots(tmp_path):
    user_root = tmp_path / "skills" / "user"
    default_root = tmp_path / "skills" / "default"
    library = LocalSkillLibrary(user_root, default_root=default_root)

    for root, skill_id, platform, category in (
        (user_root, "user_weather", "weather", "forecast"),
        (default_root, "default_weather", "weather", "forecast"),
    ):
        skill_dir = root / skill_id
        skill_dir.mkdir(parents=True)
        (skill_dir / "manifest.json").write_text(
            json.dumps(
                {
                    "skill_id": skill_id,
                    "name": skill_id,
                    "platform": platform,
                    "category": category,
                    "created_at": "2026-01-01T00:00:00Z",
                    "updated_at": "2026-01-01T00:00:00Z",
                    "status": "active",
                    "entrypoint": "skill.json",
                    "output_schema": "DataResult@v1",
                    "workflow_compatible": True,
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

    manifests = library.list_manifests()

    assert {manifest.skill_id for manifest in manifests} == {
        "user_weather",
        "default_weather",
    }
    assert all(manifest.capabilities is not None for manifest in manifests)


def test_library_parses_additive_capability_manifest_without_breaking_legacy_skill(tmp_path):
    library = LocalSkillLibrary(tmp_path / "skills", default_root=tmp_path / "default")
    skill_dir = library.root / "local_food"
    skill_dir.mkdir(parents=True)
    (skill_dir / "manifest.json").write_text(
        json.dumps(
            {
                "skill_id": "local_food",
                "name": "local_food",
                "platform": "meituan",
                "category": "food",
                "created_at": "2026-01-01T00:00:00Z",
                "updated_at": "2026-01-01T00:00:00Z",
                "status": "active",
                "workflow_compatible": True,
                "capabilities": {
                    "domains": ["local_life"],
                    "resources": ["food", "product"],
                    "intents": ["search"],
                    "executable_modes": ["single_skill_run"],
                },
            }
        ),
        encoding="utf-8",
    )
    legacy_dir = library.default_root / "legacy_weather"
    legacy_dir.mkdir(parents=True)
    (legacy_dir / "manifest.json").write_text(
        json.dumps(
            {
                "skill_id": "legacy_weather",
                "name": "legacy_weather",
                "platform": "weather",
                "category": "forecast",
                "created_at": "2026-01-01T00:00:00Z",
                "updated_at": "2026-01-01T00:00:00Z",
                "status": "active",
                "workflow_compatible": True,
            }
        ),
        encoding="utf-8",
    )

    manifests = {manifest.skill_id: manifest for manifest in library.list_manifests()}

    assert manifests["local_food"].capabilities is not None
    assert manifests["local_food"].capabilities.resources == ["food", "product"]
    assert manifests["legacy_weather"].capabilities is None
