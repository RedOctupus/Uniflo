# Data Model: P2-6B LLM-Assisted Routing And Execution Loop

## CapabilityContext

- `first_level_skills`: bounded summaries from local skill manifests.
- `second_level_definitions`: bounded summaries from local second-level definitions.
- `personal_space_assets`: bounded summaries from active personal-space second-level assets.
- `pending_state_summary`: bounded session state summary when the session is mid-flow.

## NaturalLanguageClassificationDecision

- `route_type`: one of `chat_only`, `first_level_route`, `second_level_route`, `clarification_required`.
- `confidence`: numeric confidence in the structured route.
- `reason`: user-safe explanation.
- `candidate_need_summary`: short description of the need to route or execute.
- `suggested_required_inputs`: likely required inputs.
- `whether_existing_second_level_may_match`: second-level reuse signal.
- `whether_first_level_is_enough`: first-level sufficiency signal.
- `classifier_source`: `llm`, `deterministic`, or `fallback`.
- `fallback_reason`: reason deterministic fallback was used.

## PendingInteractionState

- `state_type`: candidate confirmation, input completion, parameter confirmation, remote confirmation, dependency confirmation, or clarification.
- `original_user_input`: first prompt for this flow.
- `route_result`: latest route result summary.
- `candidate`: selected or pending candidate summary.
- `collected_inputs`: known execution inputs.
- `missing_inputs`: required inputs still needed.
- `acquisition_request`: first-level acquisition continuation details when pending.
- `metadata`: trace details for classification, confirmation, extraction, acquisition, and execution.

## ParameterExtractionResult

- `values`: extracted input values.
- `missing_inputs`: required inputs not yet present.
- `confidence`: extraction confidence.
- `reason`: user-safe explanation.
- `source`: `rule`, `llm`, or `fallback`.

## InteractionContinuationResult

- `content`: user-visible natural-language response.
- `status`: success, waiting_input, failed, or degraded.
- `metadata`: structured trace of route, pending state, confirmation, extraction, acquisition, or execution.

## State Transitions

`none -> classify -> chat_only`

`none -> classify -> first_level_route -> acquisition completed | remote confirmation pending | dependency confirmation pending | failed`

`none -> classify -> second_level_route -> candidate confirmation -> input completion -> parameter confirmation -> execution completed | failed`

`none -> classify -> clarification pending -> classify`
