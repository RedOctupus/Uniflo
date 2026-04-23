# CLI Contract: P1 Closeout And Acceptance Hardening

## Compatibility Requirement

`007` must preserve the existing run-plan CLI surface unless final validation finds a blocker that needs a minimal correction.

Accepted P1 CLI commands remain:

- `run-plan create`
- `run-plan status`
- `run-plan plan`
- `run-plan action`
- `run-plan events`
- `run-plan audit`
- `run-plan recover`

## Acceptance-Level CLI Expectations

### `run-plan create`

**Expected closeout behavior**:

- can create the accepted P1 run scenario
- remains envelope-compatible
- does not require new flags for closeout

### `run-plan action --action approve`

**Expected closeout behavior**:

- reuses the current bound skill
- enters the same execution bridge as the API flow
- remains compatible with the current output surface

### `run-plan events`

**Expected closeout behavior**:

- ordered execution and recovery evidence remains visible
- additive checkpoint/recovery events remain bounded

### `run-plan audit`

**Expected closeout behavior**:

- exposes artifact refs, relation refs, and checkpoint metadata needed for acceptance
- keeps new checkpoint details additive

### `run-plan recover`

**Expected closeout behavior**:

- triggers the same bounded recovery path already accepted in `006`
- rejects stale or ineligible checkpoints explicitly
- remains compatible with the existing run-plan action response style

## Allowed `007` CLI Changes

If a validation blocker is found, a CLI-side change is allowed only when it:

- corrects an existing P1 mainline regression
- preserves current command ownership and response style
- stays minimal and regression-tested

## Prohibited `007` CLI Changes

- new CLI workflows for alternate execution paths
- scheduler or background-run expansion
- multi-skill orchestration commands
- output that leaks prompts, provider responses, secrets, or unrestricted local paths
