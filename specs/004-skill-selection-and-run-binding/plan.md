# Implementation Plan: Skill Selection and Run Binding

**Branch**: `004-skill-selection-and-run-binding` | **Date**: 2026-04-22 | **Spec**: [spec.md](./spec.md)  
**Input**: Feature specification from `specs/004-skill-selection-and-run-binding/spec.md`

## Summary

Extend the completed `001-run-plan-event-backend-loop`, `002-real-model-backed-planner`, and `003-approved-plan-execution-bridge` baseline by adding one run-owned pre-execution selector that automatically chooses at most one reusable skill for the current run and binds it to `run.second_level_skill_id` before approval enters the `003` bridge. The design keeps `Run` as the only public execution mainline, places skill-selection policy under `modules/business_logic/services/` with lifecycle ownership in `modules/orchestration/run/`, reuses existing normalized semantics and local skill manifests, emits only additive bounded events and audit references, and preserves API/CLI/store compatibility.

The slice is deliberately constrained to the minimum P1 closed loop:

- create or replan run
- materialize current plan
- run single-skill selection
- bind one skill or record one explicit unbound failure class
- approve current plan
- let `003` bridge reuse the bound skill directly

It does not expand into multi-skill composition, full skill graphs, scheduler, checkpoint/recovery, memory, recommendation, self-learning, full frontend pages, or a multi-agent redesign.

## Technical Context

**Language/Version**: Python 3.12+ with Pydantic shared schemas.  
**Primary Dependencies**: Existing FastAPI service, pytest, `modules/orchestration/run/engine.py`, `modules/business_logic/services/planner.py`, `modules/business_logic/services/normalize.py`, `modules/business_logic/services/skill_router.py`, `modules/data_ingest/public_api.py`, `modules/audit_trace/store/run_store.py`, existing API/CLI service layers.  
**Storage**: Existing SQLite-backed `RunStore` tables for runs, plans, run events, artifact refs, and audit relation refs.  
**Testing**: pytest unit, service, API, CLI, privacy, and store regressions under `tests/business_logic/`, `tests/service/`, and `tests/audit_trace/`.  
**Target Platform**: Local OpenUniflo backend service and developer CLI in the repository workspace.  
**Project Type**: Layered Python backend with shared contracts and thin API/CLI entrypoints.  
**Performance Goals**: Skill selection should complete within the existing interactive create/replan path and remain fast enough for local plan confirmation workflows.  
**Constraints**: No second execution mainline; no new public workflow semantic owner; no policy in routes/CLI/store/persistence; no prompt, provider output, secret, stack trace, or unrestricted path leakage; additive-only compatibility on current run-plan-event surfaces.  
**Scale/Scope**: One current run, one current plan version, one local manifest pool, one selected skill at most, or one explicit unbound failure class.

## Constitution Check

*GATE: Passed before Phase 0 research. Re-checked after Phase 1 design: Passed.*

- **Product positioning**: Pass. The feature directly supports Uniflo's run-centric goal by converting confirmed intent and plan state into one auditable reusable-skill binding that later execution can consume.
- **Reference boundary**: Pass. Existing `workflow`-era routing and manifest logic are adapted only as implementation detail; the public business semantic remains run-centric and Uniflo-specific.
- **Spec readiness**: Pass. The spec defines goal, scope, scenarios, selector stage, module ownership, failure classes, compatibility rules, and independent validation outcomes.
- **Governance-sensitive scope**: Pass with bounded sensitivity. The slice affects cross-module orchestration, auditability, and execution readiness, but the spec already constrains privacy, failure behavior, and non-goals.
- **Incremental delivery**: Pass. Work splits cleanly into selector policy, lifecycle integration, additive schema/event work, compatibility adaptation, and focused tests.
- **Validation**: Pass. The plan includes unit, service, API, CLI, privacy, and store verification for success, no-match, ambiguity, unsupported, and bridge-reuse paths.

## Project Structure

### Documentation (this feature)

```text
specs/004-skill-selection-and-run-binding/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── api.md
│   └── cli.md
└── tasks.md
```

### Source Code (repository root)

