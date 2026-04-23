# Implementation Plan: P1 Closeout And Acceptance Hardening

**Branch**: `007-p1-closeout-and-acceptance-hardening` | **Date**: 2026-04-23 | **Spec**: [spec.md](./spec.md)  
**Input**: Feature specification from `/specs/007-p1-closeout-and-acceptance-hardening/spec.md`

## Summary

Close out the shipped `001`-`006` P1 run chain without adding a new main feature. The implementation will generate the `007` spec-kit artifacts, publish one canonical P1 closeout/acceptance record in the main docs tree, synchronize roadmap and follow-up status wording with current repository truth, freeze one regression gate plus one real-scene validation runbook, and only apply minimal code/test fixes if final validation reveals a real blocker in the current `Run -> Plan -> auto bind -> approve -> execute -> checkpoint/recover` mainline.

## Technical Context

**Language/Version**: Python 3.12+, Markdown documentation, existing shell-based spec-kit workflow  
**Primary Dependencies**: pytest, FastAPI, Pydantic, existing run/audit/API/CLI layers, spec-kit scripts under `.specify/`  
**Storage**: Existing SQLite-backed run/audit persistence plus repository documentation under `docs/` and `specs/`  
**Testing**: pytest regression suites plus real API validation using the current local environment  
**Target Platform**: Local development environment for the Uniflo backend and CLI on macOS/Linux  
**Project Type**: Layered backend service with CLI/API entrypoints and spec-kit documentation workflow  
**Performance Goals**: No material regression to current mainline behavior; closeout work should be doc-first and only add minimal code fixes if validation fails  
**Constraints**: No new primary feature scope; no second execution mainline; no chat/session/run unification; no multi-skill orchestration; no scheduler/memory/recommendation/frontend expansion; privacy-safe validation records only  
**Scale/Scope**: One closeout slice spanning spec-kit artifacts, current-state docs synchronization, fixed validation gates, and optional minimal blocker fixes in existing run-chain owner modules

## Constitution Check

- **Product positioning**: Pass. The slice directly strengthens Uniflo's run-centric platform foundation by formalizing and validating the shipped P1 mainline.
- **Reference boundary**: Pass. The work is driven by internal `001`-`006` artifacts, roadmap docs, and repository truth; it does not depend on copying an external architecture.
- **Spec readiness**: Pass. The spec defines goal, scope, user scenarios, non-goals, validation signals, follow-up handling, and blocker-fix boundaries.
- **Governance-sensitive scope**: Pass with explicit constraints. The slice affects run-chain status, validation, audit/privacy evidence, and follow-up governance, but keeps behavioral changes tightly bounded.
- **Incremental delivery**: Pass. The work can be delivered as spec-kit artifacts, documentation synchronization, validation hardening, then minimal blocker fixes only if needed.
- **Validation**: Pass. The spec requires both a fixed regression gate and real-scene validation, plus regression coverage for any discovered blocker fix.

## Project Structure

### Documentation (this feature)

