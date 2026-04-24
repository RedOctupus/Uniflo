# Quickstart: P2-4 Personal Space Minimum Assetization

## Automated Validation

```bash
.venv/bin/pytest tests/personal_space -q
.venv/bin/pytest tests/skill_library/test_creation_framework.py tests/skill_library/test_skill_acquisition.py tests/skill_library/test_skill_sources.py tests/skill_library/test_second_level_skill.py -q
.venv/bin/pytest tests/data_ingest/test_service.py tests/service/test_data_ingest_fetch_tool.py tests/service/test_api_startup_import.py -q
.venv/bin/python -c "import modules.personal_space.public_api; import modules.skill_lifecycle.public_api; import modules.data_ingest; import modules.orchestration.runtime.tools.skill_registry; import apps.api.main"
```

## Manual/Real-Scene Validation

1. Load configured provider credentials from the local environment.
2. Attempt P2-2 natural-language first-level skill acquisition or confirmation.
3. If provider/network/credential access fails, record the exact failing stage and continue with an existing local runnable first-level skill.
4. Assemble and execute a P2-3 second-level skill.
5. Save the resulting `second_level_skill_id` to personal space with a `user_id`.
6. List personal assets and fetch detail for the saved asset.
7. Execute the personal asset and confirm the result is returned by P2-3 second-level execution.
8. Disable the asset and confirm execution is blocked.

## Boundary Checks

- New code imports personal-space behavior from `modules.personal_space.public_api`.
- Personal-space save validates through `modules.skill_lifecycle.public_api.load_second_level_skill`.
- Personal-space execute delegates through `modules.skill_lifecycle.public_api.execute_second_level_skill`.
- `modules.data_ingest` remains data-source focused.
- `modules.audit_trace` remains execution evidence focused.
