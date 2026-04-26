# Implementation Plan: P2-4A Skill Lifecycle Module Boundary Refactor

**Branch**: `012-skill-lifecycle-boundary` | **Date**: 2026-04-24 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/012-skill-lifecycle-boundary/spec.md`

## Summary

Move skill lifecycle ownership out of `modules/data_ingest` and into a new `modules/skill_lifecycle` module before P2-4 personal space/minimum assetization. The refactor keeps existing storage paths and P2-1/P2-2/P2-3 behavior intact, introduces a recommended lifecycle public API, leaves data_ingest compatibility forwarders for old imports, updates orchestration tools to use the new boundary, and fixes shared skill schemas so they no longer import data_ingest internals.

## Technical Context

**Language/Version**: Python 3.12+, Markdown  
**Primary Dependencies**: Pydantic, pytest, existing skill lifecycle services, existing SkillsMP/SkillHub source integrations, `SkillEngineExecuteTool`, `RunStore`  
**Storage**: Existing local skill storage under `skills/default`, `skills/user`, and `skills/second_level`; no storage migration  
**Testing**: pytest targeted skill lifecycle, data_ingest, API startup/import checks, plus real LLM and real SkillsMP attempts  
**Target Platform**: Local Uniflo backend/runtime environment on macOS/Linux  
**Project Type**: Layered Python backend service with runtime tool wrappers and spec-kit docs  
**Performance Goals**: Refactor must not add runtime remote calls or broad eager imports; public imports should stay startup-safe  
**Constraints**: Preserve P1/P2-1/P2-2/P2-3 behavior; do not implement P2-4 personal space, Market, Scheduler, full second-level retrieval, auto orchestration, memory, recommendation, or unrelated cleanup  
**Scale/Scope**: One new core module boundary, compatibility shims, shared schema cleanup, orchestration import update, focused tests/docs/spec artifacts

## Constitution Check

- **Product positioning**: Pass. This supports Uniflo's skill and execution-chain governance by clarifying ownership before assetization.
- **Reference boundary**: Pass. The plan adapts existing Uniflo P2 artifacts and docs; no external blueprint is copied.
- **Spec readiness**: Pass. Scope, non-goals, scenarios, workflow, failure behavior, and measurable criteria are explicit.
- **Governance-sensitive scope**: Pass. The slice affects cross-module Skill ownership and startup boundaries; spec quality checklist is complete.
- **Incremental delivery**: Pass. Work splits into module extraction, compatibility, orchestration/schema updates, tests, docs, and validation.
- **Validation**: Pass. Automated and real-environment validation cover each accepted P2 flow and compatibility entry.

## Project Structure

### Documentation (this feature)

```text
specs/012-skill-lifecycle-boundary/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── skill-lifecycle-public-api.md
└── tasks.md
```

### Source Code (repository root)

```text
docs/
└── architecture/
    ├── module_ownership.md
    └── module_public_interfaces.md

modules/
├── data_ingest/
│   ├── README.md
│   ├── __init__.py
│   ├── public_api.py
│   └── skill_registry/          # compatibility forwarders
├── orchestration/runtime/tools/
│   └── skill_registry.py
└── skill_lifecycle/
    ├── README.md
    ├── __init__.py
    ├── public_api.py
    ├── providers/
    └── skill_registry/

shared/schemas/
├── skill_creation.py
├── skill_manifest.py
└── related skill lifecycle schemas

tests/
├── data_ingest/
├── service/
└── skill_library/
```

**Structure Decision**: Create `modules/skill_lifecycle` because lifecycle ownership is broader than data ingestion and narrower than orchestration. Keep old data_ingest paths only as compatibility shims. Keep local asset paths unchanged.

## Phase 0: Research

See [research.md](./research.md).

## Phase 1: Design & Contracts

See [data-model.md](./data-model.md), [contracts/skill-lifecycle-public-api.md](./contracts/skill-lifecycle-public-api.md), and [quickstart.md](./quickstart.md).

### AGENTS Context

- Update `AGENTS.md` spec-kit pointer to `specs/012-skill-lifecycle-boundary/plan.md`.
- Keep `.specify/feature.json` aligned with `specs/012-skill-lifecycle-boundary`.

## Implementation Strategy

### Increment 1: Module extraction and imports

- Create `modules/skill_lifecycle` and move current skill registry/provider implementation ownership into it.
- Rewrite internal imports to use `modules.skill_lifecycle`.
- Keep storage paths under `skills/` unchanged.

### Increment 2: Compatibility and shared contracts

- Convert old data_ingest skill lifecycle modules into forwarding shims.
- Update shared skill schemas so they own shared contracts and do not import data_ingest internals.
- Keep `modules.data_ingest.public_api` forwarding skill lifecycle calls for compatibility.

### Increment 3: Orchestration and docs

- Update runtime tools to use `modules.skill_lifecycle.public_api`.
- Update architecture docs and module READMEs to state the new ownership.

### Increment 4: Validation and cleanup

- Run targeted automated regressions and import checks.
- Attempt real LLM and SkillsMP validation using configured environment.
- Ensure generated caches and runtime artifacts are not staged.

## Validation Plan

### Automated Validation

```bash
.venv/bin/pytest tests/skill_library/test_creation_framework.py tests/skill_library/test_skill_acquisition.py tests/skill_library/test_skill_sources.py tests/skill_library/test_second_level_skill.py -q
.venv/bin/pytest tests/data_ingest/test_service.py tests/service/test_data_ingest_fetch_tool.py tests/service/test_api_startup_import.py -q
.venv/bin/python -c "import modules.skill_lifecycle.public_api; import modules.data_ingest; import modules.orchestration.runtime.tools.skill_registry; import apps.api.main"
```

### Real-Scene Validation

1. Load `.env` and use the repository's configured real model path to send a natural-language need through the P2-2 acquisition decision chain.
2. Use `SKILLSMP_API_KEY`, `SKILLSMP_API_BASE`, and `SKILLSMP_AUTH_SCHEME` to attempt real SkillsMP remote search and confirmed install.
3. Run a controlled P2-1 skill creation sample and verify the created skill can execute.
4. Run P2-2 local hit, remote hit with confirmation/install, and creation fallback paths.
5. Assemble and execute a P2-3 second-level skill from existing first-level refs.
6. If any real provider/network/credential step fails, record the exact stage and blocker; do not replace the result with mocks.

### Re-check Constitution After Design

Pass. The design remains a boundary refactor, preserves accepted behavior, keeps governance and validation explicit, and excludes P2-4 personal space, Market, Scheduler, full retrieval, auto orchestration, memory, recommendation, and P1 rewrite.
