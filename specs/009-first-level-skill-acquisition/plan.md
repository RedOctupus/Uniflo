# Implementation Plan: First-level Skill Retrieval And Acquisition

**Branch**: `009-first-level-skill-acquisition` | **Date**: 2026-04-24 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/009-first-level-skill-acquisition/spec.md`

## Summary

Implement P2-2 as one service-owned first-level skill acquisition workflow. The service accepts a structured request, searches local runnable first-level skills first, searches remote first-level sources only after local miss, installs a selected remote hit, verifies the installed skill through the local source, and falls back to P2-1 controlled local creation when remote acquisition cannot supply a runnable skill. Each branch appends a structured explanation step. The slice also adds a runtime tool wrapper, focused tests, deterministic fake-remote validation, and documentation that explicitly defers P2-3 and later work.

## Technical Context

**Language/Version**: Python 3.12+, Markdown
**Primary Dependencies**: Pydantic, pytest, existing `modules.data_ingest.skill_registry`, existing skill source interfaces, P2-1 `SkillCreationService`, runtime tool base classes
**Storage**: Filesystem-backed local skills under `skills/user/` and `skills/default/`; no new database storage
**Testing**: pytest unit/service-style tests under `tests/skill_library/`, plus import/startup checks
**Target Platform**: Local Uniflo backend/runtime environment on macOS/Linux
**Project Type**: Layered Python backend service with runtime tool wrappers
**Performance Goals**: Local-hit path should not invoke remote sources; remote acquisition should run synchronously and stop after the first verified installed hit
**Constraints**: Must stay inside P2-2; no second-level skill assembly/execution, no assetization, no HTTP route or CLI command, no P1 mainline rewrite, no raw provider payload/secret/stack trace exposure
**Scale/Scope**: One new schema module, one acquisition service, one runtime tool, additive public API export, targeted docs/tests

## Constitution Check

- **Product positioning**: Pass. The feature directly strengthens Uniflo's reusable skill supply chain for real task fulfillment.
- **Reference boundary**: Pass. The work is derived from internal P2 roadmap docs and existing repository source interfaces; no external architecture is copied.
- **Spec readiness**: Pass. The spec defines scope, non-goals, user stories, workflow, failure branches, contracts, validation, and measurable outcomes.
- **Governance-sensitive scope**: Pass. The feature touches skill orchestration and remote acquisition explanation, and the spec bounds privacy, auditability, and P2 ordering.
- **Incremental delivery**: Pass. Work splits into contracts/foundation, local/remote acquisition, creation fallback/runtime tool, and docs/validation.
- **Validation**: Pass. Tests and deterministic validation cover each accepted branch and bounded failure behavior.

## Project Structure

### Documentation (this feature)

```text
specs/009-first-level-skill-acquisition/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── first-level-acquisition.md
└── tasks.md
```

### Source Code (repository root)

```text
docs/
└── architecture/

modules/
├── data_ingest/
│   ├── public_api.py
│   └── skill_registry/
│       ├── acquisition_service.py
│       └── sources/
└── orchestration/
    └── runtime/
        └── tools/
            └── skill_registry.py

shared/
└── schemas/
    └── skill_acquisition.py

tests/
└── skill_library/
    └── test_skill_acquisition.py
