# Quickstart: P1 Closeout And Acceptance Hardening

## Goal

Verify that the shipped `001`-`006` P1 mainline can now be closed out formally: documentation is synchronized, the automated regression gate passes, and the real planner-backed `Run -> Plan -> auto bind -> approve -> execute -> checkpoint/recover` flow succeeds without introducing any new execution path.

## Canonical P1 Closeout Evidence

The closeout is complete only when all of the following are true:

- `007` spec-kit artifacts exist and remain within P1 closeout scope
- the main docs tree contains a canonical closeout / acceptance record
- roadmap and follow-up docs reflect current shipped truth for the P1 run chain
- the automated regression gate passes
- real-scene validation passes on the planner-backed path
- any discovered blocker is either fixed with regression coverage or recorded as follow-up

## Automated Regression Gate

Run the full closeout gate:

```bash
.venv/bin/pytest \
  tests/business_logic/test_planner_llm.py \
  tests/business_logic/test_run_skill_selector.py \
  tests/business_logic/test_approved_plan_executor.py \
  tests/service/test_run_plan_actions.py \
  tests/service/test_run_plan_api.py \
  tests/service/test_run_plan_cli.py \
  tests/service/test_run_plan_e2e_api.py \
  tests/service/test_run_timeline_audit_api.py \
  tests/service/test_run_plan_privacy.py \
  tests/audit_trace/test_run_plan_event_store.py \
  tests/skill_library/test_factory.py \
  tests/test_phase_5.py \
  -q
```

If a blocker fix is required, rerun the directly affected file first, then rerun the full gate above.

### Executed Result

This gate was executed during `007` closeout. Final result:

- `135 passed in 1549.75s (0:25:49)`

One acceptance blocker was found during the first full run:

- `tests/service/test_run_plan_e2e_api.py::test_create_approve_status_plan_events_audit_api_flow`

Observed issue:

- the test still expected the approve path to stop at `running / execute`
- current shipped behavior correctly reaches terminal `completed / complete`

Minimal fix applied:

- updated `tests/service/test_run_plan_e2e_api.py` to assert `completed / complete`
- added an explicit `run.completed` event assertion so the e2e test matches the accepted P1 terminal contract

Retest loop:

```bash
.venv/bin/pytest tests/service/test_run_plan_e2e_api.py -q
```

Result:

- `2 passed in 1.71s`

Then the full gate above was rerun and passed.

## What The Regression Gate Must Prove

- real planner support remains available in the shipped mainline
- auto skill selection and binding still work
- approve / reject / replan behavior remains stable
- approve -> execute bridge remains stable
- timeline / audit / privacy behavior remains bounded
- checkpoint query and recover behavior remain stable

## Real-Scene Validation

### 1. Start the API

Run the local API:

```bash
.venv/bin/python apps/api/main.py --host 127.0.0.1 --port 8001
```

If the real planner requires local env values:

```bash
source .env && .venv/bin/python apps/api/main.py --host 127.0.0.1 --port 8002
```

Executed status check:

```bash
curl -s http://127.0.0.1:8002/api/status
```

Observed:

- API returned `status=running`
- `agent_initialized=true`

### 2. Create a planner-backed run

Use a real covered scenario:

```bash
curl -s http://127.0.0.1:8002/api/runs \
  -H 'Content-Type: application/json' \
  -d '{"task":"上海按摩推荐","owner_id":"default_user","source":"api","target_type":"prompt"}'
```

Record `RUN_ID` and `PLAN_ID`.

Executed result:

- `RUN_ID=run_919528c65ff44a3f8602e1a4007e2efd`
- `PLAN_ID=plan_0d78809d9ec84141971856ea60e4df7b`

### 3. Validate pre-approval state

```bash
curl -s http://127.0.0.1:8002/api/runs/$RUN_ID
curl -s http://127.0.0.1:8002/api/runs/$RUN_ID/plan
curl -s http://127.0.0.1:8002/api/runs/$RUN_ID/events
curl -s http://127.0.0.1:8002/api/runs/$RUN_ID/audit
```

Expected:

- `planner_mode=llm`
- run is still awaiting confirmation
- `run.second_level_skill_id` is `skills/default/meituan-travel` for the accepted path
- no manual run mutation is required before approval

Observed:

- `planner_mode=llm`
- run state/stage was `awaiting_confirmation / confirm`
- auto-selected and bound skill was `skills/default/meituan-travel`
- no fallback reason was present

### 4. Approve and execute

```bash
curl -s http://127.0.0.1:8002/api/runs/$RUN_ID/plan/actions \
  -H 'Content-Type: application/json' \
  -d '{"plan_id":"'$PLAN_ID'","version":1,"action":"approve","requested_by":"default_user"}'
```

