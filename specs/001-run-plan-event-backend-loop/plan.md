# Implementation Plan: Run Plan Event Backend Loop

**Branch**: `001-run-plan-event-backend-loop` | **Date**: 2026-04-20 | **Spec**: [spec.md](./spec.md)  
**Input**: Feature specification from `specs/001-run-plan-event-backend-loop/spec.md`

## Summary

Build the smallest backend-first P1 loop where a chat/API task creates a `Run`, generates a structured `Plan`, accepts `approve`, `reject`, and `replan` actions, records ordered `RunEvent` entries, and exposes run/plan/timeline/audit references through API and CLI-verifiable surfaces. The plan deliberately limits frontend work to response-shape compatibility and keeps market, scheduler, memory, recommendation, self-learning, full checkpoint restore, and full skill lifecycle out of scope.

## Technical Context

**Language/Version**: Python 3.12+ for backend and shared schemas; TypeScript/React remains non-gating for this slice.  
**Primary Dependencies**: Existing FastAPI service, Pydantic shared models, SQLite-backed stores, existing orchestration/audit modules, pytest.  
**Storage**: Existing local SQLite store in `workspace/openuniflo.db`, with schema extensions or companion tables for plan/event/audit references as needed.  
**Testing**: pytest unit/service/integration tests, FastAPI TestClient API checks, and CLI smoke validation.  
**Target Platform**: Local OpenUniflo backend service and developer CLI on the repository workspace.  
**Project Type**: Layered Python backend with API and CLI entrypoints plus shared contracts.  
**Performance Goals**: Single-run create/plan/action/query loop should complete quickly enough for local automated tests; event timeline ordering must be deterministic.  
**Constraints**: Backend-first; frontend not gating; no deferred domain expansion; event payloads and references must stay small, structured, private by default, and safe to display; illegal or stale transitions must fail deterministically.  
**Scale/Scope**: One P1 implementation slice covering one run at a time, plan versions for that run, ordered event timeline, and minimal reference placeholders.

## Constitution Check

*GATE: Passed before Phase 0 research. Re-check after Phase 1 design: Passed.*

- **Product positioning**: Pass. The slice directly supports Uniflo's goal by turning user intent into a usable plan with traceable lifecycle and audit records.
- **Reference boundary**: Pass. DeerFlow/Hermes concepts are treated only as adapted P1 ideas already rewritten into Uniflo `Run`, `Plan`, `RunEvent`, and audit contracts. Historical phase documents are not used as scope drivers.
- **Spec readiness**: Pass. The spec defines goal, in/out scope, user scenarios, backend-first workflow, shared contract dependencies, API/CLI validation, edge cases, and measurable acceptance criteria.
- **Governance-sensitive scope**: Pass with bounded sensitivity. The feature affects traceability, audit, privacy, and cross-module contracts, but the spec and this plan keep payloads minimal/private and explicitly defer market, scheduler, memory, recommendation, self-learning, and full checkpoint restore.
- **Incremental delivery**: Pass. Work can be split into shared contracts, run lifecycle, plan control, event/audit query, validation, and frontend compatibility milestones.
- **Validation**: Pass. Each milestone below includes API/CLI or pytest validation and does not require frontend completion.

## Implementation Strategy

Use the current layered backend instead of introducing a new platform subsystem. Stabilize the shared contract objects first, then implement a narrow service path that can be called from API and CLI. Keep the loop synchronous or request/response driven for this slice: create run, generate plan, wait for explicit plan action, and expose state/timeline. Approved plans may stop at an explicit handoff state unless a later task finds an existing minimal execution path that can be reused without broadening scope.

Key strategy decisions:

- Treat `shared/schemas/run.py` as the compatibility base, but align or extend it toward the current P1 contract names from `run_plan_event.md`.
- Add first-class `Plan`, `PlanStep`, `PlanAction`, `RunEvent`, `RunEnvironment`, `Checkpoint`, `ArtifactRef`, and `AuditRelationRef` schema objects where missing.
- Prefer a focused backend service boundary such as a run-plan control service over spreading plan action logic through route handlers.
- Store events with explicit per-run `seq`, not timestamp-only ordering.
- Return explicit empty or unavailable artifact/relation/checkpoint arrays rather than omitting fields.
- Do not require frontend code changes to prove completion.