```text
apps/
├── api/main.py
└── workflow_cli/main.py

modules/
├── orchestration/
│   ├── api/
│   │   ├── api.py
│   │   └── run_service.py
│   └── run/
│       ├── engine.py
│       ├── execution_bridge.py
│       ├── skill_selector.py                 # new run-owned lifecycle adapter
│       └── skill_selector_types.py           # optional narrow selector DTOs
├── business_logic/
│   ├── models/
│   │   └── skill_route.py
│   └── services/
│       ├── planner.py
│       ├── normalize.py
│       ├── skill_router.py
│       └── run_skill_selector.py            # new selector policy owner
├── data_ingest/
│   └── public_api.py
└── audit_trace/
    └── store/
        └── run_store.py

shared/
└── schemas/
    └── run.py

tests/
├── audit_trace/
│   └── test_run_plan_event_store.py
├── business_logic/
│   ├── test_run_skill_selector.py
│   └── test_skill_router.py
└── service/
    ├── test_run_plan_actions.py
    ├── test_run_plan_api.py
    ├── test_run_plan_cli.py
    ├── test_run_plan_privacy.py
    └── test_run_timeline_audit_api.py
```

**Structure Decision**: Keep lifecycle timing and run mutation in `modules/orchestration/run/`, because that layer already owns create/replan/approve transitions. Put actual selection policy in `modules/business_logic/services/`, because ranking, ambiguity handling, and unsupported classification are business decisions. Keep API/CLI/store/persistence changes strictly additive and non-policy-bearing.

## Implementation Strategy

Current repository state:

- `RunEngine.create_run_for_task(...)` builds a run, creates a plan, stores audit relation refs, and leaves the run in `waiting_input/plan_build`.
- `PlannerService.plan(...)` and `NormalizeService.normalize_task_semantics(...)` already provide bounded semantic inputs such as `goal`, `domain`, `resource_needs`, `constraints`, and `missing_info`.
- `SkillRouterService.route(...)` can already rank manifest candidates, but it is still a generic router and does not own run lifecycle timing, binding semantics, ambiguity thresholds, or run/audit persistence.
- `003` bridge logic in `ApprovedPlanExecutor._resolve_skill_id(...)` currently depends on `run.second_level_skill_id` or a single `used_skills` fallback.
- Store and schema layers already persist `run.second_level_skill_id` and additive run events and audit refs.

Target design:

- Skill auto-selection happens after a current plan is created or replanned and before the run returns to the user for approval, while the run remains in `waiting_input/plan_build`.
- `RunEngine` triggers selection during the same plan materialization path that already exists for initial planning and replanning.
- A new run-owned lifecycle adapter in `modules/orchestration/run/skill_selector.py` will coordinate selection timing, binding application, event emission, and audit persistence.
- A new policy service in `modules/business_logic/services/run_skill_selector.py` will build selector input, query manifests through `modules.data_ingest.public_api.list_skill_manifests`, reuse or extend `SkillRouterService`, and return one bounded selector result.
- When there is one clear executable match, the selector writes `run.second_level_skill_id` and records selector success metadata.
- When there is no valid binding, the selector does not mutate the run into a fake execution state; it records one bounded selector failure class and keeps the run in confirmation.
- `003` remains unchanged as the execution owner except for consuming the latest bound skill and recognizing when a current run has no valid selection result.

Selector timing decision:

- Initial plan path: immediately after `plan.created` and before returning the created run+plan payload.
- Replan path: immediately after the new plan version is stored and before returning the replanned run+plan payload.
- Approve path: no new selection policy should be decided inside approval unless the implementation is only validating that the current plan version already has a valid binding outcome. Approval remains a consumer of the selector result, not its policy owner.

Minimal selector input decision:

- `run.goal`
- current `Plan.summary`
- current ordered `Plan.steps`
- normalized semantics from `PlannerService.plan(...)` / `NormalizeService.normalize_task_semantics(...)`
- planner source context that is already safe and bounded, such as `planner_mode` and fallback markers
- bounded `Run.shared_context`, including `goal`, `confirmed_facts`, `used_skills`, `used_tools`, and `data_ingest_sources`

Bounded failure category strategy:

- Add a new selector-bounded classification separate from `003` execution-bridge failure categories:
  - `no_skill_match`
  - `ambiguous_skill_match`
  - `unsupported_for_execution`
- These categories are selector outputs, not runtime exceptions.
- They must be represented through additive optional fields or event payload values and must remain short, safe, and audit-friendly.
- They should not replace `ExecutionBridgeFailureCategory`; they explain pre-bridge binding outcomes.

Field writeback strategy:

1. On selector success:
   - write `run.second_level_skill_id`
   - keep run state/stage at `waiting_input/plan_build`
   - append additive selector success event(s)
   - write additive relation ref(s) such as `uses_skill` when safe
2. On selector failure:
   - clear or leave unset `run.second_level_skill_id`
   - append additive selector failure event(s) with one bounded category
   - optionally write bounded audit relation or artifact summary refs only if they improve explanation without altering response shape

`003` bridge integration decision:

- `ApprovedPlanExecutor._resolve_skill_id(...)` should continue to use `run.second_level_skill_id` as the authoritative bound-skill source.
- The bridge should no longer rely on manual setup in normal cases because `004` guarantees that initial and replanned runs already attempted binding.
- If approval occurs with no valid binding for the current plan version, the bridge should fail in a bounded, auditable way by consuming the selector outcome instead of inventing new policy.

Why not multi-skill assembly now:

- Existing `003` bridge executes one selected skill through one existing executor path.
- Multi-skill assembly would require new plan-to-step orchestration semantics, candidate graphs, dependency handling, and richer failure behavior that would effectively create a new orchestration layer.
- That would violate the current P1 boundary and blur ownership between planning, binding, and execution.

Shared schema strategy:

- Additive updates are acceptable only where current contracts cannot safely express selector outcomes.
- Keep current public run state/stage semantics unchanged.
- Keep current API route shapes unchanged.
- Do not rename or reinterpret execution-bridge enums into selector categories.
- Prefer additive run event types and optional payload fields over a new top-level response object.

## Milestones / Workstreams

### Workstream 1 - Selector Policy and Bounded Result Model

Scope:

- Add a bounded selector result model under business-logic ownership.
- Reuse current normalized semantics and extend `SkillRouterService` only as needed for clear single-skill success, ambiguity, and unsupported classification.
- Define the minimum selection thresholds and tie-handling rules.

Validation:

- Unit tests prove one clear match, no match, ambiguity, inactive candidate rejection, and unsupported-for-execution classification.

### Workstream 2 - Run Lifecycle Integration and Binding Writeback

Scope:

- Add a run-owned selector adapter inside `modules/orchestration/run/`.
- Invoke selection on initial plan creation and replan completion, while the run remains in confirmation.
- Write or clear `run.second_level_skill_id` deterministically per current plan version.

Validation:

- Service tests prove create/replan paths now produce either a bound skill or one explicit selector outcome without changing confirmation semantics.

### Workstream 3 - Additive Events and Audit Persistence

Scope:

- Add additive selector event types and bounded payload fields.
- Persist safe selector-related audit relation refs when useful, especially `uses_skill` for successful binding.
- Keep event ordering and audit response envelopes unchanged.

Validation:

- Store and API tests verify ordered selector events, safe payloads, and additive relation refs without envelope drift.

### Workstream 4 - Approve Bridge Reuse and Compatibility Hardening

Scope:

- Ensure `003` bridge reuses the run-bound skill directly.
- Keep API, CLI, and status/plan/events/audit shapes unchanged.
- Ensure failed selector states remain explicit and auditable when approval occurs.

Validation:

- Service/API/CLI tests prove approve-path reuse of successful binding and bounded failure behavior for unbound outcomes.

## Dependency Order

1. Confirm current create/replan/approve lifecycle behavior in `modules/orchestration/run/engine.py`.
2. Add additive selector result types and any optional shared schema changes needed for event payloads.
3. Implement selector policy service in `modules/business_logic/services/`.
4. Add run-owned selector adapter in `modules/orchestration/run/`.
5. Integrate selector invocation into initial plan creation and replan completion paths.
6. Add writeback rules for `run.second_level_skill_id` and any current-plan-version invalidation behavior.
7. Add additive selector event emission and bounded audit relation persistence.
8. Tighten `003` bridge reuse expectations around the bound-skill source.
9. Extend unit, service, API, CLI, privacy, and store tests.
10. Update quickstart verification and `AGENTS.md` plan reference.

## Testing Strategy

### Unit / Business Logic Tests

- `tests/business_logic/test_run_skill_selector.py`
  - one clear active executable skill binds successfully
  - empty or below-threshold candidate set returns `no_skill_match`
  - materially tied candidate set returns `ambiguous_skill_match`
  - plan or semantics outside single-skill boundary returns `unsupported_for_execution`
  - selector explanation remains bounded and privacy-safe

### Service Tests

