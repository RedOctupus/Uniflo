# CLI Contract: Skill Capability-Driven Routing

## Compatibility Requirement

This slice preserves the existing run-plan CLI command set:

- `run-plan create`
- `run-plan status`
- `run-plan plan`
- `run-plan events`
- `run-plan audit`
- `run-plan action`

No new required CLI command is added.

## `run-plan create`

**Input**: unchanged flags and arguments.

**Output shape**: unchanged JSON and human-readable envelope.

Expected additive behavior:

- successful create flows may already have a bound `second_level_skill_id`
- that binding is now capability-driven internally
- no extra required selector flags are introduced

## `run-plan action --action approve`

**Input**: unchanged.

**Output shape**: unchanged.

Expected behavior:

- approve continues to reuse the bound skill through the `003` bridge
- users do not need to set `run.second_level_skill_id` manually in the covered path

## `run-plan status`, `plan`, `events`, `audit`

**Input**: unchanged.

**Output shape**: unchanged.

Expected additive visibility:

- status may show the already bound skill
- events may show capability-driven selection reasons in bounded summaries
- audit continues to surface `uses_skill` relations and execution refs through the existing structure

## Prohibited CLI Output Data

CLI-visible selector output must not include:

- prompt text
- raw provider output
- unrestricted local paths
- stack traces in normal success/failure summaries
- secrets, tokens, or credentials
