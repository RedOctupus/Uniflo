# Quickstart: Run Plan Event Backend Loop

This quickstart describes how a developer should validate the slice after implementation. Route and CLI names are contract-level targets; tasks may adjust exact names while preserving equivalent behavior.

## 1. Start the API

```bash
.venv/bin/python apps/api/main.py --host 127.0.0.1 --port 8001
```

## 2. API Happy Path

Create a run and plan:

```bash
curl -s http://127.0.0.1:8001/api/runs \
  -H 'Content-Type: application/json' \
  -d '{"task":"Create a backend-first verification plan","owner_id":"default_user","source":"chat","target_type":"prompt"}'
```

Expected:

- Response includes `run.run_id`.
- Response includes `plan.plan_id`.
- `run.state` is confirmation-gated or equivalent controlled state.
- `plan.status` is `awaiting_confirmation`.

Get current plan:

```bash
curl -s http://127.0.0.1:8001/api/runs/RUN_ID/plan
```

Approve the plan:

```bash
curl -s http://127.0.0.1:8001/api/runs/RUN_ID/plan/actions \
  -H 'Content-Type: application/json' \
  -d '{"plan_id":"PLAN_ID","version":1,"action":"approve"}'
```

Query status and events:

```bash
curl -s http://127.0.0.1:8001/api/runs/RUN_ID
curl -s http://127.0.0.1:8001/api/runs/RUN_ID/events
curl -s http://127.0.0.1:8001/api/runs/RUN_ID/audit
```

Expected:

- Plan status is `approved`.
- Run state/stage reflect the approved handoff behavior selected by implementation.
- Events are sorted by strictly increasing `seq`.
- Audit response includes `checkpoints`, `artifact_refs`, and `relation_refs` arrays, even if empty.

## 3. API Controlled-Change Path

Create another run and plan, then reject:

```bash
curl -s http://127.0.0.1:8001/api/runs/RUN_ID/plan/actions \
  -H 'Content-Type: application/json' \
  -d '{"plan_id":"PLAN_ID","version":1,"action":"reject","reason":"Need a smaller plan"}'
```

Expected:

- Plan status is `rejected`.
- Run state/stage reflect a controlled stopped state.
- Timeline includes `plan.action_requested` and `plan.rejected`.

Create another run and plan, then replan:

```bash
curl -s http://127.0.0.1:8001/api/runs/RUN_ID/plan/actions \
  -H 'Content-Type: application/json' \
  -d '{"plan_id":"PLAN_ID","version":1,"action":"replan","reason":"Prefer a backend-only path"}'
```

Expected:

- A replacement or in-progress plan version is visible.
- Previous plan traceability is preserved.
- Timeline includes `plan.replanned`.

## 4. CLI Validation

The CLI uses the same backend run service and local SQLite store as the API path.
It does not require the API server or any frontend dev server to be running.

Create:

```bash
.venv/bin/python apps/workflow_cli/main.py run-plan create --task "Create a backend-first verification plan"
```

Approve:

```bash
.venv/bin/python apps/workflow_cli/main.py run-plan action --run-id RUN_ID --plan-id PLAN_ID --version 1 --action approve
```

Query:

```bash
.venv/bin/python apps/workflow_cli/main.py run-plan status --run-id RUN_ID
.venv/bin/python apps/workflow_cli/main.py run-plan plan --run-id RUN_ID
.venv/bin/python apps/workflow_cli/main.py run-plan events --run-id RUN_ID
```

Expected:

- Commands print JSON.
- `create` output includes `ok`, `run_id`, `plan_id`, `plan_version`, `run_state`, and `run_stage`.
- `action` output includes `ok`, `run_id`, `plan_id`, `plan_version`, `plan_status`, `run_state`, `run_stage`, and `event_seq`.
- `status`, `plan`, and `events` output keep the same contract-shaped objects as the API.
- Missing ids, stale versions, and illegal actions return non-zero exit codes.
- No frontend dev server is required.

Error example:

```bash
.venv/bin/python apps/workflow_cli/main.py run-plan status --run-id run_missing
```

Expected:

- Command exits non-zero.
- Output is JSON with `ok: false`, `error`, and `error_type`.

## 5. Test Commands

Run focused tests:

```bash
.venv/bin/pytest \
  tests/service/test_run_plan_cli.py \
  tests/service/test_run_plan_frontend_compat.py \
  tests/service/test_run_timeline_audit_api.py \
  tests/service/test_run_plan_api.py \
  -q
```

Run the full backend test suite before opening a PR:

```bash
.venv/bin/pytest tests -q
```

## 6. Completion Gate Results

Recorded on 2026-04-21 for the `run-plan-event-backend-loop` feature.

Focused backend suite:

```bash
.venv/bin/pytest tests/service tests/audit_trace tests/business_logic -q
```

Result:

- `70 passed`
- One existing Pydantic v2 deprecation warning from `modules/orchestration/planning/base.py`

Backward compatibility check:

```bash
.venv/bin/pytest \
  tests/test_run_kernel_phase_1.py::test_api_submit_creates_run \
  tests/test_run_kernel_phase_1.py::test_api_chat_creates_run \
  tests/service/test_api_routes.py \
  tests/service/test_chat_service.py \
  -q
```

Result:

- `7 passed`
- Confirms `/workflow/submit`, `/api/chat`, and `/run/{run_id}/status` remain compatible for the covered legacy paths.

Full backend suite:

```bash
.venv/bin/pytest tests -q
```

Result:

- Collection fails in `tests/test_run_kernel_phase_4.py`
- Failure: `ImportError: cannot import name 'extract_dependencies_from_traces' from 'modules.orchestration.api.api'`
- This is outside the current P1 run-plan-event feature scope. The failing test targets old phase-4 market/asset behavior, and this feature intentionally does not reintroduce market, publish/install, or full skill lifecycle functionality.

Deferred-scope review:

- No new market, scheduler, memory, feedback, recommendation, self-learning, full skill lifecycle, or full checkpoint restore workflow was added by this feature.
- Existing market, scheduler, asset, and skill routes in `modules/orchestration/api/api.py` predate this feature and are not expanded by the run-plan-event slice.
- Checkpoint, artifact, and relation outputs remain query/reference placeholders only; no restore workflow or artifact browser is introduced.
