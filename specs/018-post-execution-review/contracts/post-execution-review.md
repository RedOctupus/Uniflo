# Contract: P2-6C Post-Execution Review

## Non-streaming `/api/chat`

### Execution completion response

When a confirmed second-level skill execution completes:

- `status`: `waiting_input`
- `requires_input`: `true`
- `metadata.pending_state`: `post_execution_review`
- `metadata.execution`: structured second-level execution result or failure
- `content`: natural-language result summary plus save/adjust/end prompt

### Save response

When the user explicitly saves:

- On success:
  - `status`: `success`
  - `metadata.personal_asset`: saved asset payload
  - pending state is cleared
- On failure:
  - `status`: `failed`
  - `metadata.save_failure`: personal-space failure payload
  - no asset is reported as saved

### End response

When the user explicitly declines saving or ends:

- `status`: `success`
- `metadata.pending_state`: `post_execution_review_cleared`
- pending state is cleared
- no personal-space save call is made

### Adjustment response

When the user requests adjustment:

- On successful adjusted candidate generation:
  - `status`: `waiting_input`
  - `requires_input`: `true`
  - `metadata.pending_state`: `candidate_confirmation`
  - pending state stores adjusted candidate payload
- On failure:
  - `status`: `failed`
  - `metadata.adjustment_failure`: structured failure payload
  - original skill is not overwritten

## Streaming `/api/chat`

Streaming uses the same handler and maps normal chat result dictionaries to SSE:

- `requires_input`: post-execution review or adjusted candidate confirmation
- `complete`: save success or end success
- `error`: save or adjustment failure

## Personal Space Contract

P2-6C must call:

```text
modules.personal_space.public_api.save_second_level_skill_asset
```

The save request must include:

- `user_id`
- `source_second_level_skill_id`
- `display_name`
- `description`
- `tags`
- `source_run_id`

The response is authoritative: P2-6C must not treat any `PersonalAssetFailure` as success.
