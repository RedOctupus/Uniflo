# Data Model: P2-5 Second-level Skill Automatic Composition And Save

## SecondLevelAutoCompositionRequest

- `user_need`: natural-language requirement to turn into a reusable second-level skill.
- `user_id`: explicit personal-space user id.
- `validation_inputs`: inputs used for P2-3 execution validation.
- `auto_save`: whether to save after successful validation.
- `display_name`, `description`, `tags`: optional personal-space metadata overrides.
- `allow_local_search`, `allow_remote_search`, `allow_create_fallback`: pass-through P2-2 acquisition policy.
- `remote_sources`, `remote_source_ref`: pass-through remote acquisition controls.
- `max_first_level_skills`: bounded planner limit.
- `source_run_id`: optional provenance reference.

Validation:

- `user_need` and `user_id` are required.
- `max_first_level_skills` is bounded to a small positive value.
- Missing `validation_inputs` is allowed by schema but may fail P2-3 input validation.

## SecondLevelCompositionPlan

- `name`, `description`, `user_goal`, `intent`: second-level metadata.
- `rationale`: bounded explanation of decomposition.
- `first_level_needs`: ordered acquisition needs.
- `input_contract`, `output_contract`: P2-3-compatible contracts.
- `execution_policy`: P2-3-compatible policy.

Validation:

- At least one first-level need is required.
- First-level need count cannot exceed request limit.
- The execution policy count must match first-level need count.

## FirstLevelCompositionNeed

- `query`: natural-language first-level acquisition query.
- `platform`, `category`: optional bounded hints.
- `reason`: why this first-level capability is needed.
- `verification_inputs`: optional per-need verification inputs for acquisition.

## SecondLevelCompositionExplanationStep

- `stage`: stable stage enum such as `planning`, `first_level_acquisition`, `assembly`, `execution_validation`, `save`.
- `status`: `completed`, `pending`, or `failed`.
- `reason`: human-readable bounded reason.
- `metadata`: safe bounded context.

## SecondLevelSaveDecision

- `status`: `saved`, `not_requested`, `failed`, or `skipped_due_to_validation_failure`.
- `should_save`: boolean derived from request and validation outcome.
- `asset_id`: present only when personal-space save succeeds.
- `reason`: bounded explanation.

## SecondLevelAutoCompositionResult

- `status`: `completed`, `validated_not_saved`, or `save_failed`.
- `plan`: validated composition plan.
- `acquisition_results`: P2-2 acquisition results.
- `definition`: P2-3 second-level definition.
- `validation`: P2-3 execution result.
- `save_decision`: save status/result.
- `personal_asset`: saved asset when available.
- `explanation`: full explanation chain.

## SecondLevelAutoCompositionFailure

- `status`: `failed`.
- `stage`: stable failure stage.
- `error_code`, `message`, `details`, `recoverable`.
- `plan`, `acquisition_results`, `definition`, `validation`, `save_decision`: optional partial evidence.
- `explanation`: full safe explanation chain up to failure.
