# Quickstart: Skill Capability-Driven Routing

## Goal

Verify that single-skill routing now prefers manifest-declared capability metadata, keeps legacy manifests working through bounded fallback inference, preserves `003`/`004` compatibility, and still supports the real planner-backed create -> bind -> approve -> execute path.

## Focused Regression Command

Run the slice-level regression set:

```bash
.venv/bin/pytest \
  tests/business_logic/test_run_skill_selector.py \
  tests/service/test_run_plan_actions.py \
  tests/service/test_run_plan_api.py \
  tests/service/test_run_plan_cli.py \
  tests/service/test_run_timeline_audit_api.py \
  tests/skill_library/test_factory.py \
  -q
```

Add any extra touched privacy or audit suites if implementation changes their covered surface.

Verified passing commands during implementation:

```bash
.venv/bin/pytest tests/business_logic/test_run_skill_selector.py tests/skill_library/test_factory.py -q
.venv/bin/pytest tests/service/test_run_plan_actions.py -q
.venv/bin/pytest tests/service/test_run_plan_api.py -q
.venv/bin/pytest tests/service/test_run_plan_cli.py -q
.venv/bin/pytest tests/service/test_run_timeline_audit_api.py -q
.venv/bin/pytest tests/service/test_run_plan_privacy.py -q
```

## Targeted Router Checks

These tests should prove:

- explicit capability metadata is preferred over fallback-derived coverage
- platform-name branches are no longer required for primary routing success
- deterministic tie-break rules apply only after capability equivalence
- `unsupported_for_execution` still protects single-skill boundaries

## Manual API Validation

Start the API:

```bash
.venv/bin/python apps/api/main.py --host 127.0.0.1 --port 8001
```

For a real planner validation that reads the local `.env`, an equivalent verified command was:

```bash
source .env && .venv/bin/python apps/api/main.py --host 127.0.0.1 --port 8002
```

Create a real local-life run:

```bash
curl -s http://127.0.0.1:8001/api/runs \
  -H 'Content-Type: application/json' \
  -d '{"task":"上海按摩推荐","owner_id":"default_user","source":"api","target_type":"prompt"}'
```

Check:

```bash
curl -s http://127.0.0.1:8001/api/runs/$RUN_ID
curl -s http://127.0.0.1:8001/api/runs/$RUN_ID/plan
curl -s http://127.0.0.1:8001/api/runs/$RUN_ID/events
curl -s http://127.0.0.1:8001/api/runs/$RUN_ID/audit
```

Expected before approval:

- response envelopes are unchanged
- run remains in `awaiting_confirmation/confirm`
- `run.second_level_skill_id` is populated for the covered real path
- the real planner path should report `planner_mode=llm` when provider credentials and network are available
- events show bounded selector success
- audit includes a `uses_skill` relation

Approve the current plan:

```bash
curl -s http://127.0.0.1:8001/api/runs/$RUN_ID/plan/actions \
  -H 'Content-Type: application/json' \
  -d '{"plan_id":"'$PLAN_ID'","version":1,"action":"approve","requested_by":"default_user"}'
```

Expected after approval:

- execution starts through the existing `003` bridge
- no manual skill mutation is required
- success or failure remains visible through status, events, and audit

Verified real-scene outcome during implementation on `127.0.0.1:8002`:

- create returned `planner_mode=llm`
- create auto-bound `skills/default/meituan-travel`
- approve completed without manual skill mutation
- events included `skill.selection_succeeded`, `run.skill_bound`, `execution.started`, `execution.step_completed`, `artifact.created`, `audit.relation_recorded`, and `run.completed`
- audit contained `uses_skill` and `produced_artifact` relation refs plus a result artifact ref

## Controlled Fairness Check

If the repo does not contain a second real same-domain skill, use tests or a controlled manifest fixture to verify:

- a non-`meituan` skill with equivalent explicit capabilities can compete
- explicit capability metadata beats fallback inference
- platform name alone does not improve ranking

## CLI Validation

Create:

```bash
.venv/bin/python apps/workflow_cli/main.py run-plan create --task "上海按摩推荐"
```

Inspect:

```bash
.venv/bin/python apps/workflow_cli/main.py run-plan status --run-id RUN_ID
.venv/bin/python apps/workflow_cli/main.py run-plan events --run-id RUN_ID
.venv/bin/python apps/workflow_cli/main.py run-plan audit --run-id RUN_ID
```

Approve:

```bash
.venv/bin/python apps/workflow_cli/main.py run-plan action --run-id RUN_ID --plan-id PLAN_ID --version 1 --action approve
```

Expected:

- output shapes stay unchanged
- binding and execution reuse work without manual skill mutation
- selector explanations remain bounded and compatible

## Deferred-Scope Check

Before closing the slice, confirm implementation still excludes:

- multi-skill automatic assembly
- scheduler or retry orchestration
- checkpoint/restore or recovery
- memory, recommendation, or self-learning behavior
- frontend redesign
- any second execution mainline outside `Run`
