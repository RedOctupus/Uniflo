import json

from modules.data_ingest.skill_registry import LocalSkillLibrary, SkillFactory


def test_skill_factory_persists_bundle(tmp_path):
    library = LocalSkillLibrary(tmp_path)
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
