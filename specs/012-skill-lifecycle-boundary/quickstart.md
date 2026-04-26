# Quickstart: P2-4A Skill Lifecycle Module Boundary Refactor

## Automated Checks

```bash
.venv/bin/pytest tests/skill_library/test_creation_framework.py tests/skill_library/test_skill_acquisition.py tests/skill_library/test_skill_sources.py tests/skill_library/test_second_level_skill.py -q
.venv/bin/pytest tests/data_ingest/test_service.py tests/service/test_data_ingest_fetch_tool.py tests/service/test_api_startup_import.py -q
.venv/bin/python -c "import modules.skill_lifecycle.public_api; import modules.data_ingest; import modules.orchestration.runtime.tools.skill_registry; import apps.api.main"
```

## Real-Environment Checks

1. Load `.env`.
2. Attempt a real LLM-backed P2-2 natural-language acquisition decision.
3. Attempt real SkillsMP remote search/install using configured `SKILLSMP_API_KEY`, `SKILLSMP_API_BASE`, and `SKILLSMP_AUTH_SCHEME`.
4. Verify a controlled P2-1 creation sample still creates and executes.
5. Verify P2-2 local hit, remote confirmation/install, and creation fallback paths.
6. Verify P2-3 assembly and execution of a second-level skill from first-level refs.

If a real step fails because of credentials, network, provider behavior, or sandbox restrictions, record the stage and exact blocker.
