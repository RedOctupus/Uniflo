# Data Model: P2-4A Skill Lifecycle Module Boundary Refactor

## Module Boundary Entities

### SkillLifecyclePublicAPI

- Stable recommended import surface for lifecycle callers.
- Provides registry, load, register, factory creation, controlled creation, acquisition, second-level load/assembly/execution operations.
- Does not own data connector or DataResult fetching behavior.

### SkillLifecycleImplementation

- Owns current lifecycle implementation modules:
  - registry/local library
  - parser/parser utilities
  - factory
  - creation service
  - acquisition service
  - sources/source manager
  - remote provider clients
  - usability verifier
  - second-level service
- Uses existing skill storage paths.

### DataIngestCompatibilityForwarder

- Preserves old public names and old package imports.
- Delegates to `modules.skill_lifecycle`.
- Must not become a second implementation.

### SharedSkillContracts

- Shared Pydantic contracts for skill manifests, creation, acquisition, and second-level lifecycle.
- Must not import `modules.data_ingest.skill_registry` internals.

## State Transitions

- Existing caller imports old data_ingest skill path -> compatibility forwarder resolves -> new skill lifecycle implementation executes.
- New caller imports skill lifecycle public API -> implementation executes directly.
- Shared schema import -> shared contract loads without importing data_ingest implementation.

## Validation Rules

- Old and new imports may be used in the same process.
- Public API behavior must match previous result contracts.
- Compatibility shims must avoid eager imports that create startup cycles.
- No storage path migration is allowed in this slice.
