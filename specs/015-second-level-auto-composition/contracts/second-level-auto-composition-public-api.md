# Public API Contract: Second-level Auto Composition

## Skill Lifecycle Public API

```python
async def auto_compose_second_level_skill(
    request: SecondLevelAutoCompositionRequest | dict[str, Any],
) -> SecondLevelAutoCompositionResult | SecondLevelAutoCompositionFailure:
    ...
```

## Runtime Tool

Tool name: `second_level_skill_auto_compose_create`

Required input:

- `user_need`: string
- `user_id`: string

Optional input:

- `validation_inputs`: object
- `auto_save`: boolean, default `true`
- `display_name`: string
- `description`: string
- `tags`: string array
- `allow_local_search`: boolean, default `true`
- `allow_remote_search`: boolean, default `true`
- `allow_create_fallback`: boolean, default `true`
- `remote_sources`: string array
- `remote_source_ref`: string
- `max_first_level_skills`: integer
- `source_run_id`: string

Output:

- Success returns `SecondLevelAutoCompositionResult` as JSON.
- Failure returns `SecondLevelAutoCompositionFailure` as JSON.

## HTTP Adapter

Endpoint: `POST /second-level-skills/auto-compose`

Request body: same fields as `SecondLevelAutoCompositionRequest`.

Response:

- `200` with success result for completed, validated-not-saved, or save-failed partial success.
- `400` with structured failure for contract/planning/acquisition/assembly/execution failures.

The route must delegate to `modules.skill_lifecycle.public_api.auto_compose_second_level_skill` and must not own composition policy.
