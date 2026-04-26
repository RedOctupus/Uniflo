# Implementation Plan: Second-level Skill Minimum Assembly / Execution

**Branch**: `codex/010-second-level-skill-minimum-assembly-execution` | **Date**: 2026-04-24 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/010-second-level-skill-minimum-assembly-execution/spec.md`

## Summary

Implement P2-3 as the minimum executable second-level skill object. The implementation adds additive shared schemas, a data-ingest-owned second-level service, public API helpers, runtime tools, local definition persistence under `skills/second_level/`, and run-store artifact/audit integration. The execution path supports a compatibility single first-level ref and a controlled `explicit_sequential_first_level_skills` policy for caller-declared refs; the real acceptance path uses three refs from local retrieval, remote retrieval/install, and direct creation. Docs and roadmap are updated to defer full second-level retrieval until after asset and Market foundations.

## Technical Context

**Language/Version**: Python 3.12+, Markdown
**Primary Dependencies**: Pydantic, pytest, existing `modules.data_ingest.skill_registry`, `SkillEngineExecuteTool`, `RunStore`, existing run/artifact/audit schemas
**Storage**: Local JSON definitions under `skills/second_level/`; existing SQLite run store for execution run, artifact refs, and audit relation refs
**Testing**: pytest service/unit coverage under `tests/skill_library/`, import/startup checks, quickstart real scenario
**Target Platform**: Local Uniflo backend/runtime environment on macOS/Linux
**Project Type**: Layered Python backend service with runtime tool wrappers and spec-kit docs
**Performance Goals**: Assembly and execution remain synchronous local operations; local definition load is one file read; no remote or Market calls in P2-3
**Constraints**: Only caller-declared first-level refs; no automatic skill selection, task splitting, dependency graphing, second-level retrieval, Market, Scheduler, asset lifecycle, P1 rewrite, or P2-1/P2-2 semantic changes; failures must be bounded and privacy-safe
**Scale/Scope**: One shared schema module, one service module, public/runtime wrappers, docs/spec artifacts, and focused regression coverage

## Constitution Check

- **Product positioning**: Pass. This turns first-level skill supply into reusable, traceable second-level executable objects.
- **Reference boundary**: Pass. The design is based on Uniflo P1/P2 docs and repository services; no external project blueprint is copied.
- **Spec readiness**: Pass. Scope, non-goals, scenarios, workflow, errors, audit behavior, and success criteria are explicit.
- **Governance-sensitive scope**: Pass. The feature affects skill execution, provenance, artifacts, and auditability; the spec checklist is complete and the implementation keeps data bounded.
- **Incremental delivery**: Pass. Work splits into contracts, assembly, execution/audit, tests, and docs.
- **Validation**: Pass. Automated and real-scenario validation cover happy paths, failure paths, imports, and non-orchestration boundaries.

## Project Structure

### Documentation (this feature)

```text
specs/010-second-level-skill-minimum-assembly-execution/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── second-level-skill.md
└── tasks.md
```

### Source Code (repository root)

```text
docs/
├── architecture/
│   └── second_level_skill_minimum_assembly_execution.md
└── feature_requirements/roadmap/

modules/
├── data_ingest/
│   ├── public_api.py
│   └── skill_registry/
│       └── second_level_service.py
└── orchestration/runtime/tools/
    └── skill_registry.py

shared/schemas/
└── second_level_skill.py

skills/
├── README.md
└── second_level/

