# CLI Contract: Checkpoint Minimum And Recovery Boundary

## Compatibility Requirement

This slice preserves the existing run-plan CLI commands:

- `run-plan create`
- `run-plan status`
- `run-plan plan`
- `run-plan events`
- `run-plan audit`
- `run-plan action`

It adds one new run-owned recovery command:

- `run-plan recover`

## Existing Commands

### `run-plan create`

**Input**: unchanged.

**Output shape**: unchanged.

Expected additive behavior:

- create still auto-binds a skill when applicable
- recovery support does not require new create flags

### `run-plan action --action approve`

**Input**: unchanged.

**Output shape**: unchanged.

Expected additive behavior:

- approval still enters the current execution bridge
- checkpoint recording happens behind the same command
- users inspect checkpoints later via `run-plan audit` and `run-plan events`

### `run-plan audit`

**Input**: unchanged.

**Output shape**: unchanged top-level envelope.

Expected additive behavior:

- checkpoint items now include bounded recovery metadata
- older consumers can ignore new fields safely

### `run-plan events`

**Input**: unchanged.

**Output shape**: unchanged ordered event list.

Expected additive behavior:

- checkpoint creation and recovery events may appear with bounded payloads

## New Command

### `run-plan recover --run-id RUN_ID --checkpoint-id CHECKPOINT_ID`

**Purpose**: Invoke the single supported run-owned recovery action for an eligible checkpoint.

**Input**:

- required `--run-id`
- required `--checkpoint-id`
- optional `--requested-by` if current CLI patterns support actor labeling

**Output shape**:

- align with existing action command output:
  - `run`
  - `plan`
  - `event`

**Expected behavior**:

- reject stale, mismatched, invalidated, or ineligible checkpoints with a bounded error
- restore bounded checkpoint state only
- re-enter the same approved-plan execution bridge path

## Prohibited CLI Output Data

CLI-visible checkpoint and recovery output must not include:

- prompt text
- raw provider responses
- unrestricted local paths
- raw runtime dumps
- secrets, tokens, or credentials
- verbose stack traces in normal failure summaries
