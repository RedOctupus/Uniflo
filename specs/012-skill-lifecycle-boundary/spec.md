# Feature Specification: P2-4A Skill Lifecycle Module Boundary Refactor

**Feature Branch**: `012-skill-lifecycle-boundary`  
**Created**: 2026-04-24  
**Status**: Draft  
**Input**: User description: "P2-4A Skill Lifecycle Module Boundary Refactor: move skill lifecycle ownership out of data_ingest before P2-4 personal space/minimum assetization while preserving P1, P2-1, P2-2, and P2-3 behavior."

## Product Fit & Scope *(mandatory)*

**Uniflo Goal Alignment**: This slice protects Uniflo's intent-to-execution path by making skill lifecycle ownership explicit before personal space, Market, Scheduler, and second-level retrieval work begins. It keeps data access, skill lifecycle, and orchestration responsibilities distinct so future assetization can build on stable public boundaries rather than deep module internals.

**In Scope**:

- Establish an independent skill lifecycle module boundary for first-level skill registry, local library, parsing, factory, controlled creation, first-level acquisition, source/provider management, usability verification, and minimum second-level skill definition assembly/execution.
- Preserve existing P1, P2-1, P2-2, and P2-3 user-visible behavior through compatibility forwarding from old data_ingest skill entrypoints.
- Make the new skill lifecycle public API the recommended entry for orchestration and future modules.
- Remove shared skill schema dependence on data_ingest internal implementation modules.
- Update tests, architecture docs, module READMEs, and spec-kit artifacts to document the boundary.

**Out of Scope**:

- P2-4 personal space or minimum assetization implementation.
- Market implementation.
- Scheduler implementation.
- Full second-level skill retrieval or acquisition closure.
- Second-level automatic orchestration, task splitting, or dependency graphing.
- Memory, recommendation, self-learning, or personalization logic.
- P1 run mainline rewrite.
- User-visible behavior changes for P2-1, P2-2, or P2-3.
- Broad cleanup of unrelated historical code.

**External References**:

- Existing P2-1/P2-2/P2-3 spec-kit artifacts -> Adapt -> Preserve accepted behavior while moving ownership boundaries.
- Existing module ownership docs -> Adapt -> Clarify that data_ingest no longer owns skill lifecycle assets.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Maintain Existing Skill Flows (Priority: P1)

As an existing caller of P1/P2 skill flows, I need skill creation, first-level acquisition, and second-level assembly/execution to continue working after the boundary refactor.

**Why this priority**: This is a structural slice; its value depends on preserving accepted behavior while changing ownership.

**Independent Test**: Run the P2-1, P2-2, and P2-3 regression tests plus import checks against both new and compatibility entries.

**Acceptance Scenarios**:

1. **Given** existing P2-1 creation callers, **When** controlled skill creation runs, **Then** the same skill creation behavior and result contracts remain available.
2. **Given** existing P2-2 acquisition callers, **When** local hit, remote confirmation/install, and creation fallback paths run, **Then** the same acquisition statuses and safety gates remain available.
3. **Given** existing P2-3 second-level callers, **When** assembly and execution run, **Then** persisted definitions, execution output, artifacts, and audit relations remain compatible.

---

### User Story 2 - Use New Skill Lifecycle Boundary (Priority: P2)

As an orchestration/runtime maintainer, I need a clear skill lifecycle public API so new runtime tools and future P2-4 work do not depend on data_ingest internals.

**Why this priority**: Future personal space, Market, Scheduler, and retrieval work need a stable lifecycle boundary before they can be designed safely.

**Independent Test**: Import and call the new public API for registry, creation, acquisition, and second-level lifecycle operations without importing data_ingest skill internals.

**Acceptance Scenarios**:

1. **Given** a caller imports `modules.skill_lifecycle.public_api`, **When** it uses skill registry, creation, acquisition, or second-level lifecycle entries, **Then** the recommended boundary is available.
2. **Given** orchestration runtime tools start up, **When** they import skill lifecycle helpers, **Then** they prefer the new public API and do not bind to data_ingest internal paths.
3. **Given** shared skill schemas load, **When** they are imported independently, **Then** they do not reverse-import data_ingest skill registry internals.

---

### User Story 3 - Preserve Compatibility During Migration (Priority: P3)

As a maintainer of existing callers, I need old data_ingest skill lifecycle entrypoints to remain usable during this transition.

**Why this priority**: Compatibility prevents this boundary refactor from forcing a broad synchronized rewrite.

**Independent Test**: Import old data_ingest skill registry paths and verify they forward to the new lifecycle implementation without breaking startup.

**Acceptance Scenarios**:

1. **Given** code imports `modules.data_ingest`, **When** skill lifecycle helpers are accessed through existing public names, **Then** they forward to the new implementation.
2. **Given** code imports `modules.data_ingest.skill_registry`, **When** registry/factory/service names are accessed, **Then** compatibility shims preserve old behavior.
3. **Given** API startup imports `apps.api.main`, **When** all module imports resolve, **Then** no circular import is introduced.

