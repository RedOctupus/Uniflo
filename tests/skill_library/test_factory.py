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
    assert json.loads((bundle.skill_path / "skill.json").read_text(encoding="utf-8"))["steps"][0]["tool"] == "data_ingest_fetch"
