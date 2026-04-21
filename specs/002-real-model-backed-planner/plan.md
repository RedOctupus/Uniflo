# Implementation Plan: Real Model Backed Planner

**Branch**: `002-real-model-backed-planner` | **Date**: 2026-04-21 | **Spec**: [spec.md](./spec.md)  
**Input**: Feature specification from `specs/002-real-model-backed-planner/spec.md`

## Summary

Upgrade the existing P1 planner from the current rule/template minimal plan path to a model-backed structured plan generator while preserving the `001-run-plan-event-backend-loop` API, plan-action, event, CLI, and fallback guarantees. The implementation stays backend-first: add a small planner integration boundary inside `modules/business_logic/services/planner.py`, reuse `modules/orchestration/runtime/llm_impl.py` for all model calls, validate model output into the current `Plan` / `PlanStep` contract, and always return the existing minimal plan when model planning is unavailable or unsafe.

The plan deliberately does not change the top-level `POST /api/runs` response shape, does not move prompt construction into route handlers or the run engine, and does not expand into execution, market, scheduler, memory, feedback, recommendation, self-learning, frontend pages, or full skill lifecycle work.

## Technical Context

**Language/Version**: Python 3.12+ for backend services and Pydantic shared schemas; TypeScript/React remains non-gating.  
**Primary Dependencies**: Existing FastAPI service, Pydantic shared models, `modules/orchestration/runtime/llm_impl.py` LLM client, existing config loader, pytest, FastAPI TestClient.  
**Storage**: Existing local SQLite-backed run store and plan persistence from `001`; no new model-output storage table is required.  
**Testing**: pytest unit/service/API tests with fake planner LLM adapters; existing `001` service/API/CLI regression tests remain part of the completion gate.  
**Target Platform**: Local OpenUniflo backend service and developer CLI in the repository workspace.  
**Project Type**: Layered Python backend with API and CLI entrypoints plus shared contracts.  
**Performance Goals**: Model planning should return quickly enough for interactive run creation when configured; tests must not depend on live network calls; fallback must be immediate and deterministic.  
**Constraints**: Backend-first; no frontend gate; preserve `RunCreateResponse(ok, run, plan)`; reuse the existing LLM runtime; keep prompt/provider details out of API and event payloads; preserve rule fallback for missing config, invalid JSON, validation errors, timeouts, and model exceptions.  
**Scale/Scope**: One P1 implementation slice affecting initial plan generation and replan only; one run at a time, one current plan version at a time, no broad planner orchestration refactor.

## Constitution Check

*GATE: Passed before Phase 0 research. Re-check after Phase 1 design: Passed.*

- **Product positioning**: Pass. The feature directly improves Uniflo's ability to turn user intent into a usable structured plan before execution.
- **Reference boundary**: Pass. External planning ideas are only adapted into Uniflo's existing `Run`, `Plan`, `PlanStep`, and `RunEvent` contracts. No DeerFlow/Hermes architecture is copied.
- **Spec readiness**: Pass. The spec defines goal, scope, user scenarios, core workflow, fallback behavior, safety boundaries, replan behavior, and measurable acceptance criteria.
- **Governance-sensitive scope**: Pass with bounded sensitivity. The feature touches model input/output, privacy, audit-safe source markers, and cross-module planner behavior; the design keeps payloads bounded and explicitly excludes deferred domains.
- **Incremental delivery**: Pass. Work splits into planner integration, structured parsing, fallback/source marking, replan reuse, tests, and compatibility docs.
- **Validation**: Pass. Each user scenario has fake-model and no-model validation paths, plus regression checks for the completed `001` backend loop.

## Implementation Strategy

Keep the model planning boundary inside the planner service. `RunEngine` should ask the planner for a `Plan`; it should not build prompts, know provider details, parse raw model JSON, or decide provider behavior. API route handlers should remain thin request/response wrappers and should not import the model runtime.

The implementation introduces the smallest new seam:

- `PlannerService.build_plan(...)`: public planner entrypoint that returns a contract-valid `Plan`.
- `PlannerService.build_minimum_plan(...)`: existing deterministic fallback, retained and used for every degraded path.
- A small model adapter owned by planner code, for example `PlannerLLMClient` or an injectable callable, that wraps `LLM(...).ask(..., stream=False, temperature=0)` from `modules/orchestration/runtime/llm_impl.py`.
- A bounded planner input object derived from `NormalizeService.normalize_task_semantics(user_request)`, optional replan metadata, and safe previous-plan summary.
- A strict parser/validator that converts model JSON into the existing `Plan` / `PlanStep` objects before any persistence or response.

The likely implementation is async at the planner integration boundary because the existing LLM runtime is async. Keep sync fallback helpers intact. Update API/run-engine call sites only as much as needed to await model-backed planning, and preserve any existing sync test helpers by allowing the injected fake planner to return immediately.

Key decisions:

- Do not use `modules/orchestration/planning/planning.py` as the P1 planner path in this slice.
- Do not add route-level prompt assembly.
- Do not add a second OpenAI/provider client.
- Do not store raw model output, full prompts, provider errors, or hidden context.
- Prefer adding a small optional planner source marker to `Plan` and to `plan.created` / `plan.replanned` event payloads. If schema compatibility concerns are found during implementation, event-only source marking is the fallback, but task planning should first try `plan.planner_mode` with values `llm` and `rule_fallback`.

## Workstreams / Milestones

### Milestone 1 - Planner Integration Boundary

Scope:

- Add the planner-owned model-call adapter that uses `modules/orchestration/runtime/llm_impl.py`.
- Read provider/model configuration through the existing config and `LLM` constructor path.
- Detect missing provider/key/configuration before attempting a real model call.
- Keep route handlers and `RunEngine` free of prompt/provider logic.

Validation:

- Unit tests inject fake model success and fake missing configuration without network access.
- Static/code review verifies only planner-owned code imports the LLM runtime for this slice.

### Milestone 2 - Structured Plan Candidate Generation

Scope:

- Convert user task plus normalized semantics into a bounded planner input.
- Define the expected model JSON shape as a candidate plan: summary, steps, risks, and optional notes only.
- Parse JSON, discard wrapper prose, reject empty/partial/non-object responses, and validate with Pydantic `Plan` / `PlanStep`.
- Normalize step identifiers, statuses, dependency references, and lengths so the final plan matches the shared contract.

Validation:

- Fake LLM success returns a task-specific `Plan`.
- Invalid JSON and invalid candidate shape both fall back.
- Candidate plans with zero steps, duplicate step ids, invalid dependencies, or unsafe text fail validation.

### Milestone 3 - Fallback, Safety, and Source Marking

Scope:

- Route all failures back to `PlannerService.build_minimum_plan`.
- Add planner source metadata: `llm` for accepted model output, `rule_fallback` for fallback.
- Add bounded fallback reason categories for internal/audit-safe payloads: `missing_config`, `missing_api_key`, `model_error`, `timeout`, `invalid_json`, `invalid_plan`.
- Redact or omit raw prompts, API keys, provider responses, stack traces, local paths, and chain-of-thought from plan/event/run/audit payloads.

Validation:

- Missing API key fallback.
- Model exception fallback.
- Timeout fallback.
- Sensitive payload regression tests confirm no raw prompt, credentials, local paths, provider stack trace, or hidden reasoning are exposed.

### Milestone 4 - Initial Create Path Integration

Scope:

- Replace the direct `build_minimum_plan` call in `RunEngine.create_run_for_task` with the new planner entrypoint.
- Preserve run creation, plan persistence, `has_plan` audit relation, `plan.created` event, state/stage transition, and `RunCreateResponse(ok, run, plan)`.
- Include only safe planner source metadata in the plan and/or event payload.

Validation:

- `POST /api/runs` fake LLM success returns the same top-level response structure with a more specific plan.
- Existing approve/reject/status/plan/events/audit flows still work with model-backed plans.
- Existing `001` API/CLI tests continue to pass.

### Milestone 5 - Replan Integration

Scope:

