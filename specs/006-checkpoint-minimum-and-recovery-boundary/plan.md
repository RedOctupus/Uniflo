# Implementation Plan: Checkpoint Minimum And Recovery Boundary

**Branch**: `006-checkpoint-minimum-and-recovery-boundary` | **Date**: 2026-04-23 | **Spec**: [spec.md](./spec.md)  
**Input**: Feature specification from `/specs/006-checkpoint-minimum-and-recovery-boundary/spec.md`

## Summary

Add a minimal, run-owned checkpoint model to the real `003`-`005` approve/execute mainline, expose checkpoint metadata through existing run-centric audit and event surfaces, and introduce one controlled recovery action that restores an eligible run boundary back into the same approved-plan execution bridge. The implementation keeps the current create -> auto bind -> approve -> execute path intact, extends storage and shared contracts additively, invalidates stale checkpoints on replan or later state changes, and explicitly avoids scheduler, heavy snapshots, and alternate orchestration paths.

## Technical Context

**Language/Version**: Python 3.12+, JSON/SQLite-backed metadata  
**Primary Dependencies**: Pydantic, FastAPI, pytest, existing run/audit/CLI layers  
**Storage**: SQLite-backed `RunStore` plus existing run event, plan, artifact, and relation tables  
**Testing**: pytest unit/service/API/CLI/audit/privacy suites plus real API validation  
**Target Platform**: Local Python backend and CLI on macOS/Linux development environments  
**Project Type**: Layered backend service with CLI/API entrypoints and shared contracts  
**Performance Goals**: Preserve existing single-run approve/execute latency characteristics; add only lightweight checkpoint persistence and query overhead  
**Constraints**: Additive compatibility only; no second execution mainline; no scheduler/background orchestration; no heavy runtime snapshots; privacy-safe event/audit payloads  
**Scale/Scope**: One new minimal checkpoint model, one recovery action, and regression coverage across the current run-centric mainline

## Constitution Check

- **Product positioning**: Pass. The slice directly strengthens Uniflo's run-centric execution and auditability model without diverting into platform expansion.
- **Reference boundary**: Pass. The work is derived from internal `003`-`005` artifacts and roadmap capability matrices, not external architecture copying.
- **Spec readiness**: Pass. The spec defines scope, user stories, edge cases, checkpoint boundaries, recovery policy, compatibility limits, and measurable outcomes.
- **Governance-sensitive scope**: Pass with explicit constraints. The feature affects long-running execution semantics, auditability, and privacy, and the spec bounds those surfaces tightly.
- **Incremental delivery**: Pass. The work can be delivered in additive phases: schema/store foundation, real-mainline checkpoint creation, recovery action, then compatibility/validation hardening.
- **Validation**: Pass. Automated regression and real-scene validation are explicitly required for checkpoint, recovery, privacy, and `003`-`005` regression behavior.

## Project Structure

### Documentation (this feature)

```text
specs/006-checkpoint-minimum-and-recovery-boundary/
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
├── api/
└── workflow_cli/

modules/
├── audit_trace/
│   └── store/
├── business_logic/
│   └── services/
└── orchestration/
    └── run/

shared/
└── schemas/

tests/
├── audit_trace/
├── business_logic/
├── service/
└── skill_library/
```

**Structure Decision**: Keep checkpoint and recovery business policy inside `modules/orchestration/run/`, persistence in `modules/audit_trace/store/`, additive schemas in `shared/schemas/`, transport glue in existing API/CLI entrypoints, and regression coverage in the current service/audit/privacy test suites.

## Phase 0: Research

1. Confirm the minimum checkpoint schema that fits current `RunStore` and old rows with stage-only checkpoint data.
2. Confirm which exact mainline boundaries should create checkpoints and how their eligibility/recovery metadata should differ.
3. Confirm the smallest run-owned recovery interface that stays additive to current API/CLI surfaces and does not conflict with plan actions.
4. Confirm how replan and later state changes should invalidate or supersede old checkpoints without leaving two contradictory checkpoint systems.

## Phase 1: Design & Contracts

### Data Model Changes

- Extend `RunCheckpoint` from a stage-only snapshot holder into a minimal run-owned checkpoint record with:
  - `plan_id`
  - `plan_version`
  - `checkpoint_kind`
  - `state`
  - `status`
  - `summary`
  - `recovery_action`
  - `recovery_eligible`
  - `recovery_reason`
  - `artifact_ref_ids`
  - `relation_ref_ids`
  - optional `superseded_at`
