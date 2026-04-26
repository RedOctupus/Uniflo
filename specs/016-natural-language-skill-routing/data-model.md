# Data Model: P2-6A Natural-language Second-level Routing

## NaturalLanguageRouteRequest

- `user_input`: natural-language input.
- `user_id`: requesting user, defaultable by adapters to `default_user`.
- `candidate_limit`: maximum candidates returned.
- `min_candidate_score`: local hit threshold.
- `allow_auto_compose_fallback`: whether local miss may call P2-5.
- `auto_compose_validation_inputs`: optional validation inputs for P2-5 fallback.
- `source_run_id`: optional originating run id.

Validation:

- `user_input` and `user_id` are required.
- `candidate_limit` is bounded to a small local value.
- `min_candidate_score` is clamped to `0.0..1.0`.

## NaturalLanguageRouteResult

- `status`: `routed`, `confirmation_required`, `clarification_required`, `failed`.
- `route_type`: `chat_only`, `first_level_route`, `second_level_route`, `clarification_required`.
- `next_action`: structured next step, such as `chat_only`, `first_level_candidate`, `confirm_second_level_candidate`, or `clarify`.
- `classification_reason`: bounded explanation of the route decision.
- `first_level_query`: query text for later P2-2/first-level route when applicable.
- `candidates`: second-level candidate list.
- `clarification_questions`: bounded clarification prompts when needed.
- `fallback_result`: optional P2-5 result/failure payload.
- `explanation`: route trace steps.

## SecondLevelRouteCandidate

- `candidate_id`: stable local candidate id.
- `source`: `personal_space_asset`, `local_second_level_definition`, or `auto_composed`.
- `score`: deterministic match score.
- `match_reasons`: bounded reasons.
- `why_suitable`: user-facing suitability explanation.
- `required_inputs`: required input keys from second-level input contract.
- `capability_summary`: name, description, user goal, intent, tags, first-level refs.
- `input_output_summary`: input and output summaries.
- `second_level_skill_id`: referenced or created second-level skill id.
- `asset_id`: present for personal-space candidates.
- `definition`: optional bounded definition payload.
- `auto_composition`: optional bounded P2-5 payload.
- `confirmation`: pending gate.

## RouteConfirmationGate

- `status`: always `pending_confirmation` for second-level candidates in P2-6A.
- `reason`: why confirmation is required.
- `required_inputs`: known required input keys.
- `next_phase`: `P2-6B`.

## NaturalLanguageRouteFailure

- `stage`: validation, classification, personal-space search, local definition search, auto-composition fallback, or adapter.
- `error_code`: stable code.
- `message`: safe message.
- `details`: bounded diagnostics.
- `recoverable`: whether caller can retry.
- `explanation`: trace steps.
