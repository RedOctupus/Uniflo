# Data Model: P2-6D Natural-Language Provider And Renderer Closeout

## DialogIntentDecision

- `intent`: one of `confirm_candidate`, `confirm_execution`, `reject_or_cancel`, `save`, `end_without_save`, `adjustment_request`, `ask_question_or_ambiguous`, `provide_missing_input`.
- `confidence`: bounded `0..1`.
- `reason`: short diagnostic/user-safe reason.
- `source`: `llm`, `deterministic`, or `fallback`.
- `fallback_reason`: populated when LLM output is invalid, unavailable, or unsafe.
- `safe_to_advance`: true only for explicit state-appropriate high-risk transitions.

## ParameterExtractionDecision

- `values`: extracted required input values.
- `missing_inputs`: required inputs still missing after extraction.
- `confidence`: bounded `0..1`.
- `reason`: short extraction explanation.
- `source`: `llm`, `deterministic`, or `fallback`.
- `fallback_reason`: populated when LLM extraction fails.
- `ignored_reply_as_dialog_intent`: true when current reply is confirmation/cancel/save/adjustment text and should not become a parameter.

## CandidatePresentationSummary

- `name`: candidate display name.
- `match_reason`: concise reason the candidate matches the user request.
- `source`: personal space, local second-level definition, auto-composed, remote, local factory, mock/demo, or unknown.
- `provider`: real provider name such as `open_meteo`, `remote`, `personal_space`, `local_factory`, `mock`, or `unknown`.
- `required_inputs`: required input names.
- `expected_output`: concise output expectation.
- `risks`: visible warnings such as mock/demo, provider unavailable, remote install, dependency install, or unknown source.
- `is_mock_or_demo`: true when provider/source indicates mock or demo.

## RenderedExecutionResult

- `user_facing_answer`: concise response intended for chat users.
- `data_source_summary`: provider/source summary, including whether data is real provider or mock/demo.
- `limitations`: known limitations or failures.
- `artifact_refs`: artifact/report/run references from execution evidence.
- `renderer_source`: `llm`, `deterministic`, or `fallback`.
- `fallback_reason`: populated when LLM rendering fails.

## State Transitions

- `candidate_confirmation` + `confirm_candidate` -> parameter extraction.
- `candidate_confirmation` + `reject_or_cancel` -> clear pending.
- `input_completion` + `provide_missing_input` -> merge inputs and confirm parameters or ask again.
- `parameter_confirmation` + `confirm_execution` -> execute.
- `remote_confirmation` / `dependency_confirmation` + ambiguous/question -> remain pending.
- `post_execution_review` + `save` -> personal-space save.
- `post_execution_review` + `end_without_save` -> clear pending.
- `post_execution_review` + `adjustment_request` -> generate adjusted candidate and return to candidate confirmation.
