# Contract: Mainline Reliability

## Chat Route Contract

Every non-chat natural-language response includes:

- `metadata.pending_state` when more user input is required.
- `metadata.classification.classifier_source` where classification was used.
- `metadata.route_type` or route failure details.
- Structured failure data when no suitable capability exists.

Clarification continuation receives:

- combined user input preserving the original request and user supplement.
- `pending_state_summary` containing persisted pending state.

## Provider Success Contract

Provider-backed execution is successful only when:

- provider/source is real or explicitly debug/mock requested.
- output is not mock/demo/placeholder.
- provider errors are absent.
- required records or user-visible result content are present.

Failure returns:

- `status=failed` or waiting clarification.
- provider/source where known.
- error code and bounded error summary.

## Trigger Fire Contract

`TaskTriggerFireResult` supports:

- `status=success|failed|partial|skipped`
- `run_id`
- `artifact_refs`
- `result_summary`
- `error`
- `failed_step`
- `provider`
- `source`
- `downstream_statuses`

The service maps downstream evidence as follows:

- failed personal-space or second-level result -> `failed`
- first-level/provider error or timeout -> `failed`
- empty provider records for provider-backed task -> `failed`
- some steps succeeded and some failed/degraded -> `partial`
- all required downstream evidence present -> `success`

## Trigger Input Contract

Trigger creation uses:

1. asset `default_inputs`
2. asset `last_successful_inputs`
3. explicit user overrides

Explicit override means key-value syntax or supported natural parameter extraction for known keys. Schedule/control text does not replace `query`.