tests/skill_library/
└── test_second_level_skill.py
```

**Structure Decision**: Keep second-level definition assembly in `modules/data_ingest/skill_registry/` because the object is a skill asset definition, not run orchestration. Keep runtime tools thin. Use `RunStore` only for execution runs, artifact refs, and audit relations.

## Phase 0: Research

1. Existing second-level prototypes:
   - `shared/schemas/assets.py` and `workflow_store` contain `SecondLevelSkillTemplate` / `SecondLevelSkillAsset`.
   - Decision: keep them as compatibility asset prototypes; do not use them as the executable P2-3 object.
2. First-level execution:
   - `SkillEngineExecuteTool` can execute a local `skill_id` and persist a skill-run report.
   - Decision: second-level execution delegates to this tool instead of creating a new executor.
3. Run/audit persistence:
   - `RunStore` already supports `second_level_skill_id`, `ArtifactRef`, and `AuditRelationRef`.
   - Decision: use existing store APIs and relation enum values; no schema migration required.
4. Local definition storage:
   - First-level skills live under `skills/default` and `skills/user`.
   - Decision: store second-level definitions under `skills/second_level/<second_level_skill_id>/definition.json`.
5. Boundary:
   - Automatically choosing multiple first-level refs would imply P3 orchestration/pipeline semantics.
   - Decision: allow explicit sequential refs only when the caller provides every ref and an expected count; reject inferred selection, retrieval, task splitting, and dependency graphs.

## Phase 1: Design & Contracts

### Data Model Changes

- `SecondLevelSkillDefinition`
  - identity, name, description, user goal/intent, input/output contract, execution policy, first-level refs, source refs, creator, status, timestamps
- `SecondLevelSkillAssemblyRequest/Result/Failure`
  - accepts explicit first-level skill ids and/or successful acquisition result data
  - returns definition, path, first-level manifest summaries, or bounded failure
- `SecondLevelSkillExecutionRequest/Result/Failure`
  - accepts id and inputs
  - returns execution run id, artifact refs, audit relation refs, output summary, or bounded failure

### Contract Changes

- Add public API helpers:
  - `assemble_second_level_skill(request)`
  - `load_second_level_skill(second_level_skill_id)`
  - `execute_second_level_skill(request)`
- Add runtime tools:
  - `second_level_skill_assemble`
  - `second_level_skill_execute`
- Keep result shapes shared across service/public API/runtime tools.

### AGENTS Context

- Update `AGENTS.md` spec-kit pointer to `specs/010-second-level-skill-minimum-assembly-execution/plan.md`.
- Keep `.specify/feature.json` aligned with `specs/010-second-level-skill-minimum-assembly-execution`.

## Implementation Strategy

### Increment 1: Spec-kit artifacts and contracts

- Add `spec.md`, `plan.md`, `research.md`, `data-model.md`, contract doc, quickstart, and tasks.
- Add second-level schemas and test schema validation.

### Increment 2: Assembly service

- Add local definition storage and load helpers.
- Validate explicit first-level skill refs against the execution policy expected count.
- Support successful `SkillAcquisitionResult` input.
- Verify local first-level runnable status.

### Increment 3: Execution and audit

- Execute through `SkillEngineExecuteTool` in the declared order.
- Create/update run state.
- Save result artifact ref and audit relation refs.
- Return bounded failures.

### Increment 4: Runtime tools, docs, validation

- Add runtime tool wrappers and public API exports.
- Update skills README, architecture doc, roadmap docs/matrices.
- Add quickstart evidence and run targeted tests/import checks.

## Validation Plan

### Automated Validation

```bash
.venv/bin/pytest tests/skill_library/test_second_level_skill.py -q
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py tests/skill_library/test_creation_framework.py -q
.venv/bin/python -c "import modules.orchestration.runtime.tools.skill_registry; import apps.api.main; import modules.data_ingest.skill_registry.second_level_service"
```

### Real-Scene Validation

1. Preserve `skills/default/**`, clear non-default skill pools, and record the before/after inventory.
2. Use a real LLM only to normalize the natural-language weekend Shanghai decision goal.
3. Acquire three runnable first-level skills: local-only `skills/default/meituan-travel`, remote-only confirmed install through P2-2, and direct P2-1 creation.
4. Assemble a second-level skill with `mode=explicit_sequential_first_level_skills` and exactly three refs.
5. Execute it with the real user goal and verify definition persistence, first-level refs, actual first-level executions, output summary, execution run, artifact refs, and audit relations.
6. If remote provider, credential, network, dependency, or first-level execution fails, record the blocker and do not claim the real scenario passed.

### Re-check Constitution After Design

Pass. The design remains bounded to P2-3, is spec-first, keeps P1/P2-1/P2-2 semantics intact, and provides audit/provenance without retrieval, asset lifecycle, Market, Scheduler, or P3 orchestration.
