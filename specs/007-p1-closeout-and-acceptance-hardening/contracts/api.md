# API Contract: P1 Closeout And Acceptance Hardening

## Compatibility Requirement

`007` is expected to be documentation-first. It must preserve the current runtime API contract surface established by `001`-`006` unless final validation reveals a blocker that requires a minimal fix.

Existing runtime routes that define the accepted P1 chain remain:

- `POST /api/runs`
- `GET /api/runs/{run_id}`
- `GET /api/runs/{run_id}/plan`
- `POST /api/runs/{run_id}/plan/actions`
- `GET /api/runs/{run_id}/events`
- `GET /api/runs/{run_id}/audit`
- `POST /api/runs/{run_id}/checkpoints/{checkpoint_id}/recover`

## Acceptance-Level API Expectations

### `POST /api/runs`

**Expected closeout behavior**:

- real planner-capable validation can create a run through this route
- the returned run/plan data remains shape-compatible
- the accepted scenario can show `planner_mode=llm`
- the created run can auto-bind `skills/default/meituan-travel`

### `POST /api/runs/{run_id}/plan/actions`

**Expected closeout behavior for `approve`**:

- approval keeps the existing response envelope
- approve reuses the bound skill without manual mutation
- approve enters the existing execution bridge
- subsequent queries expose execution and checkpoint evidence additively

### `GET /api/runs/{run_id}/events`

**Expected closeout behavior**:

- ordered execution and recovery events remain queryable
- timeline evidence is sufficient to prove approve -> execute and recovery behavior
- payloads remain bounded and privacy-safe

### `GET /api/runs/{run_id}/audit`

**Expected closeout behavior**:

- artifact refs, relation refs, and checkpoint items remain queryable
- checkpoint query proves the current minimum checkpoint/recover boundary
- additive checkpoint metadata remains compatible with older consumers

### `POST /api/runs/{run_id}/checkpoints/{checkpoint_id}/recover`

**Expected closeout behavior**:

- recovery remains on the same run-owned mainline
- the latest eligible checkpoint can re-enter the same execution bridge
- failures remain explicit and bounded

## Allowed `007` API Changes

If validation exposes a blocker, an API-side change is allowed only when all of the following are true:

- it fixes a real regression in the shipped mainline
- it preserves existing top-level envelopes
- it stays within the existing run-chain owner modules
- it is covered by regression tests

## Prohibited `007` API Changes

- new public execution objects
- alternate execution routes or second mainlines
- scheduler semantics
- chat/session/run unification work
- memory, recommendation, or frontend-driven API expansion
- payload exposure of prompts, raw provider output, secrets, or unrestricted local paths
