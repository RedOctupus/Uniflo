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
- Missing ids, stale versions, and illegal actions return non-zero exit codes.
- No frontend dev server is required.

## 5. Test Commands

Run focused tests:

```bash
.venv/bin/pytest tests/service tests/audit_trace tests/business_logic -q
```

Run the full backend test suite before opening a PR:

```bash
.venv/bin/pytest tests -q
```
