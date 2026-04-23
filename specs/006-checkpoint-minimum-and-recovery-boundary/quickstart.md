# Quickstart: Checkpoint Minimum And Recovery Boundary

## Goal

Verify that the real `Run -> Plan -> auto bind -> approve -> execute` mainline now records bounded checkpoints, preserves `003`-`005` compatibility, and supports one controlled recovery action through the same execution bridge.

## Focused Regression Command

Run the slice-level regression set:

```bash
.venv/bin/pytest \
  tests/service/test_run_plan_actions.py \
  tests/service/test_run_plan_api.py \
  tests/service/test_run_plan_cli.py \
  tests/service/test_run_timeline_audit_api.py \
  tests/service/test_run_plan_privacy.py \
  tests/business_logic/test_run_skill_selector.py \
  tests/skill_library/test_factory.py \
  tests/test_phase_5.py \
  -q
```

Add direct checkpoint-store tests if implementation introduces a dedicated checkpoint test module.

Verified passing commands during implementation:

```bash
.venv/bin/pytest tests/service/test_run_plan_actions.py -q
.venv/bin/pytest tests/service/test_run_plan_api.py -q
.venv/bin/pytest tests/service/test_run_plan_cli.py -q
.venv/bin/pytest tests/service/test_run_timeline_audit_api.py -q
.venv/bin/pytest tests/service/test_run_plan_privacy.py -q
.venv/bin/pytest tests/test_phase_5.py -q
.venv/bin/pytest tests/business_logic/test_run_skill_selector.py -q
.venv/bin/pytest tests/skill_library/test_factory.py -q
```

## Targeted Automated Checks

These tests should prove:

- approval-boundary checkpoints are created on the real approve path
- execution-boundary and terminal checkpoints are recorded with bounded metadata
- replan invalidates or supersedes old plan-version checkpoints
- recovery rejects stale, mismatched, or ineligible checkpoints without mutation
- recovery succeeds only by re-entering the same execution bridge path
- events and audit output remain privacy-safe and additive
- `003` / `004` / `005` create/bind/approve/execute behavior still works

## Manual API Validation

Start the API:

```bash
.venv/bin/python apps/api/main.py --host 127.0.0.1 --port 8001
```

For a real planner path that reads local environment:

```bash
source .env && .venv/bin/python apps/api/main.py --host 127.0.0.1 --port 8002
```

Create a real run:

```bash
curl -s http://127.0.0.1:8001/api/runs \
  -H 'Content-Type: application/json' \
  -d '{"task":"上海按摩推荐","owner_id":"default_user","source":"api","target_type":"prompt"}'
```

Capture `RUN_ID` and `PLAN_ID`, then inspect:

```bash
curl -s http://127.0.0.1:8001/api/runs/$RUN_ID
curl -s http://127.0.0.1:8001/api/runs/$RUN_ID/plan
curl -s http://127.0.0.1:8001/api/runs/$RUN_ID/events
curl -s http://127.0.0.1:8001/api/runs/$RUN_ID/audit
```

Expected before approval:

- run remains in `awaiting_confirmation/confirm`
- `run.second_level_skill_id` is populated for the covered path
- no checkpoint is required yet

Approve:

```bash
curl -s http://127.0.0.1:8001/api/runs/$RUN_ID/plan/actions \
  -H 'Content-Type: application/json' \
  -d '{"plan_id":"'$PLAN_ID'","version":1,"action":"approve","requested_by":"default_user"}'
```

Expected after approval:

- normal execution still works through the existing bridge
- `events` and `audit` show approval-boundary and later execution/terminal checkpoint metadata

Verified real-scene success path on `127.0.0.1:8002`:

- create returned `planner_mode=llm`
- create auto-bound `skills/default/meituan-travel`
- approve completed without manual skill mutation
- audit exposed `approval_boundary`, `execution_boundary`, and `completion_boundary` checkpoints
- event timeline included `checkpoint.created` alongside `execution.started`, `execution.step_completed`, `artifact.created`, `audit.relation_recorded`, and `run.completed`

## Controlled Failure And Recovery Validation

Produce a controlled failure using the existing test harness or a temporary failing bridge setup, then:

1. Query `GET /api/runs/$RUN_ID/audit` and identify the latest eligible checkpoint for the current approved plan version.
2. Recover:

```bash
curl -s -X POST http://127.0.0.1:8001/api/runs/$RUN_ID/checkpoints/$CHECKPOINT_ID/recover \
  -H 'Content-Type: application/json' \
  -d '{"requested_by":"default_user"}'
```

3. Re-check:

```bash
curl -s http://127.0.0.1:8001/api/runs/$RUN_ID
curl -s http://127.0.0.1:8001/api/runs/$RUN_ID/events
curl -s http://127.0.0.1:8001/api/runs/$RUN_ID/audit
```

Expected:

- recovery is allowed only for the latest eligible checkpoint
- recovered execution reuses the same current plan and bound skill
- no second execution path or scheduler semantics appear
- recovery events and checkpoint payloads stay bounded and privacy-safe

Verified controlled failure/recovery path on real planner data:

- a second planner-backed run was created with `planner_mode=llm` and auto-bound `skills/default/meituan-travel`
- the run's stored skill binding was deliberately cleared in SQLite to force an `unsupported_plan` failure on approve
- audit then exposed:
  - one `failure_boundary` checkpoint explaining the failed attempt
  - one `approval_boundary` checkpoint marked `recovery_eligible=true`
- after restoring the stored skill binding, `POST /api/runs/{run_id}/checkpoints/{checkpoint_id}/recover` succeeded
- the run re-entered the same bridge path and finished `completed/complete`
- the timeline showed `checkpoint.recovery_requested`, `checkpoint.recovered`, the normal execution events, and a terminal `run.completed`

## CLI Validation

Create:

```bash
.venv/bin/python apps/workflow_cli/main.py run-plan create --task "上海按摩推荐"
```

Inspect:

```bash
.venv/bin/python apps/workflow_cli/main.py run-plan audit --run-id RUN_ID
.venv/bin/python apps/workflow_cli/main.py run-plan events --run-id RUN_ID
```

Recover:

```bash
.venv/bin/python apps/workflow_cli/main.py run-plan recover --run-id RUN_ID --checkpoint-id CHECKPOINT_ID
```

Expected:

- output envelopes remain compatible
- checkpoint metadata is additive
- recovery stays bounded and reuses the same execution bridge path

## Deferred-Scope Check

Before closing the slice, confirm implementation still excludes:

- scheduler or background recovery orchestration
- full runtime replay or heavy snapshots
- multi-agent recovery graphs
- memory, recommendation, or self-learning behavior
- frontend redesign
- any second execution mainline outside `Run`