---

### Edge Cases

- Shared schemas are imported before any runtime module initialization.
- Old and new entrypoints are imported in the same process.
- Remote provider credentials or network are unavailable during live validation.
- Compatibility shims are used by tests that still reference old module paths.
- Generated Python caches or runtime validation artifacts are present locally but must not be staged.

## Core Workflow *(mandatory)*

- **Trigger**: A maintainer performs the P2-4A structural boundary refactor before P2-4 personal space/minimum assetization.
- **Main path**:
  1. Create the new skill lifecycle module and public API.
  2. Move current skill lifecycle implementation ownership into the new module.
  3. Leave old data_ingest skill lifecycle entrypoints as forwarding compatibility surfaces.
  4. Update orchestration runtime tools to depend on the new public API.
  5. Update shared skill schemas, tests, docs, and spec-kit artifacts.
  6. Run automated and real-environment validation for P2-1/P2-2/P2-3 behavior.
- **Affected modules**: `modules/skill_lifecycle`, `modules/data_ingest`, `modules/orchestration`, `shared/schemas`, `tests`, `docs`, `specs`, `AGENTS.md`.
- **Failure and partial-result behavior**: Automated regressions must fail loudly. Real network/credential validation may be blocked by environment, but the attempt must record request stage, failure reason, and whether the blocker is credential, network, provider, or sandbox related.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST provide `modules.skill_lifecycle.public_api` as the recommended skill lifecycle entrypoint.
- **FR-002**: System MUST keep first-level skill registry, local library, parser, factory, controlled creation, first-level acquisition, source management, SkillsMP provider integration, usability verification, and second-level lifecycle services under the skill lifecycle boundary.
- **FR-003**: System MUST keep data_ingest responsible for data source connectors, adapters, `DataResult`, and data fetching rather than skill lifecycle ownership.
- **FR-004**: System MUST preserve compatibility forwarding for existing `modules.data_ingest` public skill lifecycle names.
- **FR-005**: System MUST preserve compatibility forwarding for necessary `modules.data_ingest.skill_registry` import paths.
- **FR-006**: System MUST update orchestration runtime skill tools to prefer the new skill lifecycle public API.
- **FR-007**: System MUST update shared skill schemas so they do not import data_ingest skill registry implementation internals.
- **FR-008**: System MUST preserve P2-1 controlled skill creation behavior.
- **FR-009**: System MUST preserve P2-2 first-level acquisition behavior, including local search, remote search, confirmation before install, remote install verification, and local creation fallback.
- **FR-010**: System MUST preserve P2-3 minimum second-level skill assembly and execution behavior.
- **FR-011**: System MUST keep `apps/api/main.py` import startup free of new circular dependencies.
- **FR-012**: System MUST update architecture docs and module READMEs to describe data_ingest, skill_lifecycle, and orchestration ownership boundaries.
- **FR-013**: System MUST update tests to use the new recommended import paths while retaining compatibility coverage for old entrypoints.
- **FR-014**: System MUST not stage generated caches, logs, workspace artifacts, validation artifacts, or other runtime outputs.

### Key Entities *(include if feature involves data)*

- **Skill Lifecycle Public API**: Stable entrypoint for lifecycle operations used by orchestration and future P2-4 modules.
- **Compatibility Forwarder**: Old data_ingest import surface that delegates to the skill lifecycle module.
- **Skill Source Provider**: Local, SkillsMP, SkillHub, GitHub, or similar source adapter that participates in first-level acquisition.
- **Second-Level Skill Definition Lifecycle**: Minimum assembly, load, and execution ownership for formal second-level definitions.

### Governance Requirements *(include if applicable)*

- **GR-001**: Real network and credential validation must be attempted before reporting environment-blocked results.
- **GR-002**: Validation reporting must not expose secrets, raw credentials, or unrestricted provider payloads.
- **GR-003**: The slice must document that personal space, Market, Scheduler, and assetization are not implemented here.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: New public import `modules.skill_lifecycle.public_api` succeeds.
- **SC-002**: Compatibility imports `modules.data_ingest`, `modules.data_ingest.skill_registry`, `modules.orchestration.runtime.tools.skill_registry`, and `apps.api.main` succeed.
- **SC-003**: P2-1, P2-2, P2-3, data_ingest regression, and API startup tests pass or have documented environment blockers.
- **SC-004**: Existing P2-1/P2-2/P2-3 user-visible result contracts remain unchanged.
- **SC-005**: Required architecture docs and READMEs describe the new boundary.
- **SC-006**: Real LLM and SkillsMP validation are attempted and either pass or record specific blocker details without using mocks as substitutes.

## Assumptions

- `modules/skill_lifecycle/` is the target module name because it most directly describes the lifecycle responsibility being extracted.
- Existing local skill storage paths under `skills/default`, `skills/user`, and `skills/second_level` remain unchanged.
- Compatibility shims are acceptable for old import paths during this transition.
- This slice may update tests and docs broadly enough to reflect ownership, but it will avoid unrelated cleanup.
