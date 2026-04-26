# Research: Second-level Skill Minimum Assembly / Execution

## Decision 1: Add a new executable second-level schema instead of reusing asset templates

**Decision**: Introduce `shared/schemas/second_level_skill.py` for P2-3 executable definitions.

**Rationale**: Existing `SecondLevelSkillTemplate` / `SecondLevelSkillAsset` represent saved completed runs and user assets. P2-3 needs a formal object that can be assembled before execution and later invoked directly.

**Alternatives considered**:

- Reuse `SecondLevelSkillTemplate`: rejected because it lacks execution policy, first-level refs, and bounded execution result contracts.
- Store only a run record: rejected because the object must be reusable and distinguishable from ordinary runs.

## Decision 2: Keep assembly in `modules/data_ingest/skill_registry`

**Decision**: Add `second_level_service.py` under the skill registry package.

**Rationale**: P2-3 creates a skill definition object. Orchestration owns execution adaptation, but definition assembly and local skill asset persistence belong with skill registry/data ingest.

**Alternatives considered**:

- Put assembly in orchestration: rejected because it would make skill object ownership depend on run execution.
- Put assembly in audit store: rejected because audit is evidence storage, not object construction.

## Decision 3: Support caller-declared sequential first-level refs

**Decision**: P2-3 supports `single_first_level_skill` compatibility and `explicit_sequential_first_level_skills` for caller-declared refs. The real three-source acceptance path uses exactly three refs.

**Rationale**: Automatically choosing refs, splitting tasks, graphing dependencies, or adapting intermediate data are P3 orchestration concerns. Executing a fixed list already supplied by the caller is still a controlled object/runtime boundary and is required to prove a second-level skill can compose multiple first-level skills without implementing retrieval or orchestration.

**Alternatives considered**:

- Auto-compose refs from goal text: rejected because that is retrieval/orchestration.
- Auto-select refs from goal text: rejected because that is retrieval/orchestration.
- Support arbitrary DAG execution: rejected because that is P3 pipeline behavior.

## Decision 4: Store definitions under `skills/second_level`

**Decision**: Persist `definition.json` under `skills/second_level/<second_level_skill_id>/`.

**Rationale**: This keeps second-level definitions local and executable without mixing them into first-level skill roots or user asset tables.

**Alternatives considered**:

- Store in `skills/user`: rejected because first-level registry scans skill bundles there.
- Store only in SQLite: rejected because the current skill registry pattern is filesystem-first for local skill definitions.

## Decision 5: Use existing run store artifact and audit APIs

**Decision**: Execution creates a run and writes `ArtifactRef` plus `AuditRelationRef` rows through `RunStore`.

**Rationale**: P1 already established run-owned traceability. P2-3 can add second-level relations without a new audit backend.

**Alternatives considered**:

- Add a second audit store: rejected as duplicate infrastructure.
- Only return relations in memory: rejected because acceptance requires queryable evidence.

## Decision 6: Defer full second-level retrieval

**Decision**: Roadmap will place full second-level retrieval after local assetization and Market/Scheduler minimum expansion.

**Rationale**: Retrieval must be complete, including local asset pool and remote/Market surfaces. A local-only half implementation would violate the user's boundary.

**Alternatives considered**:

- Implement local second-level search now: rejected because it would be an incomplete retrieval chain.
