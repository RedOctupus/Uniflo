# Implementation Plan: Approved Plan Execution Bridge

**Branch**: `003-approved-plan-execution-bridge` | **Date**: 2026-04-22 | **Spec**: [spec.md](./spec.md)  
**Input**: Feature specification from `specs/003-approved-plan-execution-bridge/spec.md`

## Summary

Extend the completed `001-run-plan-event-backend-loop` and `002-real-model-backed-planner` foundation so that approving a current plan triggers one real run-owned execution bridge attempt instead of only changing run state to an execution-looking status. The design keeps `Run` as the only formal execution mainline, adds a narrow execution bridge entry in `modules/orchestration/run/`, reuses existing execution capability through a translator layer, emits the minimum additive execution events and audit references, and preserves current API/CLI/store compatibility and privacy guarantees.

The slice deliberately stays inside the P1 minimum closed loop: `approve` -> bridge attempt -> execution start/progress -> completed or failed. It does not expand into Market, Scheduler, full checkpoint/restore, Memory, Recommendation, self-learning, complete frontend pages, or a multi-agent redesign.

## Technical Context

**Language/Version**: Python 3.12+ with Pydantic shared schemas.  
**Primary Dependencies**: Existing FastAPI service, pytest, `modules/orchestration/run/engine.py`, `modules/audit_trace/store/run_store.py`, `modules/business_logic/services/executor.py`, `modules/orchestration/skill_runtime/tools.py`, existing CLI/API response models.  
**Storage**: Existing SQLite-backed `RunStore` tables for runs, run events, plans, artifact refs, audit relation refs, agent runs, and checkpoints.  
**Testing**: pytest unit, service, API, CLI, privacy, and store tests in `tests/service/`, `tests/audit_trace/`, and targeted `tests/business_logic/` coverage for any new adapter logic.  
**Target Platform**: Local OpenUniflo backend service and developer CLI in the repository workspace.  
**Project Type**: Layered Python backend with shared contracts and thin API/CLI entrypoints.  
**Performance Goals**: Approve-path bridge start should stay interactive for local verification, with terminal success/failure remaining observable through the existing status/event/audit surfaces.  
**Constraints**: No second execution mainline; no route/store/persistence ownership of bridge policy; no rewrite of public semantics back into historical `workflow`; no prompt, key, provider response, stack trace, raw runtime transcript, or unrestricted local path exposure.  
**Scale/Scope**: One current run, one current approved plan, one immediate one-shot execution attempt, bounded execution progress visibility, no recurring orchestration or recovery closure.

## Constitution Check

*GATE: Passed before Phase 0 research. Re-checked after Phase 1 design: Passed.*

- **Product positioning**: Pass. The feature directly advances Uniflo's run-centric goal by turning an approved plan into a usable execution attempt with traceability and governance.
- **Reference boundary**: Pass. Existing workflow-oriented execution capability is adapted as hidden implementation detail only; no external or historical architecture is copied as public business semantics.
- **Spec readiness**: Pass. The spec defines scope, non-goals, user scenarios, run/stage behavior, privacy limits, fallback classes, compatibility boundaries, and measurable validation.
- **Governance-sensitive scope**: Pass with bounded sensitivity. The slice affects cross-module execution, auditability, privacy, and run lifecycle behavior, but the spec already constrains scope and data exposure tightly.
- **Incremental delivery**: Pass. Work cleanly splits into bridge entry, adapter/translator, additive event/schema changes, audit/result references, compatibility work, and focused regression coverage.
- **Validation**: Pass. The plan includes unit/service/API/CLI/privacy/store validation for success, bridge-unavailable, unsupported-plan, and runtime-failure cases.

## Project Structure

### Documentation (this feature)

```text
specs/003-approved-plan-execution-bridge/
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
│   ├── run/
│   │   ├── engine.py
│   │   ├── execution_bridge.py                # new run-owned bridge entry
│   │   └── execution_bridge_types.py          # optional narrow bridge DTOs if needed
│   ├── workflow/
│   │   └── runner.py                          # reused only behind adapters when needed
│   └── skill_runtime/
│       └── tools.py
├── business_logic/
│   └── services/
│       ├── executor.py
│       └── approved_plan_executor.py          # new adapter/translator, if required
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
│   └── test_approved_plan_executor.py         # new if adapter added
└── service/
    ├── test_run_plan_actions.py
    ├── test_run_plan_api.py
    ├── test_run_plan_cli.py
    ├── test_run_timeline_audit_api.py
    └── test_run_plan_privacy.py
```