- Reuse the same planner entrypoint in `RunEngine.apply_plan_action` for `replan`.
- Include the user replan reason and a bounded previous-plan summary in planner input.
- Do not pass full old plan text, full event history, raw prompt, or unbounded private context into the model.
- Preserve `version + 1`, `supersedes_plan_id`, `superseded_by_plan_id`, audit relation, and `plan.replanned` event semantics.

Validation:

- Replan fake LLM success creates a model-backed replacement plan.
- Replan model failure creates a fallback replacement plan.
- Supersession fields and event ordering match existing `001` expectations.

### Milestone 6 - Compatibility Documentation and Verification

Scope:

- Document API compatibility and planner source fields under this feature's contracts.
- Document local quickstart flows for fallback-only and fake-model validation.
- Keep frontend work limited to compatibility notes.

Validation:

- Backend response-shape tests prove top-level `POST /api/runs` compatibility.
- Frontend compatibility notes explain what can be read later and what does not require frontend changes now.

## Dependency Order

1. Confirm `Plan` / `PlanStep` source marker strategy against `shared/schemas/run.py`.
2. Add planner-owned LLM adapter and injectable fake surface.
3. Add bounded planner input construction from `NormalizeService`.
4. Add JSON parsing and candidate-to-Plan validation.
5. Add fallback categories, source markers, and redaction/bounding tests.
6. Integrate planner entrypoint into initial create path.
7. Integrate the same entrypoint into replan.
8. Add API/service/CLI compatibility tests.
9. Update contracts and quickstart.
10. Run focused planner/API tests, then the existing `001` regression set, then broader backend tests.

## LLM Integration Plan

The planner integration should be implemented as a small adapter in or next to `modules/business_logic/services/planner.py`:

```text
modules/business_logic/services/
├── planner.py                  # Public planner service and fallback path
└── planner_llm.py              # Optional focused adapter/parser helpers if planner.py grows too large
```

Design:

- The adapter imports `LLM` from `modules/orchestration/runtime/llm_impl.py`.
- It instantiates `LLM(config_name="default")` or a planner-specific config name only if that config already exists through the shared config system. If a planner-specific config is introduced, it must still flow through the existing `LLM` class.
- It calls `ask` with `stream=False` and a low temperature suitable for deterministic planning.
- It accepts an injectable fake client or callable for tests, so tests never require live network/model credentials.
- It exposes a planner-facing method such as `generate_plan_json(planner_input) -> str`.

Configuration behavior:

- Missing `config.llm`, missing default model, empty API key for non-local providers, or LLM construction failure maps to `missing_config` or `missing_api_key` fallback.
- Provider-specific errors are caught and mapped to safe fallback categories.
- Route handlers do not read provider/model config.
- `RunEngine` does not know provider/model config and only receives a valid `Plan`.

Why prompt assembly does not belong in route handlers or `RunEngine`:

- Route handlers should preserve API compatibility and validation only.
- `RunEngine` owns run lifecycle, transitions, persistence, and events, not model I/O.
- Planner service already owns task normalization and plan construction, so it is the right place to keep prompt, parsing, validation, and fallback rules cohesive and testable.

## Structured Parsing and Fallback Plan

### Planner Input

Initial planning input contains:

- `task`: bounded original user task.
- `normalized`: output from `NormalizeService.normalize_task_semantics`, including goal, domain, resource needs, constraints, and missing information.
- `mode`: `initial_plan`.
- `contract`: concise instruction to return JSON fields that map to `Plan.summary`, `Plan.steps`, and `Plan.risks`.
- `limits`: maximum step count, maximum title/description length, allowed statuses, and no execution/tool-call instruction.

Replan input additionally contains:

- `mode`: `replan`.
- `reason_summary`: bounded user replan reason.
- `previous_plan_summary`: summary plus compact list of previous step titles only, capped to a small count and length.
- `previous_plan_version` and `previous_plan_id` as identifiers only.

### Expected Model Output

The model should return a JSON object only:

```json
{
  "summary": "Short user-visible plan summary",
  "steps": [
    {
      "title": "Step title",
      "description": "Bounded user-visible description",
      "depends_on": [],
      "assigned_role": "planner",
      "expected_output": "Expected user-visible output"
    }
  ],
  "risks": ["Optional bounded caveat"]
}
```

