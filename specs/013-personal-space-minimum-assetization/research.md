# Research: P2-4 Personal Space Minimum Assetization

## Decision 1: Add `modules/personal_space`

**Decision**: Create a new `modules/personal_space` module for user-owned reusable asset instances.

**Rationale**: Personal space is neither skill definition lifecycle nor execution trace storage. It owns the user's saved instance metadata and lifecycle around reusable capabilities.

**Alternatives considered**:

- Keep assets in `modules/audit_trace/store/workflow_store.py`: rejected because that would keep expanding audit/workflow storage into personal-space business logic.
- Put personal space in `modules/skill_lifecycle`: rejected because skill lifecycle owns definitions and acquisition, not per-user saved instances.
- Put personal space in `modules/data_ingest`: rejected because data_ingest only owns data connector/fetch behavior after P2-4A.

## Decision 2: Store references, not run results

**Decision**: A personal second-level asset stores `source_second_level_skill_id` plus metadata and provenance.

**Rationale**: P2-4 must prove assetization of reusable capability. A completed run result is evidence, not a reusable executable skill.

**Alternatives considered**:

- Save from a completed run and generate a second-level template: rejected as legacy compatibility only.
- Copy full second-level definition into personal space: rejected because it creates duplicate lifecycle ownership and complicates updates.

## Decision 3: Validate through skill lifecycle public API

**Decision**: Save validation calls `modules.skill_lifecycle.public_api.load_second_level_skill`; execution calls `execute_second_level_skill`.

**Rationale**: P2-4A established `skill_lifecycle` as the owner of second-level definitions and execution. Personal space should not import service internals or infer definition validity itself.

**Alternatives considered**:

- Read files under `skills/second_level` directly: rejected because it bypasses the public lifecycle boundary.
- Execute first-level skills directly from personal space: rejected because it would duplicate P2-3 execution behavior and audit evidence handling.

## Decision 4: Use local personal-space-owned SQLite

**Decision**: Use a small local SQLite store owned by `modules/personal_space`, with injectable path for tests.

**Rationale**: The repository already uses local SQLite for persistent runtime state, and this slice is local-only. A dedicated store prevents new personal-space logic from entering `workflow_store.py`.

**Alternatives considered**:

- JSON files: acceptable for very small data, but less convenient for list/update/delete and user filtering.
- Existing workflow store: rejected because it violates the module boundary.

## Decision 5: Keep old asset routes as legacy compatibility

**Decision**: Existing `/assets/second_level_skill` routes remain legacy run/template-era compatibility unless adapted to call the new personal-space API explicitly.

**Rationale**: Existing tests/frontend prototypes may still rely on those routes. P2-4 introduces a clearer personal-space boundary rather than silently changing old semantics.

**Alternatives considered**:

- Remove old routes: rejected because it risks unrelated compatibility regressions.
- Treat old routes as the primary P2-4 boundary: rejected because they save from completed runs and do not represent the new reusable reference model.
