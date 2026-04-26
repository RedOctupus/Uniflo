# Contract: Personal Space Public API

Recommended import:

```python
from modules.personal_space.public_api import (
    delete_second_level_skill_asset,
    disable_second_level_skill_asset,
    execute_second_level_skill_asset,
    get_second_level_skill_asset,
    list_second_level_skill_assets,
    save_second_level_skill_asset,
    update_second_level_skill_asset,
)
```

## Functions

- `save_second_level_skill_asset(request)`: validate and save a referenced P2-3 second-level skill as a user-owned personal asset.
- `list_second_level_skill_assets(user_id)`: list active/disabled personal second-level skill assets for a user.
- `get_second_level_skill_asset(asset_id, user_id)`: load one personal asset detail for the owner.
- `update_second_level_skill_asset(asset_id, user_id, request)`: update display metadata and tags.
- `disable_second_level_skill_asset(asset_id, user_id)`: mark an asset disabled.
- `delete_second_level_skill_asset(asset_id, user_id)`: delete or tombstone an asset so it is unavailable for future detail/execution.
- `execute_second_level_skill_asset(request)`: execute the referenced second-level skill for an active personal asset.

## Runtime/API Adapter

A minimal orchestration adapter may expose equivalent operations through HTTP routes or runtime tools. The adapter must call `modules.personal_space.public_api`; it must not own persistence or validation rules.

## Compatibility

Existing `/assets/second_level_skill` routes are legacy compatibility for earlier run/template-era prototypes. New P2-4 personal-space code should use the personal-space public API and any new personal-space routes/tools.

## Non-Goals

- Market publish/search/install.
- Scheduler or background job execution.
- Full second-level retrieval/acquisition.
- Direct first-level skill execution from personal space.
- New `data_ingest` skill lifecycle or personal-space logic.