- `tests/service/test_run_plan_actions.py`
  - create path auto-binds one skill before approval
  - replan path recomputes binding for the new plan version
  - approve path reuses existing binding without manual mutation
  - unbound selector outcomes remain explicit and auditable on approve

### API Tests

- `tests/service/test_run_plan_api.py`
  - `POST /api/runs` envelope remains unchanged while reflecting additive selector results
  - `GET /api/runs/{run_id}` returns compatible run shape with bound skill reflected through existing fields
  - `GET /api/runs/{run_id}/events` includes additive selector events in order
  - `GET /api/runs/{run_id}/audit` includes additive selector relation refs when expected

### CLI Tests

- `tests/service/test_run_plan_cli.py`
  - `run-plan create` output remains unchanged while selector side effects are queryable later
  - `run-plan plan`, `status`, and `events` remain compatible with additive selector visibility
  - approve path reuses existing bound skill without CLI-side policy logic

### Store / Audit Tests

- `tests/audit_trace/test_run_plan_event_store.py`
  - additive selector events persist and sort deterministically
  - selector-related relation refs remain queryable and shape-compatible
  - no collision with existing execution bridge event ordering

### Privacy Tests

- `tests/service/test_run_plan_privacy.py`
  - selector explanations redact paths, tokens, and unsafe internals
  - audit refs do not expose raw planner/provider content
  - ambiguity and unsupported summaries remain bounded

### Minimal Validation Commands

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

Broader regression:

```bash
.venv/bin/pytest tests/business_logic tests/service tests/audit_trace -q
```

## Compatibility Guardrails

- Do not add a new public route or CLI command as the main interface for skill selection.
- Do not put selector policy into API handlers, CLI wrappers, store helpers, or persistence adapters.
- Do not add a second execution mainline or bypass `Run` as the public execution owner.
- Do not rewrite new selector business semantics back into historical `workflow` terminology.
- Keep `003` as the owner of approve-to-execution bridging; `004` only prepares input for it.
- Keep shared schema changes additive and optional. Existing consumers must continue to parse current envelopes and ignore unknown additive data safely.
- Keep selector payloads bounded and safe. No prompts, provider outputs, secrets, raw stack traces, or unrestricted local paths.

## Deferred Items

- Multi-skill automatic composition or skill-chain assembly
- Full skill graph orchestration and plan-step dependency execution
- Scheduler-triggered selection and binding refresh
- Checkpoint/restore, retry, or recovery semantics for selector state
- Market search/install/governance expansion
- Memory, recommendation, feedback, or self-learning behavior
- Full frontend selector pages or explanation UIs
- Multi-agent refactors or coordinator/subagent redesign
- Broader skill lifecycle governance beyond the minimum binding and audit references needed here

## Risks

- **Scope drift into orchestration rewrite**: single-skill selection could expand into multi-skill planning.
  - Mitigation: keep the selector contract binary: bind one skill or emit one explicit unbound category.
- **Policy leakage into route/store layers**: convenience edits might push selection decisions into thin adapter layers.
  - Mitigation: keep lifecycle triggering in `modules/orchestration/run/` and policy in `modules/business_logic/services/` only.
- **Ambiguity instability**: small manifest changes could cause silent candidate flipping.
  - Mitigation: define deterministic thresholds and tie handling, and classify unresolved ties as `ambiguous_skill_match`.
- **Bridge coupling regression**: changes in selector timing could break `003` assumptions.
  - Mitigation: preserve `run.second_level_skill_id` as the authoritative bridge input and verify approve-path reuse explicitly.
- **Privacy regression**: selector explanations may leak unsafe semantic text or paths.
  - Mitigation: centralize bounded explanation sanitization and extend privacy regression coverage.

## Project Structure Decision

This slice stays inside the existing layered Python backend and continues to use `Run` as the only formal execution owner. The selected structure is:

- `modules/orchestration/run/` for lifecycle timing, binding application, and selector-to-bridge handoff
- `modules/business_logic/services/` for skill-selection policy, bounded scoring, and ambiguity/unsupported decisions
- `modules/data_ingest/public_api` for manifest access only
- `modules/audit_trace/store/` for additive persistence only
- `shared/schemas/` for additive selector event/payload modeling only
- existing API/CLI entrypoints for compatibility, not policy

This is the smallest structure that satisfies the spec, preserves the `001`-`003` run-centric mainline, and avoids reopening deferred orchestration scope.
