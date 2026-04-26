# Contract: Skill Lifecycle Public API

## Recommended Import

```python
from modules.skill_lifecycle import public_api
```

or direct named imports from:

```python
from modules.skill_lifecycle.public_api import (
    acquire_first_level_skill,
    assemble_second_level_skill,
    create_skill,
    create_skill_with_framework,
    execute_second_level_skill,
    list_skill_manifests,
    load_second_level_skill,
    load_skill_bundle,
    register_skill,
)
```

## Stable Operations

- `list_skill_manifests(**filters)`: list local skill manifests.
- `load_skill_bundle(skill_id)`: load a local executable skill bundle.
- `register_skill(bundle, **kwargs)`: register a skill bundle in the local library.
- `create_skill(**definition)`: create a local skill via the factory path.
- `create_skill_with_framework(request)`: run governed P2-1 controlled creation.
- `acquire_first_level_skill(request)`: run P2-2 first-level acquisition.
- `assemble_second_level_skill(request)`: run P2-3 second-level assembly.
- `load_second_level_skill(second_level_skill_id)`: load a persisted second-level definition.
- `execute_second_level_skill(request)`: execute a persisted second-level definition.

## Compatibility Contract

Existing imports through `modules.data_ingest` and necessary `modules.data_ingest.skill_registry` paths remain available and delegate to the new implementation.

## Non-Contract

- Personal space APIs are not introduced.
- Market APIs are not introduced.
- Scheduler APIs are not introduced.
- Full second-level retrieval APIs are not introduced.
