# Quickstart: Real Model Backed Planner

## Goal

Verify that `POST /api/runs` keeps the existing response shape while planner output can come from either a fake/model-backed path or the deterministic rule fallback.

## Local Test Verification

Run focused backend tests first:

```bash
.venv/bin/pytest tests/service/test_run_plan_frontend_compat.py tests/service/test_run_plan_cli.py tests/service/test_run_plan_e2e_api.py -q
.venv/bin/pytest tests/business_logic/test_planner_llm.py tests/service/test_run_plan_api.py tests/service/test_run_plan_actions.py tests/service/test_run_timeline_audit_api.py -q
```

Run the existing backend loop regression set:

```bash
.venv/bin/pytest tests/service tests/audit_trace tests/business_logic -q
```

Run the full suite before completion:

```bash
.venv/bin/pytest tests -q
```

## Manual API Shape Check

Start the API:

```bash
.venv/bin/python apps/api/main.py --host 127.0.0.1 --port 8001
```

Create a run:

```bash
curl -s http://127.0.0.1:8001/api/runs \
  -H 'Content-Type: application/json' \
  -d '{"task":"帮我规划一个三天上海亲子旅行，包含美食和博物馆","owner_id":"default_user","source":"api","target_type":"prompt"}'
```

Expected:

- Response includes `ok`, `run`, and `plan`.
- `plan` is valid even without a live model key.
- If model planning is available and accepted, `plan.planner_mode` is `llm`.
- If model planning is unavailable or unsafe, `plan.planner_mode` is `rule_fallback`.
- `plan.planner_fallback_reason` is only populated for fallback categories such as `timeout` or `invalid_json`.
- No prompt, key, provider response, stack trace, local path, or chain-of-thought is exposed.

## Replan Shape Check

Use the returned `run_id`, `plan_id`, and `version`:

```bash
curl -s http://127.0.0.1:8001/api/runs/$RUN_ID/plan/actions \
  -H 'Content-Type: application/json' \
  -d '{"plan_id":"'$PLAN_ID'","version":1,"action":"replan","reason":"更适合带幼儿同行，减少奔波","requested_by":"default_user"}'
```

Expected:

- Response still includes `ok`, `run`, `plan`, and `event`.
- New plan version is previous version plus one.
- Supersession traceability remains intact.
- Model-backed and fallback behavior use the same compatibility rules.
- `plan.replanned` event payload may repeat only safe markers: `planner_mode` and `planner_fallback_reason`.

## Regression Notes

- Focused compatibility/regression target:
  - `tests/service/test_run_plan_frontend_compat.py`
  - `tests/service/test_run_plan_cli.py`
  - `tests/service/test_run_plan_e2e_api.py`
- Broader regression target:
  - `tests/service`
  - `tests/audit_trace`
  - `tests/business_logic`
- Full completion gate remains `tests -q`.

## Recorded Results

- Focused compatibility/regression:
  - `.venv/bin/pytest tests/service/test_run_plan_frontend_compat.py tests/service/test_run_plan_cli.py tests/service/test_run_plan_e2e_api.py tests/business_logic/test_planner_llm.py tests/service/test_run_plan_api.py tests/service/test_run_plan_actions.py tests/service/test_run_timeline_audit_api.py -q`
  - Result: `53 passed`
- Focused planner and run-path regression:
  - `.venv/bin/pytest tests/business_logic/test_planner_llm.py tests/service/test_run_plan_api.py tests/service/test_run_plan_actions.py tests/service/test_run_timeline_audit_api.py -q`
  - Result: existing targeted suite remained green before compatibility closeout.
- Broader regression:
  - `.venv/bin/pytest tests/business_logic -q`
  - Result: `32 passed`
  - `.venv/bin/pytest tests/service tests/audit_trace tests/business_logic -q`
  - Result: `101 passed, 1 warning`
- Full suite:
  - `.venv/bin/pytest tests -q`
  - Result: not fully green due one unrelated collection error in `tests/test_run_kernel_phase_4.py`
  - Error: `ImportError: cannot import name 'extract_dependencies_from_traces' from modules.orchestration.api.api`
  - Assessment: outside the scope of `002-real-model-backed-planner` compatibility/regression work.

## Completion Gate Review

- Deferred-scope leakage review:
  - Reviewed `modules/business_logic/services/planner.py`
  - Reviewed `modules/business_logic/services/planner_llm.py`
  - Reviewed `modules/orchestration/run/engine.py`
  - Reviewed the `/api/runs` and `/api/runs/{run_id}/plan/actions` path in `modules/orchestration/api/api.py`
  - Conclusion: current feature changes stay within planner generation, fallback, replan, and safe source metadata. No new execution, market, scheduler, memory, feedback, recommendation, self-learning, skill lifecycle, UI, or legacy planning-module migration behavior was introduced into the planner path.
- Planner boundary review:
  - `api.py` route handlers for `/api/runs` and `/api/runs/{run_id}/plan/actions` delegate directly to `RunEngine` and do not build planner prompts.
  - `RunEngine` delegates plan generation to `PlannerService.build_plan(...)` for both create and replan and does not instantiate `LLM` directly.
  - Prompt construction and model invocation remain isolated in `modules/business_logic/services/planner_llm.py`.
  - Replan payload now includes only bounded safe fields: `replan_reason_summary`, `previous_plan_id`, `previous_plan_version`, and `previous_plan_summary`.
- Compatibility closeout:
  - `POST /api/runs` top-level shape remains `ok/run/plan`.
  - Replan top-level shape remains `ok/run/plan/event`.
  - CLI create/status/plan/events output remains stable.
  - Frontend compatibility contract remains satisfied through optional safe markers only.
