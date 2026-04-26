# Data Model: P2-11 LLM-Agent Dialog + Tool Argument Policy

## PolicyContext

Represents the bounded information passed to the policy layer.

- `policy_task`: `dialog_intent`, `tool_arguments`, `skill_inputs`, `provider_config`, or `command_placeholders`
- `user_text`: current user reply or request
- `original_user_input`: original request when continuing pending state
- `pending_state`: current pending state type and metadata
- `allowed_actions`: actions permitted for the current state
- `known_inputs`: already confirmed or inherited inputs
- `required_inputs`: fields or path groups required before execution
- `skill_context`: manifest, input schema, second-level definition, or candidate summary
- `tool_context`: tool name, tool schema, provider contract, or command placeholder summary
- `resolver_context`: resolver declarations and prior resolver evidence when available
- `risk_level`: `low`, `medium`, `high`

Validation rules:

- Context must be bounded and must not include secrets or unbounded logs.
- High-risk contexts must include allowed actions.

## DialogPolicyDecision

Represents the policy result for user intent.

- `decision`: normalized intent such as confirm, reject, modify, save, end_without_save, input_completion, remote_confirmation, dependency_confirmation, trigger_create, trigger_control, or clarification_continue
- `confidence`: 0.0 to 1.0
- `allowed_action`: action selected from current state allowed actions, or empty when blocked
- `reason`: bounded explanation
- `missing_inputs`: unresolved required information
- `next_mutation`: mutation that would occur if applied
- `risk`: mutation risk summary
- `source`: `llm_agent`, `deterministic_guardrail`, `fallback`, or `test_fake`
- `model_provider`: LLM provider/model when applicable
- `safety_blocks`: list of block reasons

State rules:

- Ambiguous/question replies do not advance mutation.
- Decisions outside `allowed_actions` are blocked.
- Remote/dependency/install/execute/save/trigger mutations require explicit state-appropriate confirmation.

## ToolArgumentPolicyDecision

Represents normalized executable inputs.

- `normalized_inputs`: mapped tool/Skill/provider arguments
- `field_sources`: per-field source evidence
- `missing_inputs`: unresolved required fields
- `schema_errors`: validation errors from schema or provider contracts
- `confidence`: 0.0 to 1.0
- `reason`: bounded mapping explanation
- `fallback_reason`: reason deterministic fallback was used
- `safety_blocks`: provider/tool/schema blocks
- `source`: `llm_agent`, `deterministic_guardrail`, `fallback`, or `test_fake`
- `model_provider`: LLM provider/model when applicable

Validation rules:

- Only fields accepted by the target schema or explicitly allowed provider config may be returned.
- Required fields may not be guessed; unresolved values stay in `missing_inputs`.
- Required fields, nested paths, arrays, enums, required groups, and oneOf/anyOf alternatives are derived from the active contract, not from a fixed business-field list.
- Provider-facing config must preserve original user intent and field source evidence.
- Resolver-backed provider config must include resolver evidence when coordinates or equivalent resolved fields are used.

## ProviderExecutionContract

Declares technical provider request/response mapping.

- `type`: execution protocol such as `http`
- `method`
- `url`
- `headers`, `params`, or `body`
- `timeout_seconds`
- `records.array_path`
- `records.fields`

Validation rules:

- The contract may describe provider protocol details but not business intent defaults.
- Runtime must not choose behavior by concrete provider name when a contract is present.

## ProviderOutputVerification

Declares output coverage checks.

- `coverage`: list of checks comparing input paths to record output paths
- `input.path` or `input.range`
- `record.paths`
- `status_on_missing`: `failed`, `partial`, `unsupported`, or `requires_clarification`

Validation rules:

- Returned records must cover contract-declared requested values before success.
- Expansion operations are declared by contract; the verifier does not infer business semantics from field names.

## FieldSource

Explains where each normalized field came from.

- `field`
- `value_summary`
- `source_type`: `user_text`, `original_request`, `pending_state`, `confirmed_input`, `default`, `schema`, `fallback`, or `test_fake`
- `source_text_excerpt`
- `confidence`

## SchemaError

Represents a contract validation problem.

- `field`
- `error_code`
- `message`
- `expected`
- `received_summary`
- `recoverable`

## SafetyBlock

Represents a non-advancing guardrail result.

- `code`: examples include `ambiguous_reply`, `disallowed_action`, `missing_required_input`, `invalid_json`, `low_confidence`, `schema_mismatch`, `provider_contract_violation`, `unsafe_mutation`, `unresolved_placeholder`, `mock_or_demo_output`, `empty_provider_output`, `wrong_location_output`
- `message`
- `recoverable`
- `blocked_mutation`

## PolicyEvidence

Audit/report bundle attached to chat metadata, acquisition evidence, trigger evidence, or validation reports.

- `policy_source`
- `model_provider`
- `confidence`
- `normalized_inputs`
- `field_sources`
- `schema_errors`
- `fallback_reason`
- `safety_blocks`
- `allowed_action`
- `next_mutation`
- `risk`

## ResolverDeclaration

Declares a generic resolver required by a Skill/tool/provider contract.

- `type`: currently `geo_coordinates`
- `source_fields`: fields to inspect, such as `location`, `city`, `destination`, or `query`
- `target_fields`: fields to produce, such as `location`, `latitude`, `longitude`, and `timezone`
- `required`: whether missing/ambiguous output blocks execution
- `min_confidence`
- `timeout_seconds`
- `on_ambiguous`: `ask_user` or `fail_recoverable`

## ResolverEvidence

Records a resolver decision.

- `resolver_type`
- `source_field`
- `input_value`
- `canonical_name`
- `latitude`
- `longitude`
- `timezone`
- `confidence`
- `source`
- `alternatives`
- `field_sources`
- `error_code`
- `recoverable`

## ExecutionRecoveryPending

Stores continuation state after recoverable execution failures.

- `failure_type`
- `failure_evidence`
- `original_user_input`
- `confirmed_inputs`
- `candidate` or `skill_id`
- `recovery_options`: wait, retry, switch capability, remote search, degrade continue, cancel

## State Transitions

- `candidate_confirmation` -> confirm candidate, reject/cancel, modify/continue, or stay pending.
- `input_completion` -> collect inputs, ask for missing inputs, or reject/cancel.
- `parameter_confirmation` -> execute, modify inputs, reject/cancel, or stay pending.
- `remote_confirmation` / `dependency_confirmation` -> confirm, reject, or stay pending.
- `auto_compose_remote_confirmation` / `auto_compose_dependency_confirmation` -> confirm, reject, or stay pending with continuation.
- `post_execution_review` -> save, adjust, end without save, or stay pending.
- `trigger_clarification` -> collect trigger target/schedule/action or stay pending.
- `trigger_confirmation` -> create/control trigger, reject, or stay pending.
- `clarification` -> continue classification with original request plus new details or stay pending.
- `execution_recovery_choice` -> wait/retry/switch/remote-search/degrade/cancel, or stay pending when the reply is ambiguous.
