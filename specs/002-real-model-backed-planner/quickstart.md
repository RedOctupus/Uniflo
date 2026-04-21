# Quickstart: Real Model Backed Planner

## Goal

Verify that `POST /api/runs` keeps the existing response shape while planner output can come from either a fake/model-backed path or the deterministic rule fallback.

## Local Test Verification

Run focused backend tests first:

```bash
.venv/bin/pytest tests/business_logic -q
.venv/bin/pytest tests/service/test_run_plan_api.py tests/service/test_run_plan_actions.py -q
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
- If model planning is available and accepted, planner source is `llm`.
- If model planning is unavailable or unsafe, planner source is `rule_fallback`.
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

