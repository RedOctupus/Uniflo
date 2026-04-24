# Research: P2-4A Skill Lifecycle Module Boundary Refactor

## Decision 1: Create `modules/skill_lifecycle`

**Decision**: Introduce `modules/skill_lifecycle` as the owner of registry, local library, parser, factory, creation, acquisition, sources/providers, usability verification, and second-level definition lifecycle.

**Rationale**: These capabilities manage skill lifecycle assets and supply chains. They are not data source connectors/adapters and should not remain under `data_ingest` before personal space or Market work.

**Alternatives considered**:

- Keep under `modules/data_ingest`: rejected because it preserves the current semantic drift.
- Move to orchestration: rejected because orchestration should run workflows/tools, not own skill asset lifecycle.
- Create `modules/skill_assets`: rejected because this slice is not implementing full assetization or personal space.

## Decision 2: Preserve compatibility via forwarding shims

**Decision**: Leave old `modules.data_ingest` and `modules.data_ingest.skill_registry` entries as forwarding compatibility surfaces.

**Rationale**: P1, P2-1, P2-2, P2-3, and existing tests still import old paths. A shim layer allows incremental migration without a synchronized rewrite.

**Alternatives considered**:

- Hard break old imports: rejected because it violates accepted behavior preservation.
- Duplicate implementation in both modules: rejected because it risks divergent behavior.

## Decision 3: Keep local storage paths unchanged

**Decision**: Continue using `skills/default`, `skills/user`, and `skills/second_level`.

**Rationale**: This is a module ownership refactor, not an asset storage migration. Changing storage paths would turn the slice into P2-4 assetization.

**Alternatives considered**:

- Move skill assets under `modules/skill_lifecycle`: rejected because `skills/` is the repository-level asset library.
- Introduce personal-space paths now: rejected as explicitly out of scope.

## Decision 4: Shared schemas own shared skill contracts

**Decision**: Move shared skill manifest/capability models into shared schema modules or re-export them from shared-owned definitions, avoiding imports from `modules.data_ingest.skill_registry`.

**Rationale**: `shared/schemas` must not reverse-import private module internals, especially from a compatibility shim.

**Alternatives considered**:

- Keep importing from data_ingest: rejected because it preserves the boundary violation.
- Import from the new skill_lifecycle implementation: acceptable only for transitional type aliases, but shared-owned definitions are preferred for stable contracts.

## Decision 5: Runtime tools depend on public API

**Decision**: Update orchestration runtime skill tools to import from `modules.skill_lifecycle.public_api`.

**Rationale**: Runtime tool wrappers should use public lifecycle capabilities and avoid deep module paths.

**Alternatives considered**:

- Continue importing from `modules.data_ingest`: rejected because new work would keep treating data_ingest as the lifecycle owner.