## Workstreams / Milestones

### Milestone 1 - Shared Contracts Stabilized

Scope:

- Define or align P1 schema objects for `Run`, `Plan`, `PlanStep`, `PlanAction`, `RunEvent`, `Checkpoint`, `RunEnvironment`, `ArtifactRef`, and `AuditRelationRef`.
- Capture enum values from `run_plan_event.md`: `RunState`, `RunStage`, `PlanStatus`, `PlanStepStatus`, `PlanAction`, event types, visibility, artifact type, shareability, checkpoint status/kind, and relation type.
- Preserve compatibility with existing `Run` fields where practical, but expose contract-aligned response shapes for new API/CLI surfaces.

Validation:

- Unit tests instantiate every shared contract object with required fields.
- Tests reject invalid enum values or missing required identifiers.
- Privacy tests verify references carry ids and safe labels rather than raw private content.

### Milestone 2 - Run Creation and Minimal Lifecycle

Scope:

- Add a backend path to create a `Run` from a chat/API/CLI task with `run_id`, owner/source/target, state, stage, timestamps, and optional session/message linkage.
- Define allowed transitions for this slice: created/intake -> planning/plan -> awaiting_confirmation/confirm -> approved handoff or rejected/cancelled -> replanning/plan -> awaiting_confirmation/confirm.
- Reject illegal or stale transitions deterministically.

Validation:

- Service tests create a run and assert required fields.
- Transition tests cover legal path, illegal transition rejection, and single terminal state.
- API or CLI creates a run without invoking frontend.

### Milestone 3 - Plan Generation and Plan Actions

Scope:

- Generate a minimal structured `Plan` from the task and run context, using existing planner normalization where useful.
- Store and return `plan_id`, `run_id`, version, status, summary, ordered steps, risks, and `confirmation_required`.
- Implement `approve`, `reject`, and `replan` actions with validation for `run_id`, `plan_id`, and version.
- Keep `edit` as an explicit deferred/unsupported action with a stable error or placeholder contract.

Validation:

- Unit/service tests validate plan shape, versioning, stale-version rejection, duplicate action behavior, and replan traceability.
- API/CLI can approve, reject, and replan a plan and then query the updated state.

### Milestone 4 - RunEvent Emission and Timeline/Audit Query

Scope:

- Emit `RunEvent` records for run creation, message receipt when applicable, plan creation, state/stage changes, plan action requested, approved, rejected, replanned, and failure cases.
- Persist events with monotonic `seq` per run.
- Add run-centric query responses for status, latest/current plan, ordered events, checkpoint placeholders, artifact refs, and audit relation refs.
- Return explicit empty/unavailable structures when artifact, relation, or checkpoint data is not implemented beyond references.

Validation:

- Event store tests assert strict per-run ordering and sequence-conflict handling.
- Integration tests assert plan action updates both run/plan state and event timeline.
- API/CLI timeline query returns safe display fields and no raw secrets or local-path-only references.

### Milestone 5 - API and CLI Validation Path

Scope:

- Add documented API flow for create task/run, get plan, approve/reject/replan, get run status, get plan, get event timeline, and get minimal audit references.
- Add or extend a CLI path that drives the same service loop and prints identifiers, statuses, plan version, and event sequence.
- Add quickstart validation commands.

Validation:

- FastAPI TestClient integration covers happy path and at least one reject or replan path.
- CLI smoke test covers the same loop without frontend.
- The quickstart can be followed by a developer on a local checkout.

### Milestone 6 - Frontend Compatibility Boundary

Scope:

- Document response shapes future frontend modules can consume: compact run reference, plan control payload, event timeline item, and audit reference arrays.
- No plan-control UI, timeline page, or chat redesign is required.

Validation:

- Contract files in `contracts/` list stable fields and deferred UI behaviors.
- Backend responses contain all fields needed by future `Chat and Run Console`, `Plan Control`, and `Run Timeline and Audit` consumers.

## Dependency Order

1. Shared schema alignment and enum stabilization.
2. Store/service support for run creation, plan persistence, event persistence with `seq`, and minimal references.
3. Run lifecycle and transition validation.
4. Plan generation and plan action service.
5. API routes and CLI command path.
6. Timeline/audit query integration.
7. Unit/service tests, then integration/API tests, then CLI quickstart smoke.
8. Frontend compatibility documentation review.

## Shared Contract Stabilization Plan

- `Run`: expose `run_id`, `session_id`, `owner_id`, `source`, `target_type`, optional `target_id`, `state`, `stage`, optional environment summary, timestamps, optional `parent_run_id`, and safe reference arrays. Map existing `entry_type`, `user_id`, `status`, and stage values deliberately if compatibility adapters are needed.
- `Plan`: introduce a first-class object with `plan_id`, `run_id`, `version`, `status`, `summary`, ordered `steps`, optional `risks`, `confirmation_required`, timestamps, and trace fields for replan/supersession.
- `RunEvent`: introduce required `event_id`, `run_id`, optional `session_id`, `event_type`, optional `stage`, optional `state`, `seq`, `timestamp`, small `payload`, and `visibility`.
- `Checkpoint`: keep query/placeholder boundary only: `checkpoint_id`, `run_id`, stage, optional step/context/environment/artifact refs, timestamp, kind/status if available. No restore workflow in this slice.
- `RunEnvironment`: keep minimal non-secret boundary: `environment_id`, `run_id`, optional redacted workspace/sandbox/toolset refs, permission scope, status, timestamp.
- `ArtifactRef` / `AuditRelationRef`: expose ids, typed references, safe titles/labels, visibility/shareability, timestamps, and unavailable/deferred states where content is not implemented.

## Backend Implementation Sequence

1. Extend shared schemas and add serialization helpers or response models for the P1 loop.
2. Extend the existing run store or add focused tables for plans, plan versions, run events with `seq`, artifact refs, and audit relation refs.
3. Add service methods for `create_run_for_task`, lifecycle transition validation, and environment/checkpoint placeholder creation.
4. Add service methods for `generate_plan`, `get_latest_plan`, and `apply_plan_action`.
5. Add event emission helpers so run and plan transitions always append ordered `RunEvent` entries.
6. Add API routes for create/run-plan loop and queries, while leaving existing chat/workflow endpoints compatible.
7. Add a CLI command path for create, action, status, plan, events, and audit summary.
8. Keep frontend code untouched unless a compile-level contract export is already present and can be updated without UI work.

## Testing Strategy

- **Unit / service**: shared schemas, enum validation, run transition table, plan status transitions, version validation, duplicate action behavior, event sequence allocation, privacy-safe refs.
- **Integration**: Chat/API task creates run and plan; plan action updates plan and run state; events are emitted in order; timeline query returns shared contract shapes; missing IDs and stale versions fail without mutation.
- **E2E / API flow**: Local API flow creates a run, reads plan, approves it, reads run status, plan, events, and audit refs. A second flow rejects or replans to prove controlled changes.
- **CLI validation**: CLI invokes the same service layer or API flow and prints deterministic JSON for assertions.
- **Frontend compatibility**: Contract tests or snapshot-style checks verify response fields future UI needs are present, but no UI browser test is required.

## API / CLI Validation Strategy

API validation should prove:

1. Submit task -> response includes `run.run_id`, `run.state`, `run.stage`, and `plan.plan_id`.
2. Get plan -> response includes current plan version and ordered steps.
3. Approve plan -> response shows plan approved and run advanced to the approved handoff/running state chosen during implementation.
4. Reject or replan -> response shows controlled status change and prior plan traceability.
5. Get events -> response is sorted by strictly increasing `seq`.
6. Get audit/timeline -> response includes checkpoint/artifact/relation arrays or explicit empty/unavailable placeholders.

