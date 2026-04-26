# Implementation Plan: Skill Creation Framework + Controlled First-level Skill Sample

**Branch**: `008-skill-creation-framework` | **Date**: 2026-04-24 | **Spec**: [spec.md](./spec.md)  
**Input**: Feature specification from `/specs/008-skill-creation-framework/spec.md`

## Summary

Formalize P2-1 as one service-owned skill creation workflow instead of direct helper orchestration. The implementation will add a `SkillCreationService` under `modules/data_ingest/skill_registry` that accepts a structured controlled-template request, builds a bundle from the existing skill factory, registers it through the local skill library, validates local eligibility, runs one minimal execution verification through `SkillEngineExecuteTool`, and returns a structured success or structured failure object. The slice also fixes one accepted controlled sample for `weather/forecast` with `adapter_name=mock`, adds regression coverage for the full creation lifecycle, and documents the strict boundary that this is controlled creation only, not retrieval/acquisition or second-level skill work.

## Technical Context

**Language/Version**: Python 3.12+, Markdown  
**Primary Dependencies**: Pydantic, pytest, existing `modules.data_ingest.skill_registry`, existing `modules.orchestration.skill_runtime`, existing runtime tools  
**Storage**: Repository skill bundle files under `skills/user/`, existing workspace execution reports under `workspace/skill_runs/`, repository docs under `docs/` and `specs/`  
**Testing**: pytest unit/service-style tests plus real local verification using repository runtime tools  
**Target Platform**: Local Uniflo backend/runtime environment on macOS/Linux  
**Project Type**: Layered Python backend service with spec-kit documentation workflow  
**Performance Goals**: Controlled creation should complete in one synchronous local workflow and add no material regression to existing skill registry/runtime paths  
**Constraints**: Must stay inside `P2-1`; must not implement retrieval/acquisition fallback chains, second-level skill execution, assetization, or P1 mainline rewrites; must preserve default skill compatibility and legacy capability coercion behavior; must not regress package initialization or `apps/api/main.py` startup  
**Scale/Scope**: One new service workflow, additive shared contracts, one controlled sample, targeted documentation, and focused regression coverage

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **Product positioning**: Pass. The feature directly strengthens Uniflo's reusable Skill supply path by making first-level skill production a governed, testable workflow.
- **Reference boundary**: Pass. The design is driven by repository facts and roadmap docs. No external project blueprint is being copied.
- **Spec readiness**: Pass. The spec defines scope, non-goals, prioritized user stories, workflow, explicit failure stages, validation, and measurable acceptance criteria.
- **Governance-sensitive scope**: Pass. The slice touches cross-module skill orchestration, runtime execution proof, and documentation boundaries. The spec already has a completed checklist and bounded privacy expectations; no further blocking analysis is required for this slice.
- **Incremental delivery**: Pass. Work splits cleanly into foundation contracts/service, controlled sample proof, and docs/validation.
- **Validation**: Pass. The spec requires unit coverage, compatibility coverage, failure-path coverage, and a real-scene validation runbook.

## Project Structure

### Documentation (this feature)

```text
specs/008-skill-creation-framework/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── creation-framework.md
└── tasks.md
```

### Source Code (repository root)

```text
docs/
├── architecture/
│   └── followups/
└── feature_requirements/

modules/
├── data_ingest/
│   └── skill_registry/
├── orchestration/
│   └── skill_runtime/
└── business_logic/

shared/
└── schemas/

skills/
├── default/
└── user/

tests/
└── skill_library/
```

**Structure Decision**: Keep the framework centered in `modules/data_ingest/skill_registry/`, reuse `modules/orchestration/skill_runtime/` for verification execution, add any additive contracts in `shared/schemas/`, and keep acceptance coverage primarily in `tests/skill_library/`. Documentation lives in `specs/008-skill-creation-framework/`, `skills/README.md`, and one additive architecture/usage document.

## Phase 0: Research

1. Confirm how much of the current skill lifecycle is already reusable:
   - `SkillFactory.create_skill()` bundle generation
   - `LocalSkillLibrary.register_bundle()` / scan / load behavior
   - `LocalSkillSource.check_eligibility()` runnable behavior
   - `SkillEngineExecuteTool.execute()` verification path
2. Decide the service orchestration boundary:
   - `SkillFactory` becomes controlled-template bundle builder
   - `SkillCreationService` becomes lifecycle coordinator
   - `LocalSkillLibrary` remains the registration/scanning owner
3. Decide the controlled sample shape:
   - fixed `weather/forecast`
   - `adapter_name=mock`
   - one-step `data_ingest_fetch`
   - `DataResult@v1` required on verification success
4. Decide how to classify failures and how much rollback behavior is required:
   - stage-specific failure object
   - no silent overwrite
   - no retrieval fallback
   - no multi-stage recovery beyond bounded cleanup if needed

## Phase 1: Design & Contracts

### Data Model Changes