The parser assigns:

- `plan_id`: generated by backend.
- `run_id`: current run id.
- `version`: caller-provided version.
- `status`: `awaiting_confirmation`.
- `confirmation_required`: `true`.
- `step_id`: generated deterministically as `step_1`, `step_2`, ...
- `status`: `pending` unless a validated allowed status is explicitly accepted.

### Validation

Validation rejects:

- Non-JSON, empty JSON, arrays as root, or JSON with no `steps`.
- More than the allowed step count.
- Empty titles, duplicate generated/conflicting ids, invalid dependency references, invalid statuses, unsafe role values, oversized text fields.
- Content containing prompt echoes, chain-of-thought markers, raw API key-like tokens, unrestricted local paths, stack traces, or provider error text.

### Fallback

Fallback always returns `PlannerService.build_minimum_plan(run_id, user_request)` with:

- `planner_mode`: `rule_fallback`.
- Safe fallback reason category available for event/audit payload if needed.
- No raw model output or exception text in user-facing data.

Accepted model plans use:

- `planner_mode`: `llm`.
- No prompt/model/provider details in user-facing plan data.

## Replan Extension Plan

The replan path should call the same planner entrypoint used by initial planning:

```text
PlannerService.build_plan(
  run_id=run.run_id,
  user_request=request.reason or run.goal or "Replan requested",
  version=plan.version + 1,
  replan_context={
    "previous_plan_id": plan.plan_id,
    "previous_plan_version": plan.version,
    "previous_plan_summary": bounded summary and step titles,
    "reason_summary": bounded reason
  }
)
```

Rules:

- Keep supersession semantics exactly as `001` established.
- The planner returns a valid plan before `save_plan`.
- `RunEngine` still sets `supersedes_plan_id` and store still updates the previous plan's `superseded_by_plan_id`.
- Prompt input contains a compact previous-plan summary, not full old plan JSON, full event history, full user transcript, or raw private context.
- If model planning fails during replan, the replacement plan is still created through rule fallback with version and supersession intact.

## Testing Strategy

### Unit / Planner Tests

- Fake LLM success returns task-specific `Plan` with `planner_mode=llm`.
- Fake LLM invalid JSON returns fallback `Plan` with `planner_mode=rule_fallback`.
- Fake LLM structurally invalid JSON returns fallback.
- Fake model exception returns fallback.
- Missing API key/config returns fallback without attempting network.
- Timeout maps to fallback.
- Parser rejects zero steps, invalid dependency refs, oversized fields, unsafe text, and chain-of-thought/prompt echoes.
- Fallback path still produces the existing minimal plan shape.

### Service / API Tests

- `POST /api/runs` still returns `ok`, `run`, and `plan`.
- Model-backed create path persists latest plan and emits `plan.created` with safe planner source metadata.
- Fallback create path persists latest plan and emits safe fallback metadata.
- Approve/reject work unchanged with model-backed and fallback plans.
- Replan uses fake LLM success and fallback paths while preserving version and supersession.

### Regression Tests

- Existing `001` tests for run creation, plan actions, timeline/audit query, CLI output, and privacy remain green.
- Existing no-model local test path remains green.
- No test requires live LLM credentials.

### Suggested Verification Commands

```text
.venv/bin/pytest tests/business_logic -q
.venv/bin/pytest tests/service/test_run_plan_api.py tests/service/test_run_plan_actions.py -q
.venv/bin/pytest tests/service tests/audit_trace tests/business_logic -q
.venv/bin/pytest tests -q
```

## Compatibility and Rollout Guardrails

- Keep `POST /api/runs` top-level response as `{ "ok": true, "run": ..., "plan": ... }`.
- Do not rename existing plan fields: `plan_id`, `run_id`, `version`, `status`, `summary`, `steps`, `risks`, `confirmation_required`, supersession fields, timestamps.
- Add planner source as a backward-compatible optional plan field or safe event payload; do not require frontend changes.
- Existing clients that ignore unknown plan fields should continue to work.
- If response strictness becomes a risk, prefer event-only source marking for this slice and document the future frontend field in contracts.
- Do not expose full prompts, model names, provider URLs, API keys, raw provider responses, stack traces, local paths, or chain-of-thought.
- Keep live-model behavior optional; fallback must be the default safe behavior for missing local credentials.
- Keep the old minimal planner function available and tested.
- Do not introduce new route names for the primary create/replan flow.
- Do not modify market, scheduler, memory, feedback, recommendation, self-learning, or frontend packages.

