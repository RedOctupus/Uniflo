# Data Model: P2-7 Second-Level Trigger Execution

## TaskTrigger

- `trigger_id`: unique trigger id.
- `user_id`: user that owns the trigger.
- `asset_id`: personal-space second-level skill asset id.
- `trigger_type`: `one_shot`, `daily`, `weekly`, or future-compatible `condition`.
- `schedule`: schedule configuration for time-based triggers.
- `condition`: reserved future configuration; not executed in P2-7.
- `timezone`: IANA timezone string or `UTC`.
- `input_values`: default inputs passed to the personal-space asset execution.
- `status`: `active`, `paused`, `disabled`, or `failed`.
- `last_run_at`: last fire attempt time.
- `next_run_at`: next due time for active time-based triggers.
- `last_run_id`: second-level execution run id when available.
- `last_result_summary`: bounded structured result summary.
- `last_artifact_refs`: artifact references from the last execution.
- `last_error`: structured failure from the last blocked or failed execution.
- `created_at`: creation time.
- `updated_at`: last mutation time.

## TriggerSchedule

One-shot:

- `run_at`: absolute run time.

Daily:

- `time_of_day`: local HH:MM run time.

Weekly:

- `weekday`: integer 0-6, Monday to Sunday.
- `time_of_day`: local HH:MM run time.

## TriggerRunResult

- `trigger_id`
- `status`: `success`, `failed`, `skipped`
- `run_id`
- `result_summary`
- `artifact_refs`
- `error`
- `fired_at`
- `next_run_at`

## TriggerFailure

- `status`: `failed`
- `stage`
- `error_code`
- `message`
- `details`
- `recoverable`

## State Transitions

- `active -> paused`: pause.
- `paused -> active`: resume with recomputed next run if needed.
- `active|paused|failed -> disabled`: disable.
- `active one_shot -> disabled`: after a fire attempt.
- `active recurring -> active`: after a fire attempt with recomputed next run.
- `active -> failed`: only for unrecoverable trigger configuration or persistence failures; asset/execution failures remain stored in `last_error` while preserving configured lifecycle.