Expected:

- approve succeeds
- execution uses the same bound skill
- the run reaches completion through the existing bridge

Executed approve request:

```bash
curl -s http://127.0.0.1:8002/api/runs/run_919528c65ff44a3f8602e1a4007e2efd/plan/actions \
  -H 'Content-Type: application/json' \
  -d '{"plan_id":"plan_0d78809d9ec84141971856ea60e4df7b","version":1,"action":"approve","requested_by":"default_user"}'
```

Observed:

- approve succeeded without manual rebinding
- the existing execution bridge ran immediately
- the run reached `completed / complete`
- artifact and relation refs were recorded on the same run

### 5. Validate timeline, audit, and checkpoints

```bash
curl -s http://127.0.0.1:8002/api/runs/$RUN_ID
curl -s http://127.0.0.1:8002/api/runs/$RUN_ID/events
curl -s http://127.0.0.1:8002/api/runs/$RUN_ID/audit
```

Expected:

- ordered execution events remain present
- audit includes artifact refs and relation refs
- audit includes checkpoint visibility from the current minimum checkpoint boundary

Observed on the completed happy-path run:

- events included `plan.created`, `skill.selection_succeeded`, `run.skill_bound`, `plan.approved`, `checkpoint.created`, `execution.started`, `execution.step_started`, `execution.step_completed`, `artifact.created`, `audit.relation_recorded`, and `run.completed`
- audit showed `approval_boundary`, `execution_boundary`, and `completion_boundary`
- audit exposed both artifact refs and relation refs

This verified:

- real planner success
- auto skill select / bind success
- approve -> execute success
- `meituan-travel` real hit success
- checkpoint query success

### 6. Validate controlled recovery

Use the existing controlled failure pattern already proven by `006`, then recover through the latest eligible checkpoint:

```bash
curl -s -X POST http://127.0.0.1:8002/api/runs/$RUN_ID/checkpoints/$CHECKPOINT_ID/recover \
  -H 'Content-Type: application/json' \
  -d '{"requested_by":"default_user"}'
```

Expected:

- the latest eligible checkpoint is recoverable
- recovery re-enters the same execution bridge
- no second execution path appears
- recovery remains visible in events and audit

Executed controlled failure + recovery record:

1. Created a second real run:
   - `RUN_ID=run_f380e3706cb04603bdca7848db1ef41f`
   - `PLAN_ID=plan_cd49a6315faa49109d772bf59cbe782d`
   - observed `planner_mode=llm` and auto-bound `skills/default/meituan-travel`
2. Cleared `second_level_skill_id` directly in `workspace/openuniflo.db` before approval to force an execution-bridge blocker.
3. Approved the plan and observed:
   - run transitioned to `failed / complete`
   - failure event was `run.failed`
   - failure checkpoint was `chk_ff5616ca778047ae9cd3c09cb1cb7a67`
   - latest recoverable approval checkpoint was `chk_20e44240e32140cebfd7844b6264faa4`
4. Restored `second_level_skill_id='skills/default/meituan-travel'`.
5. Recovered via:

```bash
curl -s -X POST http://127.0.0.1:8002/api/runs/run_f380e3706cb04603bdca7848db1ef41f/checkpoints/chk_20e44240e32140cebfd7844b6264faa4/recover \
  -H 'Content-Type: application/json' \
  -d '{"requested_by":"default_user"}'
```

Observed after recovery:

- events included `checkpoint.recovery_requested` and `checkpoint.recovered`
- the run re-entered the same execution bridge and emitted `execution.started`, `execution.step_started`, `execution.step_completed`, and `run.completed`
- final state/stage became `completed / complete`
- audit retained the earlier `failure_boundary` plus the recoverable `approval_boundary`, then recorded new `execution_boundary` and `completion_boundary`

This verified:

- recover success
- recovery remained on the same mainline
- no second execution path was introduced

## Acceptance Record To Capture

The final `007` closeout summary must explicitly record:

- real planner success
- auto skill select / bind success
- approve -> execute success
- `meituan-travel` real hit success
- checkpoint query success
- recover success
- any bug found, the minimal fix, the added regression coverage, and the retest result

This acceptance record is now satisfied. The only blocker found in `007` was the stale e2e assertion fixed above; no runtime mainline code fix was required.

## If Real Validation Is Blocked

If required runtime secrets, local skill dependencies, or environment prerequisites are unavailable:

- record the exact blocker
- do not claim full P1 closeout
- keep the regression gate result and documentation work, but mark real acceptance as incomplete
