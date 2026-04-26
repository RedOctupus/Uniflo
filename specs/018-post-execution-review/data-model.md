# Data Model: P2-6C Post-Execution Save Adjustment Loop

## PostExecutionReviewPendingState

Extends the existing natural-language pending state payload.

- `state_type`: `post_execution_review`
- `original_user_input`: original user need that led to candidate selection
- `candidate`: selected second-level route candidate payload
- `collected_inputs`: execution inputs confirmed by the user
- `metadata`: route metadata plus P2-6C execution review fields

Metadata fields:

- `second_level_skill_id`: executed second-level skill id
- `candidate_source`: personal-space, local definition, or auto-composed source
- `source_run_id`: run id supplied to execution
- `execution_run_id`: run id returned by execution when present
- `execution_status`: completed or failed
- `execution_summary`: bounded success output or structured failure summary
- `auto_composition`: auto-composed candidate metadata when present

## SaveDecision

Represents a user follow-up decision to save the executed reusable skill.

- Input: explicit save intent text
- Save target: `candidate.second_level_skill_id`
- User: `default_user`
- Output: personal-space asset result or structured failure

## EndDecision

Represents explicit no-save or end intent.

- Input: decline/end intent text
- Effect: clear pending state
- Output: short completion message and no asset creation

## AdjustmentRequest

Represents dissatisfaction or requested change after execution.

- `adjustment_note`: user-provided change request
- `original_user_input`: original need
- `candidate`: original second-level candidate payload
- `collected_inputs`: previous execution inputs
- `execution_summary`: previous success or failure summary

## AdjustedCandidate

Represents a new candidate generated from adjustment context.

- Created through existing P2-5 auto-composition with `auto_save=false`
- Stored as normal `candidate_confirmation` pending state
- Must be confirmed and executed through existing P2-6B flow before any later save decision