```text
specs/007-p1-closeout-and-acceptance-hardening/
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

docs/
├── architecture/
│   └── followups/
└── feature_requirements/
    └── roadmap/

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

**Structure Decision**: Keep `007` centered on `specs/`, `docs/architecture/`, and `docs/feature_requirements/roadmap/`. Only touch `modules/`, `shared/`, `apps/`, and `tests/` if regression or real-scene validation reveals a current-mainline acceptance blocker that can be fixed minimally.

## Phase 0: Research

1. Confirm which repository documents currently act as the authoritative status/roadmap/follow-up surfaces for the shipped P1 run chain.
2. Confirm the exact automated regression command set that covers planner, auto-binding, approve/execute, timeline/audit/privacy, checkpoint, and recovery behavior.
3. Confirm the exact real-scene validation sequence that proves planner-backed create -> auto bind -> approve -> execute -> checkpoint query -> recover on the same mainline.
4. Confirm the smallest allowed code-fix boundary so `007` does not expand into routing governance, scheduler, memory, or frontend scope.

## Phase 1: Design & Contracts

### Data Model Changes

- No new primary business object is expected.
- Treat the following closeout entities as documentation/acceptance artifacts rather than runtime schema additions:
  - `P1 Closeout Record`
  - `Acceptance Runbook`
  - `Residual Follow-up Item`
  - `Acceptance Blocker Fix`
- If validation reveals a blocker, prefer preserving existing runtime schemas and only making additive or corrective changes in the already-owned run-chain objects.

### Contract Changes

- Runtime API and CLI contracts should remain unchanged unless a discovered blocker requires a minimal fix.
- `007` will define documentation-level acceptance contracts:
  - one fixed automated regression gate
  - one fixed real-scene validation flow
  - one canonical closeout record stating what P1 includes and excludes
- If a blocker fix touches runtime behavior, the existing API/CLI response envelopes must remain compatible.

### AGENTS Context

- Update the `AGENTS.md` spec-kit pointer from `specs/006-checkpoint-minimum-and-recovery-boundary/plan.md` to `specs/007-p1-closeout-and-acceptance-hardening/plan.md`.
- Keep `.specify/feature.json` aligned with `specs/007-p1-closeout-and-acceptance-hardening`.

## Design Decisions

### Decision 1: Treat `007` as a closeout slice, not a new feature slice

`007` exists to formalize, validate, and document the shipped P1 mainline. It should not introduce a new execution capability or broaden platform scope.

### Decision 2: Make the docs tree hold the canonical P1 completion record

The formal closeout summary must live in the main `docs/` tree so repository readers can find the current accepted platform state without reading only spec-kit artifacts.

### Decision 3: Use `specs/007.../quickstart.md` as the operational acceptance runbook

The quickstart file should become the source of truth for the exact regression command set and the exact real-scene validation procedure used to close P1.

### Decision 4: Synchronize roadmap truthfully rather than rewriting all historical material

Update the current roadmap/capability/follow-up surfaces that the repo already presents as active references. Historical docs under `docs/local/` may remain historical unless they directly block the P1 closeout message.

### Decision 5: Fix only real blockers discovered by validation

No code changes should be made preemptively. If automated or real validation exposes a blocker, fix only the smallest owned surface in the existing run chain and protect it with regression coverage.

### Decision 6: Escalate broader issues into follow-up docs

Any issue that needs routing policy redesign, scheduler semantics, deeper recovery work, memory, recommendation, or frontend scope must be documented under `docs/architecture/followups/` instead of being absorbed into `007`.

## Implementation Strategy

### Increment 1: Spec-kit artifacts and documentation skeleton

- Create `007` spec, checklist, plan, research, data model, contracts, and quickstart artifacts.
- Point `AGENTS.md` and `.specify/feature.json` to the active `007` context.

### Increment 2: Closeout and roadmap synchronization

- Add one canonical P1 closeout/acceptance document under `docs/architecture/`.
- Update `docs/feature_requirements/roadmap/core_function_requirements.md`.
- Update `docs/feature_requirements/roadmap/capability_matrices/implementation_framework_core_function_matrix.md`.
- Update `docs/feature_requirements/roadmap/README.md` only if current status framing needs alignment.
- Update `docs/architecture/followups/README.md` and add new follow-up docs only if validation reveals newly accepted deferred work.

### Increment 3: Acceptance hardening

- Record the exact regression gate in `specs/007.../quickstart.md`.
- Run the regression gate and capture passing evidence.
- Run planner-backed real-scene validation and capture passing evidence or explicit environment blockers.

### Increment 4: Minimal blocker correction, if required

- If validation finds a regression, fix it in the current run-chain owner module only.
- Add or tighten regression coverage in the relevant test file.
- Rerun the affected tests and then rerun the full closeout gate.

## Validation Plan

### Automated Validation

Run at minimum:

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

If a blocker fix is required, rerun:

1. the directly affected test file(s)
2. the broader regression gate above

### Real-Scene Validation

1. Start the API in a local environment that can use the real planner.
2. Create a real run and confirm `planner_mode=llm`.
3. Confirm create returns a plan and auto-binds `skills/default/meituan-travel`.
4. Approve the plan and confirm the existing bridge executes without manual skill mutation.
5. Query status, events, and audit to confirm execution events, artifact/relation refs, and checkpoint visibility.
6. Run a controlled failure/recovery scenario and confirm recovery uses the latest eligible checkpoint and re-enters the same bridge path.
7. Record planner success, binding success, approve/execute success, checkpoint query success, recovery success, and any bug/fix/retest loop in the acceptance runbook.

### Re-check Constitution After Design

Pass. The design remains spec-first, run-centric, incrementally deliverable, privacy-bounded, and explicitly excludes new platform scope beyond P1 closeout.
