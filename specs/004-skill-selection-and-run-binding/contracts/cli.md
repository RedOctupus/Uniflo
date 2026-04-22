# CLI Contract: Skill Selection and Run Binding

## Compatibility Requirement

The existing `run-plan` CLI command family remains the validation surface:

- `run-plan create`
- `run-plan action`
- `run-plan status`
- `run-plan plan`
- `run-plan events`

No new mandatory CLI subcommand is required for this slice.

## `run-plan create`

**Output shape**: unchanged.

```json
{
  "ok": true,
  "run_id": "run_...",
  "plan_id": "plan_...",
  "plan_version": 1,
  "run_state": "awaiting_confirmation",
  "run_stage": "confirm"
}
```

The command may now produce a run that already has a bound `second_level_skill_id` internally, but the create envelope stays unchanged.

## `run-plan action --action approve`

**Output shape**: unchanged.

Approval consumes the run's latest binding state; it does not accept new selector-policy flags.

## `run-plan status`

**Output shape**: unchanged.

The run may remain in `awaiting_confirmation/confirm` after creation with a pre-bound skill, or later reflect `003` bridge results after approval.

## `run-plan events`

**Output shape**: unchanged ordered event array.

The CLI consumer must tolerate additive selector event types such as:

- `skill.selection_succeeded`
- `skill.selection_failed`
- `run.skill_bound`
- `run.skill_binding_cleared`

## Error Handling

The CLI continues to return non-zero exit codes with JSON error envelopes for:

- unknown run ids
- stale plan versions
- illegal plan actions
- missing plans

Selector failure before approval is not a CLI transport error. It is represented through compatible run state, plan state, and ordered event visibility.
