# Implementation Plan: Skill Capability-Driven Routing

**Branch**: `005-skill-capability-driven-routing` | **Date**: 2026-04-23 | **Spec**: [spec.md](./spec.md)  
**Input**: Feature specification from `/specs/005-skill-capability-driven-routing/spec.md`

## Summary

Refactor `004` single-skill routing to make manifest-declared capability metadata the primary source of candidate coverage and scoring, while preserving the `003` run-owned execute bridge and all `004` binding semantics. The implementation adds an additive `capabilities` model to `SkillManifest`, updates `skills/default/meituan-travel/manifest.json` with explicit capability declarations, rewrites `SkillRouterService` and selector scope checks around capability-derived coverage, keeps a bounded legacy fallback helper for undeclared manifests, and validates the full create -> bind -> approve -> execute path through automated regression suites and real-scene verification.

## Technical Context

**Language/Version**: Python 3.12+, JSON manifests  
**Primary Dependencies**: Pydantic, FastAPI, pytest, existing run/audit/store layers  
**Storage**: SQLite-backed run/audit store plus filesystem-backed skill manifests  
**Testing**: pytest service, API, CLI, audit, and skill-registry suites  
**Target Platform**: Local Python backend and CLI on macOS/Linux development environments  
**Project Type**: Layered backend with CLI/API entrypoints and filesystem-based skill registry  
**Performance Goals**: Preserve current single-run selection latency characteristics; no new remote calls in selector path  
**Constraints**: Keep API/CLI/event/audit/privacy compatibility; no second execution mainline; no multi-skill assembly  
**Scale/Scope**: One run-owned single-skill selector refactor affecting manifest schema, router logic, and regression coverage

## Constitution Check

- **Product positioning**: Pass. The slice directly improves the run-centric path from user intent to bound executable skill without expanding scope outside current P1 platform goals.
- **Reference boundary**: Pass. The work is derived from internal `003`, `004`, roadmap docs, and the fairness follow-up; no external architecture is being copied.
- **Spec readiness**: Pass. The spec defines scope, user stories, workflow, failure handling, governance constraints, and measurable acceptance criteria.
- **Governance-sensitive scope**: Pass with explicit constraints. The slice touches cross-module routing, execution readiness, events, audit, and privacy, and the spec already constrains compatibility and bounded explanations.
- **Incremental delivery**: Pass. The work can be delivered as manifest/schema foundation, router/selector refactor, and validation/regression hardening.
- **Validation**: Pass. Automated regression suites and real-scene verification are part of the slice definition.

## Project Structure

### Documentation (this feature)

```text
specs/005-skill-capability-driven-routing/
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
├── business_logic/
│   ├── models/
│   └── services/
├── data_ingest/
│   └── skill_registry/
└── orchestration/
    └── run/

shared/
└── schemas/

skills/
└── default/
    └── meituan-travel/

tests/
├── business_logic/
├── service/
├── skill_library/
└── audit_trace/
```

**Structure Decision**: Keep business policy in `modules/business_logic/services/`, manifest/schema changes in `modules/data_ingest/skill_registry/` and `shared/schemas/`, lifecycle ownership in `modules/orchestration/run/`, real manifest backfill under `skills/default/meituan-travel/`, and regression coverage in the existing pytest suites.

## Phase 0: Research

1. Confirm the additive capability schema shape that fits the current manifest model and registry loading behavior.
2. Confirm where the existing routing bias is encoded and how to collapse it into a bounded compatibility helper.
3. Confirm deterministic ranking/tie-break rules that preserve current real-path compatibility without reintroducing platform-name heuristics.
4. Confirm which regression suites must remain green to prove `003` and `004` are not regressed.

## Phase 1: Design & Contracts

### Data Model Changes

- Add `SkillCapabilityManifest` as a structured optional manifest field with:
  - `domains`
  - `resources`
  - `intents`
  - `executable_modes`
- Extend `SkillCandidate` or related router output to track:
  - capability-derived supported resources
  - whether capabilities were explicit or fallback-derived
  - enough deterministic rank metadata for bounded explanations and tie-breaks

### Contract Changes

- API and CLI envelopes stay unchanged.
- Manifest loading becomes additive: explicit capabilities are accepted, legacy manifests still load.
- Routing/event/audit explanations remain bounded and privacy-safe.

### AGENTS Context

- Update the `AGENTS.md` spec-kit pointer from `specs/004-skill-selection-and-run-binding/plan.md` to `specs/005-skill-capability-driven-routing/plan.md`.
- Keep `.specify/feature.json` aligned with `specs/005-skill-capability-driven-routing`.

## Design Decisions

### Decision 1: Formalize capabilities in the manifest model

Use a formal optional Pydantic model on `SkillManifest` instead of loose JSON fields. This keeps schema validation centralized and lets tests and registry code reason about capability declarations consistently.

### Decision 2: Keep platform/category for registry compatibility only

`platform` and `category` stay in the manifest for search, registry filtering, and backward compatibility, but they are no longer the main routing authority.

### Decision 3: Isolate legacy inference

Any inference from `platform`, `category`, or descriptive text moves into a small helper that runs only when explicit capabilities are absent. The main scoring path should no longer branch on `platform == "meituan"` or similar heuristics.

### Decision 4: Preserve compatibility-first tie-break as a post-coverage rule

Candidate ordering uses capability coverage first. When coverage is materially tied, prefer explicit capability declarations over fallback-derived ones, then prefer repository default skills over user-installed skills, then use stable `skill_id` ordering. This preserves the current real path without hardcoding platform favoritism.

### Decision 5: Keep `003` and `004` public behavior unchanged

Selection still binds to `run.second_level_skill_id`, failure categories stay the same, and approve-time execution continues to consume the bound skill through the existing `003` bridge.

## Implementation Strategy

### Increment 1: Manifest schema and primary real-path declaration

- Add the capability schema to the manifest model and shared export surface.
- Backfill `skills/default/meituan-travel/manifest.json` with explicit declared capabilities for the current real path.
- Add or update registry/model tests so explicit capabilities load cleanly and legacy manifests still parse.

### Increment 2: Router and selector refactor

- Rewrite candidate capability extraction and scoring in `modules/business_logic/services/skill_router.py`.
- Update selector scope coverage in `modules/business_logic/services/run_skill_selector.py`.
- Keep explanations bounded and deterministic.

### Increment 3: Regression and real validation

- Update selector, service, API, CLI, audit, and privacy tests.
- Run real planner-backed create/approve validation.
- If needed, do minimal bug fixes and add regression coverage before finalizing.

## Validation Plan

### Automated Validation

Run at minimum:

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

Add any extra touched manifest/registry or privacy/audit suites if implementation expands the touched surface.

### Real-Scene Validation

Validate a planner-backed local-life query end to end:

1. Create a run with a real local-life prompt.
2. Verify the run is auto-bound to `skills/default/meituan-travel` without manual mutation.
3. Approve the current plan.
4. Verify execution starts and reaches the expected outcome.
5. Verify events, audit relation refs, and artifact refs remain correct and bounded.

### Re-check Constitution After Design

Pass. The design remains within the current P1 single-run, single-skill boundary and keeps all governance-sensitive surfaces additive and auditable.
