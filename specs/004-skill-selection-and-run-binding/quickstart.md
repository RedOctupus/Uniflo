# Quickstart: Skill Selection and Run Binding

## Goal

Verify that a run now attempts bounded single-skill selection before approval, records either a bound skill or one explicit selector failure class, and remains compatible with the existing API and CLI surfaces while feeding `003` approve-to-execution bridging.

## Focused Verification Command

Run the slice-level regression command:

```bash
.venv/bin/pytest \
  tests/business_logic/test_run_skill_selector.py \
  tests/service/test_run_plan_actions.py \
  tests/service/test_run_plan_api.py \
  tests/service/test_run_plan_cli.py \
  tests/service/test_run_timeline_audit_api.py \
  tests/service/test_run_plan_privacy.py \
  tests/audit_trace/test_run_plan_event_store.py \
  -q
```

## Targeted Compatibility Checks

```bash
.venv/bin/pytest tests/service/test_run_plan_api.py -q
.venv/bin/pytest tests/service/test_run_plan_cli.py -q
```

These tests should cover:

- successful single-skill binding during create or replan
- `no_skill_match`
- `ambiguous_skill_match`
- `unsupported_for_execution`
- approve-path reuse of a previously bound skill through `003`
- unchanged API and CLI envelopes

## Manual API Check

Start the API:

```bash
.venv/bin/python apps/api/main.py --host 127.0.0.1 --port 8001
```

Create a run:

```bash
curl -s http://127.0.0.1:8001/api/runs \
  -H 'Content-Type: application/json' \
  -d '{"task":"Create a travel recommendation run that should bind one reusable skill","owner_id":"default_user","source":"api","target_type":"prompt"}'
```

Inspect the run, plan, events, and audit:

```bash
curl -s http://127.0.0.1:8001/api/runs/$RUN_ID
curl -s http://127.0.0.1:8001/api/runs/$RUN_ID/plan
curl -s http://127.0.0.1:8001/api/runs/$RUN_ID/events
curl -s http://127.0.0.1:8001/api/runs/$RUN_ID/audit
```

Expected before approval:

- response envelopes remain unchanged
- the run stays in `awaiting_confirmation/confirm`
- a successful case may already have `run.second_level_skill_id`
- events show either selector success/binding or one explicit selector failure class

Approve the plan:

```bash
curl -s http://127.0.0.1:8001/api/runs/$RUN_ID/plan/actions \
  -H 'Content-Type: application/json' \
  -d '{"plan_id":"'$PLAN_ID'","version":1,"action":"approve","requested_by":"default_user"}'
```

Expected after approval:

- `003` bridge consumes the bound skill directly in success cases
- unbound cases remain explicit and auditable instead of depending on manual mutation

## Manual CLI Check

Create:

```bash
.venv/bin/python apps/workflow_cli/main.py run-plan create --task "Create a travel recommendation run that should bind one reusable skill"
```

Inspect:

```bash
.venv/bin/python apps/workflow_cli/main.py run-plan status --run-id RUN_ID
.venv/bin/python apps/workflow_cli/main.py run-plan plan --run-id RUN_ID
.venv/bin/python apps/workflow_cli/main.py run-plan events --run-id RUN_ID
```

Approve:

```bash
.venv/bin/python apps/workflow_cli/main.py run-plan action --run-id RUN_ID --plan-id PLAN_ID --version 1 --action approve
```

Expected:

- create and approve output shapes remain unchanged
- selector visibility appears through compatible status/event follow-up queries
- no new CLI command is required

## Privacy Checks

Run:

```bash
.venv/bin/pytest tests/service/test_run_plan_privacy.py -q
```

Confirm selector-related outputs do not expose:

- prompt text
- planner/provider raw content
- keys or tokens
- raw stack traces
- unrestricted local filesystem paths

## Deferred-Scope Check

Before leaving the slice, confirm implementation still excludes:

- multi-skill automatic assembly
- full skill graph orchestration
- scheduler or recovery behavior
- checkpoint/restore
- market acquisition or installation during selection
- memory, recommendation, feedback, or self-learning
- full frontend pages
- new public semantics under historical `workflow` naming