**Structure Decision**: Keep the feature entirely in the existing layered Python backend. The bridge entry belongs in `modules/orchestration/run/` because that layer already owns run lifecycle and plan-action orchestration. Any translator needed to reuse lower-level execution capability belongs in `modules/business_logic/services/` and must stay adapter-only. API/CLI/store changes remain compatibility and persistence work only.

## Implementation Strategy

Current state:

- `RunEngine.apply_plan_action(... approve ...)` only marks the plan approved, transitions the run to `running/subagent_execute`, and emits `plan.approved`.
- No bridge object currently attempts actual execution, no additive execution events exist, and no result artifact/relation path is attached to approval.
- Existing execution capability exists elsewhere in the repository, but its public semantics are still more workflow-oriented than run-centric.

Target design:

- `RunEngine.apply_plan_action(... approve ...)` remains the approve entry but delegates immediately to a new run-owned bridge component after approval validation and plan-status mutation.
- The bridge entry will live in `modules/orchestration/run/execution_bridge.py` and own:
  - bridge start decision
  - run state/stage transitions around execution
  - additive execution event emission
  - mapping adapter results into run/artifact/relation persistence
  - bounded failure classification
- A narrow adapter/translator layer may be added in `modules/business_logic/services/approved_plan_executor.py` only if direct reuse of existing executor primitives would otherwise leak workflow semantics into `RunEngine`.
- Existing workflow-oriented or skill-runtime execution capability may be reused behind the adapter, but only as an implementation detail. Public API/CLI/event/audit semantics remain run-centric.

Bridge scope decision:

- The minimum supported execution range is one approved plan into one immediate one-shot execution attempt.
- The bridge may project execution progress onto bridge-owned steps or approved-plan step ids, but it does not need to execute the full approved plan graph one step at a time.
- When the approved plan cannot be mapped safely to this range, the bridge returns an explicit `unsupported_plan` failure path rather than silently hanging or opening a second orchestration path.

Approve-path code changes:

1. `modules/orchestration/run/engine.py`
   - Replace the current direct `running/subagent_execute` handoff in the approve branch.
   - Keep validation and `plan.action_requested` emission in `RunEngine`.
   - Delegate to `ApprovedPlanExecutionBridge.start(...)` after marking the plan approved.
   - Handle returned success/failure outcome and continue returning the existing `PlanActionResponse` shape.
2. `modules/orchestration/run/execution_bridge.py`
   - New run-owned bridge entry and bridge policy owner.
3. `modules/business_logic/services/approved_plan_executor.py`
   - Optional adapter/translator that invokes existing execution primitives and returns safe bridge results.
4. `shared/schemas/run.py`
   - Additive execution event enum values and optional bounded failure-category enum only.
5. `modules/audit_trace/store/run_store.py`
   - Persistence support for additive events and any safe artifact/relation refs created by the bridge.
6. `modules/orchestration/api/api.py` and `modules/orchestration/api/run_service.py`
   - No policy changes; only compatibility-safe serialization and regression verification if new optional fields or statuses appear.
7. `apps/workflow_cli/main.py`
   - No new public command shape; only compatibility verification as approve-path semantics become real.

Run lifecycle strategy:

- Validation still begins from `waiting_input/plan_build`.
- Approval first changes `Plan.status` to `approved`.
- If the bridge starts successfully:
  - transition `Run` to `running/subagent_execute`
  - emit `run.state_changed`, `run.stage_changed`, and `execution.started`
- During bridge-owned execution:
  - stay `running/subagent_execute`
  - emit bounded `execution.step_started`, `execution.step_completed`, and `execution.step_failed`
- On success:
  - persist safe result references
  - emit `artifact.created` and `audit.relation_recorded` as applicable
  - transition run to `completed/done`
  - emit existing `run.completed`