## Frontend Compatibility

No frontend implementation is required in this slice.

Future frontend consumers can use:

- `plan.planner_mode` if implemented on `Plan`.
- `plan.created` or `plan.replanned` event payload source metadata if source marking remains event-only.
- Existing `Plan.summary`, `Plan.steps`, `Plan.risks`, `Plan.status`, and `Plan.version` fields exactly as before.

Current frontend does not need:

- New pages.
- Prompt display.
- Provider/model details.
- Planner debug panels.
- Changes to approve/reject/replan UI assumptions.

## Deferred Items

- Plan execution.
- Skill reuse / skill creation lifecycle.
- Market publish/install/governance.
- Scheduler, recovery, recurring jobs, or scheduled history.
- Memory, feedback, recommendation, personalization, or self-learning.
- Frontend page implementation.
- Full prompt visualization or prompt debugging.
- Multi-provider comparison, routing, benchmarking, ranking, or optimization.
- Large-scale planner orchestration or role/subagent protocol refactor.
- Replacing current P1 planner with legacy `modules/orchestration/planning/planning.py`.

## Risks

- **Async boundary churn**: The LLM runtime is async while current run planning is mostly sync. Guardrail: keep async changes narrow, retain sync fallback helpers, and update API/CLI callers deliberately.
- **Response-shape drift**: Adding source metadata to `Plan` may affect strict clients/tests. Guardrail: preserve top-level response and required fields; use optional field or event payload with tests.
- **Model output instability**: LLM output may include prose or invalid JSON. Guardrail: strict parser, Pydantic validation, and fallback.
- **Secret or prompt leakage**: Model inputs/outputs may contain sensitive data. Guardrail: do not store raw prompts/responses and add redaction/non-disclosure tests.
- **Over-expansion into orchestration**: Better plans may tempt execution or skill lifecycle work. Guardrail: stop at plan-confirmation boundary.
- **Provider configuration variance**: Local developers may lack keys or network. Guardrail: missing config is a first-class fallback case and tests use fake clients.

## Project Structure

### Documentation (this feature)

```text
specs/002-real-model-backed-planner/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── api.md
│   ├── planner.md
│   └── frontend-compatibility.md
└── tasks.md
```

### Source Code (repository root)

```text
modules/
├── business_logic/
│   └── services/
│       ├── planner.py              # Existing planner service; add public model-backed entrypoint and fallback orchestration
│       └── planner_llm.py          # Optional focused adapter/parser module if needed to keep planner.py small
├── orchestration/
│   ├── runtime/
│   │   └── llm_impl.py             # Existing LLM runtime; reuse only, do not duplicate
│   ├── run/
│   │   └── engine.py               # Swap direct minimal planner calls for planner entrypoint; preserve lifecycle semantics
│   └── api/
│       ├── api.py                  # Preserve route surface and response structure
│       └── models.py               # Preserve RunCreateResponse top-level shape

shared/
└── schemas/
    └── run.py                      # Optional planner source marker on Plan if chosen

tests/
├── business_logic/
│   └── test_planner_llm.py         # Fake model, parser, fallback, source marker tests
└── service/
    ├── test_run_plan_api.py        # Existing API compatibility plus model/fallback assertions
    ├── test_run_plan_actions.py    # Replan and action compatibility
    └── test_run_plan_privacy.py    # No sensitive planner payload leakage
```

**Structure Decision**: Use the existing layered backend. New work belongs in `modules/business_logic/services/` for planner behavior, with minimal call-site changes in `modules/orchestration/run/engine.py` and optional schema metadata in `shared/schemas/run.py`. No new frontend package, model gateway, platform service, or deferred domain module is introduced.

## Complexity Tracking

No constitution violations require justification. The plan stays within the existing backend layers and P1 planning scope.

