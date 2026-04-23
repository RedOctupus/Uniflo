# API Contract: Skill Capability-Driven Routing

## Compatibility Requirement

This slice preserves the existing route set and top-level response envelopes:

- `POST /api/runs`
- `POST /api/runs/{run_id}/plan/actions`
- `GET /api/runs/{run_id}`
- `GET /api/runs/{run_id}/plan`
- `GET /api/runs/{run_id}/events`
- `GET /api/runs/{run_id}/audit`

No new required route is introduced.

## POST /api/runs

**Request**: unchanged.

**Response**: unchanged envelope.

Expected additive behavior:

- create-time selection continues to run before the response is returned
- successful cases may already expose `run.second_level_skill_id`
- routing logic behind that binding now comes from capability metadata rather than platform-name heuristics

## POST /api/runs/{run_id}/plan/actions with `action=approve`

**Request**: unchanged.

**Response**: unchanged envelope.

Expected behavior:

- a previously bound skill continues to be reused by the `003` bridge
- no new selector-policy request fields are accepted
- selector compatibility or fairness details are still observable only through run/event/audit follow-up queries

## GET /api/runs/{run_id}

**Response shape**: unchanged.

The run may show:

- `second_level_skill_id` set through capability-driven selection
- unchanged `state` and `stage` before approval

No new required selector object is added.

## GET /api/runs/{run_id}/events

**Response shape**: unchanged ordered event list.

Selector-related event families remain additive and bounded:

- `skill.selection_succeeded`
- `skill.selection_failed`
- `run.skill_bound`
- `run.skill_binding_cleared`

Allowed explanation changes:

- `reason_summary` may refer to capability domains/resources or explicit-vs-fallback routing decisions

Disallowed explanation changes:

- raw planner/provider output
- prompt text
- unrestricted file paths
- secrets or tokens

## GET /api/runs/{run_id}/audit

**Response shape**: unchanged.

Expected additive behavior:

- `uses_skill` relation refs continue to explain successful binding
- artifact and relation arrays remain present even when empty
- no new required audit envelope is introduced

## Manifest Surface Compatibility

If manifest data is exposed through existing internal/admin listing paths, the additive `capabilities` object must serialize cleanly without breaking older consumers that only rely on existing manifest fields.