- On pre-start bridge failure:
  - transition directly from confirmation state to `failed/done`
  - emit bounded execution failure event and existing `run.failed`
- On runtime failure after start:
  - transition from `running/subagent_execute` to `failed/done`
  - emit bounded execution failure event and existing `run.failed`

## Milestones / Workstreams

### Workstream 1 - Run-Owned Bridge Entry

Scope:

- Add `ApprovedPlanExecutionBridge` under `modules/orchestration/run/`.
- Keep `RunEngine` as the public approve/reject/replan entry.
- Move approve-path bridge policy out of the current direct handoff logic and into the bridge.

Validation:

- Service tests prove `approve` now triggers a bridge attempt instead of only changing status.
- Existing reject and replan tests continue to pass unchanged or with additive assertions only.

### Workstream 2 - Execution Adapter / Translator

Scope:

- Add a narrow adapter layer only if needed to translate approved-plan bridge input into existing execution capability.
- Reuse current executor/runtime capability without exposing workflow-native output shapes or trace payloads.
- Support the minimum one-shot execution range only.

Validation:

- Unit tests cover adapter success, unsupported-plan, and runtime-failure translation.
- Bridge tests confirm no public workflow semantics leak into results.

### Workstream 3 - State Transition and Event Model Expansion

Scope:

- Extend `RunEventType` additively with execution start and bounded step-progress events.
- Update run transition guardrails to support success and failure outcomes after approval.
- Emit terminal `run.completed` / `run.failed` consistently.

Validation:

- Store and service tests verify new event ordering and transition legality.
- API and CLI regression tests confirm event arrays remain shape-compatible and ordered.

### Workstream 4 - Audit / Artifact / Relation Persistence

Scope:

- Persist safe result `ArtifactRef` entries when the bridge produces outputs.
- Persist additive `AuditRelationRef` entries for produced artifacts and safe skill usage where available.
- Keep audit summary response shape unchanged.

Validation:

- Audit API tests confirm arrays remain present and additive refs appear when expected.
- Privacy tests confirm no raw result body, prompt, secret, stack trace, or unrestricted local path leaks.

### Workstream 5 - Compatibility and Regression Hardening

Scope:

- Keep API route and CLI output shapes unchanged.
- Extend existing approve/status/events/audit tests for bridge success and failure semantics.
- Re-run planner compatibility and privacy regressions from `002`.

Validation:

- Existing `POST /api/runs` and replan flows remain compatible.
- Existing CLI command family remains compatible.
- No new required frontend work is introduced.

## Dependency Order

1. Confirm current approve-path behavior and the exact internal run transition guardrails in `modules/orchestration/run/engine.py`.
2. Add additive shared event enum values and any bounded failure-category enum in `shared/schemas/run.py`.
3. Add the run-owned bridge entry in `modules/orchestration/run/execution_bridge.py`.
4. Add or refine the adapter/translator that reuses existing execution capability without leaking workflow semantics.
5. Integrate the bridge into `RunEngine.apply_plan_action(... approve ...)`.
6. Add execution start/progress/failure/completion event emission.
7. Add artifact and audit relation persistence for successful execution outcomes.
8. Update API/CLI compatibility tests and privacy tests.
9. Update quickstart verification commands and AGENTS plan reference.
10. Run focused regressions, then broader backend regressions.

## Testing Strategy

### Unit / Service Tests

- `tests/service/test_run_plan_actions.py`
  - approve path starts the bridge
  - approve path reaches `running/execute` when bridge starts successfully
  - approve path reaches `failed/complete` when bridge is unavailable
  - approve path reaches `failed/complete` on runtime failure
  - reject and replan remain compatible
- `tests/business_logic/test_approved_plan_executor.py`
  - adapter success translation
  - unsupported-plan translation
  - runtime-failure translation
  - safe summary and failure category redaction

### Store / Audit Tests

- `tests/audit_trace/test_run_plan_event_store.py`
  - additive execution event ordering
  - event sequence monotonicity with new event families
  - artifact/relation persistence for execution outcomes

### API Tests