CLI validation should prove the same with a command sequence that can be copied into `quickstart.md`. CLI output should be JSON or line-delimited JSON to simplify automated checks.

## Frontend Compatibility

Current plan reserves these minimum frontend contracts:

- Chat/run consumers can read `run_id`, `session_id`, `state`, `stage`, timestamps, and compact plan status from backend responses.
- Plan-control consumers can read plan summary, version, steps, allowed actions, status, and action result payloads.
- Timeline consumers can read ordered events with `seq`, `event_type`, state/stage, visibility, timestamp, and safe payload.
- Audit consumers can read explicit checkpoint, artifact, and relation reference arrays even when empty or deferred.

Deferred frontend work:

- Full plan approval/rejection/replan UI.
- Timeline/audit visual page.
- Chat redesign or frontend state-machine refactor.
- Artifact browsing, checkpoint restore, skill lifecycle visualization, market, scheduler, memory, recommendation, or feedback UI.

## Project Structure

### Documentation (this feature)

```text
specs/001-run-plan-event-backend-loop/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── api.md
│   ├── cli.md
│   └── frontend-compatibility.md
└── tasks.md
```

### Source Code (repository root)

```text
shared/
└── schemas/
    └── run.py                     # Existing schema home; extend or add adjacent schema modules as needed

modules/
├── audit_trace/
│   └── store/
│       └── run_store.py           # Existing SQLite-backed run store; add plan/event/ref persistence or focused helpers
├── business_logic/
│   └── services/
│       └── planner.py             # Existing minimal planner normalization can seed structured plan generation
└── orchestration/
    ├── api/
    │   ├── api.py                 # FastAPI route surface for validation
    │   ├── models.py              # Request/response models if not kept in shared schemas
    │   └── run_service.py         # Existing CLI entrypoint path; extend or add focused CLI dispatch
    └── run/
        └── engine.py              # Existing run lifecycle service; add bounded P1 loop service methods or delegate to a new service

apps/
├── api/main.py                    # Local API startup remains the validation entrypoint
└── workflow_cli/main.py           # CLI may be extended or a focused run-plan CLI may be added under apps/

tests/
├── service/                       # API and service-level tests
├── business_logic/                # Planner/plan generation tests
├── audit_trace/                   # Store/event ordering tests
└── test_run_kernel_phase_*.py     # Existing run kernel tests may be extended or migrated into focused files
```

**Structure Decision**: Use the existing layered Python backend. New work belongs in `shared/schemas/`, `modules/orchestration/`, `modules/audit_trace/`, `modules/business_logic/`, `apps/` entrypoints, and `tests/`. Do not add a new frontend package or a separate platform service for this slice.

## Risks and Guardrails

- **Existing enum mismatch**: Current `shared/schemas/run.py` uses older `queued`, `waiting_input`, `intent_parse`, and `plan_build` names while the P1 contract uses `created`, `awaiting_confirmation`, `intake`, `plan`, and `confirm`. Guardrail: document and implement explicit adapters or schema migrations rather than mixing names in responses.
- **Timestamp-only event ordering**: Existing run events are ordered by `created_at`. Guardrail: add per-run `seq` before relying on event timeline validation.
- **Scope creep into execution or skills**: Approved plan handling may tempt full execution or skill creation. Guardrail: approved plans may stop at a handoff state; skill reuse/creation is reference-only in this slice.
- **Frontend pressure**: Future UI needs stable fields, but UI completion is not a gate. Guardrail: satisfy contract compatibility through backend responses and contract docs.
- **Deferred domain leakage**: Scheduler, market, memory, feedback, recommendation, and self-learning must not gain detailed schemas or workflows here. Guardrail: use nullable/deferred references only.
- **Privacy leakage**: Events and refs can accidentally carry full prompts, files, paths, or tool output. Guardrail: event payloads must be bounded summaries or identifiers, with tests for no raw secrets or local-path-only references.

## Complexity Tracking

No constitution violations are introduced. This slice stays within existing backend, shared schema, API, CLI, and test structures.