```

**Structure Decision**: Keep acquisition policy in `modules/data_ingest/skill_registry/`, because this slice is skill supply rather than run lifecycle. Keep the runtime tool as a thin wrapper over the public API. Keep testing near existing skill registry/source coverage.

## Phase 0: Research

1. Confirm source reuse boundaries:
   - `LocalSkillSource` is authoritative for local search, inspect, install no-op, and runnable eligibility.
   - `SkillsMPSource` and `SkillHubSource` are default remote sources.
   - `GithubSkillSource` is only useful when an explicit GitHub URL/source reference is provided.
   - `SkillCreationService` is the only creation fallback.
2. Confirm result semantics:
   - `local_hit`, `remote_install`, and `local_create_fallback` are success statuses.
   - `failed` is returned only when all permitted branches cannot supply a runnable first-level skill.
3. Confirm explanation policy:
   - Every branch appends a bounded explanation step.
   - Remote exceptions are summarized as safe blocked reasons.
   - Candidate summaries include source type/ref/name/state and do not include raw provider payloads.
4. Confirm validation:
   - Deterministic fake remote sources are required for validation.
   - Live remote validation is optional and environment-dependent.

## Phase 1: Design & Contracts

### Data Model Changes

Add `shared/schemas/skill_acquisition.py` with:

- `SkillAcquisitionStage`
- `SkillAcquisitionStatus`
- `SkillAcquisitionExplanationStep`
- `SkillAcquisitionRequest`
- `SkillAcquisitionResult`

### Contract Changes

- Add one internal service contract document in `contracts/first-level-acquisition.md`.
- Add `modules.data_ingest.public_api.acquire_first_level_skill(request)`.
- Add runtime tool `skill_first_level_acquire` in `modules/orchestration/runtime/tools/skill_registry.py`.
- Export new schemas through `shared/schemas/__init__.py` if that boundary exists.

### AGENTS Context

- Update `AGENTS.md` spec-kit pointer to `specs/009-first-level-skill-acquisition/plan.md`.
- Keep `.specify/feature.json` aligned with `specs/009-first-level-skill-acquisition`.

## Design Decisions

### Decision 1: Use a service coordinator rather than embedding policy in sources

Local and remote sources remain primitive source adapters. The new acquisition service owns ordering, fallback, explanation, and result shaping.

### Decision 2: Verify installed remote skills locally before success

Remote install is only accepted after the installed skill can be loaded and marked runnable by the local source. This keeps remote acquisition compatible with local execution expectations.

### Decision 3: Continue after remote install blocked when creation fallback is enabled

An install blocked branch records `failure`/blocked explanation details, then proceeds to creation fallback if the request allows fallback. If fallback is disabled or fails, the final result is `failed`.

### Decision 4: Keep GitHub explicit

GitHub keyword search remains unsupported, so GitHub participates only when the request provides an explicit `remote_source_ref` URL and includes GitHub in `remote_sources`.

### Decision 5: Keep runtime tool thin

The runtime tool validates input, calls `acquire_first_level_skill`, and serializes the same contract. It does not introduce second-level execution or a new run mainline.

## Implementation Strategy

### Increment 1: Contract and service foundation

- Add acquisition schemas and exports.
- Add `SkillAcquisitionService` constructor with injectable local source, source manager, creation service, and remote source allowlist.
- Add explanation helper and safe candidate summarization.

### Increment 2: Local and remote acquisition

- Implement local search and local hit return.
- Implement remote source ordering and source lookup.
- Implement remote hit selection, installation, local eligibility verification, and blocked handling.

### Increment 3: Creation fallback, runtime tool, docs

- Call P2-1 `SkillCreationService` for controlled fallback.
- Add public API and runtime tool entry.
- Add tests, quickstart validation, and architecture/skills README updates.

## Validation Plan

### Automated Validation

Run:

```bash
.venv/bin/pytest \
  tests/skill_library/test_skill_acquisition.py \
  tests/skill_library/test_creation_framework.py \
  tests/skill_library/test_skill_sources.py \
  -q
```

Also run startup/import checks:

```bash
.venv/bin/python -c "import modules.orchestration.runtime.tools.skill_registry"
.venv/bin/python -c "import apps.api.main"
```

### Real-Scene Validation

1. Use a temporary local library and deterministic fake remote source.
2. Validate local-hit behavior does not call remote or creation fallback.
3. Validate local miss plus fake remote hit installs a skill and returns `remote_install`.
4. Validate local miss plus remote miss invokes P2-1 creation fallback.
5. Optionally validate live SkillsMP/SkillHub only when credentials/network are available; record environment blockers separately.

### Re-check Constitution After Design

Pass. The design remains Uniflo-specific, spec-first, incremental, privacy-bounded, and strictly scoped to P2-2 first-level skill supply.