- Add bounded enums/models for:
  - checkpoint kind
  - checkpoint status
  - recovery action
  - recovery request/result payloads
- Keep `shared_context_snapshot` as the only persisted runtime snapshot for this slice.

### Contract Changes

- Keep existing run status/events/audit envelopes compatible.
- Expand checkpoint items returned from audit queries additively.
- Add one minimal run-owned recovery route and matching CLI command:
  - API: `POST /api/runs/{run_id}/checkpoints/{checkpoint_id}/recover`
  - CLI: `run-plan recover --run-id ... --checkpoint-id ...`
- Keep recovery response aligned with the existing `{run, plan, event}` style summary.

### AGENTS Context

- Update the `AGENTS.md` spec-kit pointer from `specs/005-skill-capability-driven-routing/plan.md` to `specs/006-checkpoint-minimum-and-recovery-boundary/plan.md`.
- Keep `.specify/feature.json` aligned with `specs/006-checkpoint-minimum-and-recovery-boundary`.

## Design Decisions

### Decision 1: Make the real approve/execute path authoritative

Checkpoint creation for `006` belongs to the real `apply_plan_action(... approve ...)` and execution-bridge lifecycle, not the legacy `advance_run()` demo path. Older helper methods may remain for compatibility, but they do not define the new business semantics.

### Decision 2: Use boundary checkpoints, not runtime snapshots

Each checkpoint records only bounded business metadata plus the existing shared-context snapshot. No full replay state, tool transcript, provider output, or sandbox dump is stored.

### Decision 3: Recover only from the latest eligible current-plan checkpoint

The first supported policy restores only from the latest eligible checkpoint tied to the current approved plan version. This prevents replay ambiguity and keeps recovery deterministic.

### Decision 4: Recover by re-entering the same execution bridge

Recovery places the run back into a deterministic pre-execution recovery state and then calls the same approved-plan execution bridge logic already used for the normal path. It does not create a second executor or scheduler-style retry flow.

### Decision 5: Failure checkpoints point back to an approved boundary

When a started execution fails in a recoverable way, the system records the failure boundary for auditability but keeps recovery anchored to the latest eligible approved/pre-execution boundary. This keeps restore semantics simple and avoids replaying partial execution state.

### Decision 6: Replan invalidates older checkpoints

When a new plan version is created, checkpoints tied to older plan versions become invalidated or superseded so recovery never silently crosses plan-version boundaries.

## Implementation Strategy

### Increment 1: Shared schema and store foundation

- Extend `shared/schemas/run.py` with the new checkpoint enums/models and recovery payload models.
- Migrate `RunStore` checkpoint rows additively and keep old rows readable.
- Add store/schema tests for serialization, compatibility, and latest eligible checkpoint lookup.

### Increment 2: Real-mainline checkpoint creation

- Record approval, execution-start, completion, and failure checkpoints in `RunEngine`.
- Persist safe artifact/relation references on checkpoints where useful for explanation.
- Expose expanded checkpoint metadata through audit and event queries.

### Increment 3: Controlled recovery action

- Add one run-owned recovery method to `RunEngine`.
- Add one minimal API route and matching CLI command.
- Validate checkpoint eligibility and re-enter the same execution bridge path.

### Increment 4: Compatibility hardening and documentation

- Align or demote legacy checkpoint helpers so there is one authoritative model.
- Extend API/CLI/privacy/audit regression coverage.
- Add any intentionally deferred recovery expansion to `docs/architecture/followups/`.

## Validation Plan

### Automated Validation

Run at minimum:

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

Add direct schema/store tests if new files are introduced for checkpoint persistence coverage.

### Real-Scene Validation

1. Start the API with the real planner path enabled.
2. Create a run and confirm auto skill binding still works.
3. Approve the plan and confirm execution still succeeds on the normal path.
4. Query events and audit to confirm checkpoints are present with bounded metadata.
5. Trigger a controlled failure path.
6. Query the latest eligible checkpoint.
7. Invoke recovery and confirm the run re-enters the same execution bridge path.
8. Re-check audit, events, and privacy boundaries after recovery.

### Re-check Constitution After Design

Pass. The design remains spec-first, incrementally deliverable, run-centric, privacy-bounded, and explicitly avoids scheduler or alternate execution-mainline scope.
