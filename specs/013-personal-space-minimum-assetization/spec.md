# Feature Specification: P2-4 Personal Space Minimum Assetization

**Feature Branch**: `013-personal-space-minimum-assetization`  
**Created**: 2026-04-24  
**Status**: Draft  
**Input**: User description: "P2-4 Personal Space Minimum Assetization: save validated P2-3 executable second-level skills as local reusable personal assets, then list, view, update, disable/delete, and execute them again."

## Product Fit & Scope *(mandatory)*

**Uniflo Goal Alignment**: This slice lets Uniflo turn a verified executable second-level skill into a user-owned reusable local asset. It completes the minimum local personal-space loop after P2-1 creation, P2-2 acquisition, P2-3 second-level assembly/execution, and P2-4A lifecycle boundary extraction, without starting Market, Scheduler, full second-level retrieval, or automatic orchestration.

**In Scope**:

- Save an existing, loadable, reusable P2-3 second-level skill as a personal asset for a user.
- List personal second-level skill assets by `user_id`.
- View a single personal asset with source second-level skill id, provenance, status, tags, and timestamps.
- Update display name, description, and tags.
- Disable or delete an asset so it is no longer executable.
- Execute an active personal asset by delegating to the referenced P2-3 second-level skill.
- Add a minimal runtime/API entry so the main chain or frontend can call personal-space operations later.
- Document personal-space ownership and mark old `/assets/second_level_skill` behavior as legacy compatibility.

**Out of Scope**:

- Market publish, search, install, governance, or remote asset sharing.
- Scheduler, background jobs, recurring execution, or job triggers.
- Full second-level skill retrieval/acquisition.
- P2-6 "search second-level first, then fallback to first-level acquisition" flow.
- Second-level automatic orchestration, task decomposition, dependency graph reasoning, or multi-skill automatic pipeline construction.
- Memory, recommendation, self-learning, or user preference learning.
- P1 run mainline rewrites.
- Changes to accepted P2-1, P2-2, P2-3, or P2-4A behavior.
- Saving a completed run result as if it were an executable second-level skill.

**External References**:

- Hermes persistent personal space -> Adapt -> Uniflo only implements local user-owned reusable second-level skill assets for this slice; it does not copy Hermes memory, recommendations, sharing, or scheduling behavior.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Save A Reusable Second-Level Skill (Priority: P1)

As a user or service caller, I need to save a validated executable P2-3 second-level skill into my personal space so I can reuse the capability later.

**Why this priority**: Without a correct save boundary, personal space could become another run-result archive and fail the core assetization goal.

**Independent Test**: Assemble or load a P2-3 second-level skill, save it with a `user_id`, then verify the stored asset references the same `second_level_skill_id` and contains user-visible metadata.

**Acceptance Scenarios**:

1. **Given** an active P2-3 second-level skill, **When** it is saved to personal space, **Then** a personal asset is created with `source_second_level_skill_id`, user metadata, provenance, and timestamps.
2. **Given** a missing or inactive second-level skill id, **When** save is requested, **Then** the system returns a structured failure and stores no asset.

---

### User Story 2 - Manage Personal Assets (Priority: P2)

As a user or service caller, I need to list, inspect, rename, retag, disable, and delete my personal second-level skill assets so the personal space remains understandable and controllable.

**Why this priority**: A saved asset is only useful if it can be found, understood, and managed by its owner.

**Independent Test**: Save multiple assets for a user, list them, fetch one detail record, update metadata, disable it, and delete it.

**Acceptance Scenarios**:

1. **Given** saved assets for multiple users, **When** assets are listed for one `user_id`, **Then** only that user's assets are returned.
2. **Given** a saved asset, **When** display name, description, or tags are updated, **Then** detail reads show the updated values and a newer `updated_at`.
3. **Given** an active asset, **When** it is disabled or deleted, **Then** it is no longer executable.

---

### User Story 3 - Execute From Personal Space (Priority: P3)

As a user or service caller, I need to run a personal-space asset again so I can prove the saved item is a reusable capability and not a static result.

**Why this priority**: Re-execution closes the assetization loop and proves the saved object delegates to P2-3 execution.

**Independent Test**: Execute an active saved personal asset and verify the result is the P2-3 second-level execution result for the referenced `source_second_level_skill_id`.

**Acceptance Scenarios**:

1. **Given** an active personal asset, **When** execution is requested with valid inputs, **Then** the system executes the referenced second-level skill through `skill_lifecycle`.
2. **Given** a disabled or deleted personal asset, **When** execution is requested, **Then** the system returns a structured failure and does not call second-level execution.

### Edge Cases

- Save request references a missing, corrupt, or inactive second-level skill definition.
- Save request omits required user or display metadata.
- Asset belongs to a different user than the caller.
- Disable/delete is requested for an already disabled or missing asset.
- Underlying P2-3 execution fails; personal space must return the delegated structured failure without hiding provenance.

## Core Workflow *(mandatory)*