- `tests/service/test_run_plan_api.py`
  - approve response shape unchanged
  - follow-up status/events/audit reflect execution success
  - follow-up status/events/audit reflect bridge-unavailable and runtime-failure cases
- `tests/service/test_run_timeline_audit_api.py`
  - timeline includes additive execution events in order
  - audit summary keeps explicit arrays and includes additive refs where present

### CLI Tests

- `tests/service/test_run_plan_cli.py`
  - create/action/status/plan/events output shapes stay unchanged
  - approve path can be followed by explicit success/failure status checks
  - bridge failure is represented as run state, not as CLI transport failure

### Privacy Tests

- `tests/service/test_run_plan_privacy.py`
  - execution event payloads redact secrets, tokens, local paths, and private runtime context
  - audit summary does not expose raw result body or internal execution transcript
  - failure summaries remain bounded and safe

### Minimal Validation Commands

```bash
.venv/bin/pytest \
  tests/service/test_run_plan_actions.py \
  tests/service/test_run_plan_api.py \
  tests/service/test_run_timeline_audit_api.py \
  tests/service/test_run_plan_cli.py \
  tests/service/test_run_plan_privacy.py \
  tests/audit_trace/test_run_plan_event_store.py \
  -q
```

Broader regression:

```bash
.venv/bin/pytest tests/service tests/audit_trace tests/business_logic -q
```

## Compatibility Guardrails

- Do not change the top-level response envelopes for `POST /api/runs`, `POST /api/runs/{run_id}/plan/actions`, `GET /api/runs/{run_id}`, `GET /api/runs/{run_id}/plan`, `GET /api/runs/{run_id}/events`, or `GET /api/runs/{run_id}/audit`.
- Do not move bridge policy into API handlers, CLI wrappers, stores, or persistence helpers.
- Do not add a new public execution object or route as the primary slice interface.
- Do not remove or reinterpret `planner_mode` and planner fallback semantics from `002`.
- Do not rename public semantics back to historical workflow terminology.
- Keep event payloads additive, small, and safe. Existing consumers must continue to parse ordered events even if they ignore the new event types.
- Use existing `ArtifactRef` and `AuditRelationRef` structures instead of inventing a new audit envelope.

## Deferred Items

- Market integration or published asset execution
- Scheduler-triggered runs, retries, and recurring execution
- Full checkpoint/restore/resume closure
- Exact plan-step graph execution and dependency scheduling
- Runtime replan during execution
- Memory injection, recommendation, feedback, or self-learning
- New frontend pages or timeline visualization redesign
- Multi-agent coordinator/subagent refactor
- Public business semantics under historical `workflow` naming

## Risks

- **Bridge scope drift**: Execution work may expand into a full orchestration rewrite.
  - Mitigation: keep the bridge limited to one-shot approved-plan execution only and reject unsupported plans explicitly.
- **Workflow semantic leakage**: Existing reusable execution code may expose historical workflow-native trace structures.
  - Mitigation: require a translator/adapter boundary and keep public contracts run-centric.
- **Transition mismatch**: Existing run transition guardrails are narrow and may reject new terminal paths.
  - Mitigation: update transition validation first and cover each new path with service tests.
- **Payload privacy regression**: Existing executor/runtime output may contain local paths or sensitive text.
  - Mitigation: centralize redaction/bounding before event and audit persistence and add dedicated privacy regression tests.
- **Compatibility drift**: Approve-path semantics may tempt route or CLI output changes.
  - Mitigation: treat API/CLI shape preservation as a non-negotiable guardrail and lock it with regression tests.

## Project Structure Decision

This feature stays inside the existing layered Python backend and uses the current `Run` mainline as the only formal execution owner. The selected structure is:

- `modules/orchestration/run/` for bridge entry and run lifecycle policy
- `modules/business_logic/services/` for any narrow adapter needed to reuse execution capability
- `modules/audit_trace/store/` for additive persistence only
- `shared/schemas/` for additive event/failure enums only
- existing API/CLI entrypoints for compatibility, not policy

This is the smallest structure that satisfies the spec while preserving run-centric design and preventing workflow-semantic regression.
