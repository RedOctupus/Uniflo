# CLI Contract: Run Plan Event Backend Loop

The CLI validation path must drive the same backend service behavior as the API path. Exact command names may be chosen during implementation, but the command surface must support the following operations or equivalent subcommands.

## Create Run and Plan

Command:

```bash
.venv/bin/python apps/workflow_cli/main.py run-plan create --task "Draft a plan for my task"
```

Required output fields:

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

## Apply Plan Action

Command:

```bash
.venv/bin/python apps/workflow_cli/main.py run-plan action --run-id run_... --plan-id plan_... --version 1 --action approve
```

Required output fields:

```json
{
  "ok": true,
  "run_id": "run_...",
  "plan_id": "plan_...",
  "plan_version": 1,
  "plan_status": "approved",
  "run_state": "running",
  "run_stage": "execute",
  "event_seq": 5
}
```

Supported actions:

- `approve`
- `reject`
- `replan`

`edit` must return explicit unsupported/deferred output unless implemented later.

## Query Run Status

Command:

```bash
.venv/bin/python apps/workflow_cli/main.py run-plan status --run-id run_...
```

Required output fields:

```json
{
  "ok": true,
  "run": {
    "run_id": "run_...",
    "state": "awaiting_confirmation",
    "stage": "confirm"
  }
}
```

## Query Plan

Command:

```bash
.venv/bin/python apps/workflow_cli/main.py run-plan plan --run-id run_...
```

Required output fields:

```json
{
  "ok": true,
  "plan": {
    "plan_id": "plan_...",
    "run_id": "run_...",
    "version": 1,
    "status": "awaiting_confirmation",
    "steps": []
  }
}
```

## Query Events

Command:

```bash
.venv/bin/python apps/workflow_cli/main.py run-plan events --run-id run_...
```

Required output fields:

```json
{
  "ok": true,
  "events": [
    {
      "event_id": "evt_...",
      "run_id": "run_...",
      "event_type": "run.created",
      "seq": 1,
      "visibility": "audit"
    }
  ]
}
```

Validation rules:

- CLI output must be JSON or line-delimited JSON.
- Commands must return non-zero exit codes for missing run, stale version, illegal action, and validation errors.
- Timeline output must preserve `seq` order.
- CLI must not require frontend, browser, or running Vite dev server.