Add additive creation-oriented schema models:

- `SkillCreationRequest`
  - `creation_mode`
  - `platform`
  - `category`
  - `name`
  - `description`
  - `adapter_name`
  - `capabilities`
  - `verification_inputs`
  - `target_root`
- `SkillCreationFailure`
  - `error_code`
  - `message`
  - `stage`
  - `details`
  - `recoverable`
- `SkillCreationResult`
  - `status`
  - `manifest`
  - `skill_path`
  - `registration`
  - `eligibility_check`
  - `execution_verification`
  - `created_files`

Optional additive helper/result models may be introduced for:

- registration summary
- execution verification summary
- created file inventory

### Contract Changes

Document one internal service contract for the new framework:

- request validation rules
- accepted controlled-template mode
- required success payload fields
- bounded failure payload fields
- explicit non-goals for retrieval/acquisition and second-level skill work

### AGENTS Context

- Update the `AGENTS.md` spec-kit pointer from `specs/007-p1-closeout-and-acceptance-hardening/plan.md` to `specs/008-skill-creation-framework/plan.md`.
- Keep `.specify/feature.json` aligned with `specs/008-skill-creation-framework`.

## Design Decisions

### Decision 1: Introduce a lifecycle coordinator instead of adding more helper chaining

Creation orchestration belongs in one new service module, not in callers or in the existing low-level builder/registry classes.

### Decision 2: Keep `SkillFactory` as a controlled-template bundle builder

The current factory already knows how to build the bundle shape we need. The slice should reduce its responsibilities to deterministic bundle construction and metadata defaults, not remove it.

### Decision 3: Reuse existing registry and runtime instead of inventing parallel flows

Registration stays with `LocalSkillLibrary`, eligibility stays with `LocalSkillSource`, and execution proof stays with `SkillEngineExecuteTool`.

### Decision 4: Make execution verification mandatory for success

This slice is not accepted if it only persists files. Creation succeeds only when registration, eligibility, and minimal execution verification all succeed.

### Decision 5: Lock the sample to a controlled Mock DataResult shape

The accepted sample is intentionally narrow so P2-1 proves the framework without drifting into free-form skill synthesis or P2-2 retrieval fallback behavior.

### Decision 6: Preserve compatibility and classify failures explicitly

The new framework must coexist with `skills/default/meituan-travel`, list-shaped legacy `capabilities`, and current registry/runtime behavior. Failures are additive and structured rather than implicit.

### Decision 7: Avoid package-init side effects in unrelated startup paths

`creation_service` and skill runtime wiring must not introduce eager package import side effects that break `modules.orchestration.skill_runtime.tools` imports or `apps/api/main.py` startup.

## Implementation Strategy

### Increment 1: Contract and service foundation

- Add shared creation request/result/failure schemas
- Refactor `SkillFactory` into a controlled-template bundle builder
- Add `SkillCreationService` orchestration flow under `modules/data_ingest/skill_registry`

### Increment 2: Controlled sample and lifecycle proof

- Add the accepted `weather/forecast` controlled sample request shape
- Wire registration, local eligibility check, and execution verification into the creation flow
- Ensure the framework returns complete structured results and stage-specific failures

### Increment 3: Compatibility, docs, and validation

- Expand `tests/skill_library/` with framework success/failure and compatibility coverage
- Add real-scene validation steps to `quickstart.md`
- Update `skills/README.md` and one additive architecture/usage document with strict boundary language

## Validation Plan

### Automated Validation

Run focused regression coverage for:

```bash
.venv/bin/pytest \
  tests/skill_library/test_factory.py \
  tests/skill_library/test_skill_sources.py \
  tests/skill_library/test_creation_framework.py \
  -q
```

If implementation touches execution/runtime integration behavior, rerun any directly affected skill runtime or service tests before the full targeted suite.

Also run startup non-regression checks:

```bash
.venv/bin/python -c "import modules.orchestration.skill_runtime.tools"
.venv/bin/python -c "import apps.api.main"
```

### Real-Scene Validation

1. Build a controlled `SkillCreationRequest` for `weather/forecast` with `adapter_name=mock`.
2. Run the new creation framework and capture the structured success result.
3. Inspect the new `skills/user/<skill_id>/` bundle files.
4. Confirm registry discovery through `LocalSkillLibrary.list_manifests()`.
5. Confirm runnable status through `LocalSkillSource.check_eligibility()`.
6. Confirm execution verification evidence through `SkillEngineExecuteTool` and the generated report path.
7. Record the commands, observations, and any bug-fix/retest loop in `quickstart.md`.
8. Verify `apps/api/main.py` no longer fails during import and, if environment allows, can start without this slice breaking the main application boot path.

### Re-check Constitution After Design

Pass. The design remains spec-first, incremental, bounded to P2-1, and traceable from controlled creation request to execution proof without expanding into retrieval, second-level skill work, assetization, or orchestration.
