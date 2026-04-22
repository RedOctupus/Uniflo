# Quickstart: Approved Plan Execution Bridge

## Goal

Verify that approving a plan now enters the run-owned execution bridge, remains compatible on the existing API and CLI surfaces, and exposes only bounded, privacy-safe execution observability.

## Focused Verification Command

Run the slice-level regression command:

```bash
.venv/bin/pytest \
  tests/service/test_run_plan_actions.py \
  tests/service/test_run_plan_api.py \
  tests/service/test_run_timeline_audit_api.py \
  tests/service/test_run_plan_cli.py \
  tests/service/test_run_plan_privacy.py \
  tests/audit_trace/test_run_plan_event_store.py \
  -q
```

## Targeted Compatibility Checks

Run the most relevant API and CLI compatibility tests directly when iterating on this slice:

```bash
.venv/bin/pytest tests/service/test_run_plan_api.py -q
.venv/bin/pytest tests/service/test_run_plan_cli.py -q
```

These tests cover:

- approve success on the existing approve route and CLI action surface
- `bridge_unavailable` without a configured execution adapter
- `unsupported_plan` when an approved plan cannot map to a single reusable skill
- `runtime_failure` after execution has started
- reject and replan non-regression on the same route and command shapes

## Manual API Check

Start the API:

```bash
.venv/bin/python apps/api/main.py --host 127.0.0.1 --port 8001
```

Create a run:

```bash
curl -s http://127.0.0.1:8001/api/runs \
  -H 'Content-Type: application/json' \
  -d '{"task":"Create an approved-to-execution bridge validation run","owner_id":"default_user","source":"api","target_type":"prompt"}'
```

Approve the returned plan through the existing route:

```bash
curl -s http://127.0.0.1:8001/api/runs/$RUN_ID/plan/actions \
  -H 'Content-Type: application/json' \
  -d '{"plan_id":"'$PLAN_ID'","version":1,"action":"approve","requested_by":"default_user"}'
```

Inspect the existing read surfaces:

```bash
curl -s http://127.0.0.1:8001/api/runs/$RUN_ID
curl -s http://127.0.0.1:8001/api/runs/$RUN_ID/events
curl -s http://127.0.0.1:8001/api/runs/$RUN_ID/audit
```

Expected:

- Approve response envelope remains `ok + run + plan + event`.
- Without a configured execution adapter, the default additive outcome is `run.state=failed`, `run.stage=complete`, and `run.failed.payload.failure_category=bridge_unavailable`.
- Event ordering remains strictly increasing by `seq`.
- No new top-level route or execution-specific public object is required to observe bridge behavior.

Note:

- The success path is verified by the focused pytest coverage because it requires an in-process reusable execution adapter.
- The public API surface remains unchanged in both the success and failure cases.

## Manual CLI Check

Create:

```bash
.venv/bin/python apps/workflow_cli/main.py run-plan create --task "Create an approved-to-execution bridge validation run"
```

Approve:

```bash
.venv/bin/python apps/workflow_cli/main.py run-plan action --run-id RUN_ID --plan-id PLAN_ID --version 1 --action approve
```

Inspect:

```bash
.venv/bin/python apps/workflow_cli/main.py run-plan status --run-id RUN_ID
.venv/bin/python apps/workflow_cli/main.py run-plan events --run-id RUN_ID
.venv/bin/python apps/workflow_cli/main.py run-plan plan --run-id RUN_ID
```

Expected:

- Create output shape remains unchanged.
- Approve output shape remains unchanged.
- Bridge failures surface as `run_state` and ordered events, not as CLI transport failures.
- The default additive CLI outcome without an injected execution adapter is `bridge_unavailable`.

## Success And Failure Observability Matrix

Success path, covered by the focused tests:

- approve returns through the existing route or action envelope
- `status` moves to `completed/complete`
- `events` includes `execution.started`, `execution.step_started`, `execution.step_completed`, and `run.completed`
- `audit` includes safe `artifact_refs` and `relation_refs`

`bridge_unavailable`:

- `status` becomes `failed/complete`
- `events` includes `plan.approved` and `run.failed`
- `events` does not include `execution.started`
- `run.failed.payload.failure_category` is `bridge_unavailable`

`unsupported_plan`:

- `status` becomes `failed/complete`
- `events` includes `plan.approved` and `run.failed`
- `events` does not include `execution.started`
- `run.failed.payload.failure_category` is `unsupported_plan`

`runtime_failure`:

- `status` becomes `failed/complete`
- `events` includes `execution.started`, `execution.step_started`, `execution.step_failed`, and `run.failed`
- `audit` does not expose success artifact refs
- `run.failed.payload.failure_category` is `runtime_failure`

## Privacy Checks

Run the privacy-focused regression:

```bash
.venv/bin/pytest tests/service/test_run_plan_privacy.py -q
```

Confirm that API responses, timeline payloads, audit payloads, and persisted event content do not expose:

- prompts beyond bounded summaries
- keys or tokens
- raw provider responses
- internal runtime transcript details
- raw stdout or stderr
- non-controlled local filesystem paths

## Reject And Replan Non-Regression

Run the action and API regressions:

```bash
.venv/bin/pytest tests/service/test_run_plan_actions.py tests/service/test_run_plan_api.py -q
```

Confirm:

- reject still transitions the run to `cancelled/complete`
- replan still supersedes the previous plan and returns a new awaiting-confirmation plan
- neither action requires a new route, command, or response envelope

## Deferred-Scope Check

Before moving to the final completion gate, confirm this slice still excludes:

- Market orchestration
- Scheduler-driven execution
- full checkpoint/restore or resume loops
- Memory, Recommendation, or self-learning semantics
- full frontend page work
- multi-agent execution redesign
- any rewrite of new run semantics back into historical `workflow` semantics
