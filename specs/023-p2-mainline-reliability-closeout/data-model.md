# Data Model: P2-9 Mainline Reliability Closeout

## ProviderEvidence

- `provider`: Real provider/source name, such as `open_meteo`.
- `source`: Skill or adapter source.
- `is_mock_or_demo`: Whether output or source indicates mock/demo/placeholder.
- `record_count`: Number of usable data records.
- `errors`: Provider or step error summaries.
- `artifact_refs`: Produced artifact ids.
- `step_statuses`: Downstream step status summaries.

Validation:

- Real-mode success requires `is_mock_or_demo=false`, no provider error, and usable output for provider-backed tasks.
- Empty provider records are failed or partial, never success.

## PendingInteraction

- `state_type`: Current pending state.
- `original_user_input`: Initial user request.
- `route_result`: Last route decision.
- `candidate`: Candidate being confirmed.
- `collected_inputs`: Confirmed or partially collected inputs.
- `missing_inputs`: Inputs still required.
- `metadata`: Route, classifier, provider, and execution evidence.

Validation:

- Resumable states must be persisted in chat session metadata.
- Continuation must include original input and pending summary.

## TriggerRunEvidence

- `trigger_id`
- `status`: `success`, `failed`, `partial`, or `skipped`.
- `run_id`
- `artifact_refs`
- `result_summary`
- `error`
- `failed_step`
- `provider`
- `source`
- `downstream_statuses`
- `next_run_at`

Validation:

- Wrapper completion alone cannot set `success`.
- Nested failure, provider error, input mismatch, timeout, empty result, or partial step failure sets `failed` or `partial`.

## ConfirmedAssetInputs

- `default_inputs`
- `last_successful_inputs`
- explicit trigger override inputs

Validation:

- Merge order is default, last successful, explicit override.
- Control text is excluded from `query` unless provided as explicit `query:` or `query=`.