- **Trigger**: A caller has a known P2-3 `second_level_skill_id` after assembly/execution validation and requests personal-space save.
- **Main path**:
  1. Personal space receives `SavePersonalAssetRequest`.
  2. It loads the second-level definition through `modules.skill_lifecycle.public_api.load_second_level_skill`.
  3. It rejects missing, invalid, or non-reusable definitions.
  4. It persists a user-owned personal asset that references the original `second_level_skill_id`.
  5. List/detail/update/disable/delete operate on the personal-space store by `user_id`.
  6. Execute loads the asset, verifies it is active, and delegates to `modules.skill_lifecycle.public_api.execute_second_level_skill`.
- **Affected modules**: `shared/schemas`, `modules/personal_space`, `modules/orchestration` runtime/API adapter, `modules/skill_lifecycle` public API calls, docs/spec artifacts, tests.
- **Failure and partial-result behavior**: Save and execution failures are structured, bounded, and non-mutating when validation fails. Personal space does not own audit evidence; P2-3 execution continues to write run/artifact/trace evidence through existing audit stores.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST define shared personal-space contracts for second-level skill assets, save requests, list/detail/update results, execution results, and structured failures.
- **FR-002**: System MUST add `modules/personal_space` as the owner of personal asset business logic and storage.
- **FR-003**: System MUST save only references to existing P2-3 second-level skill definitions via `source_second_level_skill_id`.
- **FR-004**: System MUST validate a save request by loading the second-level skill through `modules.skill_lifecycle.public_api.load_second_level_skill`.
- **FR-005**: System MUST reject save requests for missing, invalid, or non-active/non-reusable second-level skill definitions without storing an asset.
- **FR-006**: Personal assets MUST record `user_id`, `display_name`, `description`, `tags`, `status`, `source_second_level_skill_id`, optional `source_run_id`, optional `assembly_run_id`, `created_at`, and `updated_at`.
- **FR-007**: Users MUST be able to list personal second-level skill assets filtered by `user_id`.
- **FR-008**: Users MUST be able to view one asset detail only within the matching `user_id` boundary.
- **FR-009**: Users MUST be able to update `display_name`, `description`, and `tags`.
- **FR-010**: Users MUST be able to disable or delete an asset.
- **FR-011**: Disabled or deleted assets MUST NOT execute.
- **FR-012**: Active asset execution MUST call `modules.skill_lifecycle.public_api.execute_second_level_skill` with the asset's referenced second-level skill id.
- **FR-013**: System MUST expose a minimal runtime tool or API entry for future main-chain/frontend integration.
- **FR-014**: Old `/assets/second_level_skill` routes, if kept, MUST be documented as legacy compatibility and MUST NOT be the new personal-space boundary.
- **FR-015**: System MUST NOT add new personal-space implementation or reverse dependencies under `modules/data_ingest`.
- **FR-016**: System MUST NOT expand `modules/audit_trace/store/workflow_store.py` with new personal-space domain responsibilities except for legacy compatibility reads if unavoidable.

### Key Entities *(include if feature involves data)*

- **PersonalSpaceSecondLevelSkillAsset**: User-owned reusable asset instance pointing to a P2-3 second-level skill definition.
- **SavePersonalAssetRequest**: Caller request to save a known second-level skill id with user metadata and optional provenance.
- **PersonalAssetResult/List/Detail**: Structured responses for creation, lookup, mutation, and execution.
- **PersonalAssetFailure**: Structured failure with stage, code, message, details, and recoverability.

### Governance Requirements *(include if applicable)*

- **GR-001**: Personal space MUST remain separate from Market and Scheduler boundaries.
- **GR-002**: Personal space MUST preserve provenance to the second-level skill id and optional source/assembly run ids.
- **GR-003**: Personal space MUST not represent a one-time run result as a reusable skill.
- **GR-004**: Personal-space execution evidence remains owned by P2-3 execution/audit paths, not the personal-space store.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A valid active P2-3 second-level skill can be saved and listed for the same `user_id`.
- **SC-002**: Asset detail exposes the referenced `source_second_level_skill_id`, provenance fields, status, tags, and create/update timestamps.
- **SC-003**: Metadata update changes display name, description, or tags without changing the referenced second-level skill id.
- **SC-004**: Disabled or deleted assets are rejected before second-level execution is called.
- **SC-005**: Active personal asset execution returns the P2-3 second-level execution result for the referenced skill.
- **SC-006**: Bad second-level skill ids fail save validation with no asset persisted.
- **SC-007**: P2-1, P2-2, P2-3, P2-4A, data_ingest, and API startup import regressions pass.
- **SC-008**: Real validation either completes the natural-language acquisition/assembly/save/list/detail/execute/disable flow or records the exact provider/network/credential blocker.

## Assumptions

- Personal-space storage is local-only for this slice.
- The primary module name is `modules/personal_space`.
- Hard delete or tombstone delete is acceptable if deleted assets cannot be fetched or executed.
- Authentication is not introduced in this slice; `user_id` is an explicit service/API field or existing default-user adapter value.
- Existing P2-3 second-level skill status `active` is the reusable status for P2-4 save validation.
