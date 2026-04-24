# Skill Lifecycle Module

## Goal

Own the lifecycle of reusable skills: registry, local library, parsing, factory creation, governed creation, first-level acquisition, source/provider management, usability verification, and minimum second-level skill definition assembly/execution.

## Responsibilities

- Local skill registry and bundle loading
- Skill parser and factory
- P2-1 controlled skill creation
- P2-2 first-level acquisition across local and remote sources
- SkillsMP, SkillHub, GitHub, and local source integration
- Dependency/usability verification for installed skills
- P2-3 minimum second-level skill definition assembly, loading, and execution

## Not Responsibilities

- Data source connectors, adapters, and `DataResult` fetching
- Workflow/run ownership or automatic orchestration
- Personal-space saved asset instances; those belong to `modules/personal_space`
- Market implementation
- Scheduler implementation
- Full second-level retrieval/acquisition closure
- Memory, recommendation, or self-learning

## Public API

Use `modules.skill_lifecycle.public_api` for cross-module calls:

- `list_skill_manifests`
- `load_skill_bundle`
- `register_skill`
- `create_skill`
- `create_skill_with_framework`
- `acquire_first_level_skill`
- `assemble_second_level_skill`
- `load_second_level_skill`
- `execute_second_level_skill`

`modules.data_ingest` keeps compatibility forwarding for older callers, but new code should use this module.

## Validation

```bash
.venv/bin/pytest tests/skill_library/test_creation_framework.py tests/skill_library/test_skill_acquisition.py tests/skill_library/test_skill_sources.py tests/skill_library/test_second_level_skill.py -q
.venv/bin/python -c "import modules.skill_lifecycle.public_api; import modules.data_ingest; import modules.orchestration.runtime.tools.skill_registry; import apps.api.main"
```
