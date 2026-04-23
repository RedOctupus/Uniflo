def test_skill_runtime_tools_imports_without_cycle():
    from modules.orchestration.skill_runtime.tools import SkillEngineExecuteTool

    assert SkillEngineExecuteTool is not None


def test_apps_api_main_imports_without_cycle():
    from apps.api.main import main

    assert callable(main)
