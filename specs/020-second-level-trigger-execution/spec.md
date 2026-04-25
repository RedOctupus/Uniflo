# Feature Specification: P2-7 Second-Level Trigger Execution

**Feature Branch**: `020-second-level-trigger-execution`  
**Created**: 2026-04-25  
**Status**: Draft  
**Input**: User description: "P2-7: add minimum scheduled or triggered execution for saved personal-space second-level skills"

## Product Fit & Scope *(mandatory)*

**Uniflo Goal Alignment**: This feature lets users turn an already saved reusable second-level skill into an automatic personal capability that runs at a user-approved time. It extends the completed P2 skill, personal-space, and natural-language interaction chain while preserving traceability, explicit confirmation, real-provider validation, and local execution boundaries.

**In Scope**:

- Trigger records for active personal-space second-level skill assets.
- Time-based one-shot, recurring daily, and recurring weekly schedules.
- Trigger lifecycle management: create, list, detail, pause, resume, disable, delete, run due, and manual fire.
- Trigger execution through the existing personal-space and second-level skill execution path.
- Structured run result summaries, run ids, artifact references, status, and structured failures.
- Minimal natural-language trigger creation and control in `/api/chat` with confirmation gates.
- Runtime tools for trigger creation, query, control, due-run, and manual fire.
- Documentation, quickstart evidence, roadmap and capability matrix updates for P2-7.

**Out of Scope**:

- Market, Store, user publishing, login, identity, permissions, or remote distribution.
- Remote second-level skill retrieval.
- P3 memory, recommendation, learning, or memory-aware dialog policy.
- Full LLM dialog policy or complex multi-intent conversation management.
- Formal first-level renderer skill productization.
- Complex event or condition engine beyond deterministic time schedules.
- Cross-device, distributed, or persistent worker-cluster scheduler semantics.
- Mock skill execution as evidence for real validation success.
- Repository-wide OpenManus legacy renaming.

**External References** *(required if inspired by another project)*:

- None. This is a direct OpenUniflo P2 continuation of saved personal-space second-level skill execution.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Create And Inspect A Trigger (Priority: P1)

A user has a saved reusable second-level skill in personal space and wants it to run later or on a simple cadence. The system creates a trigger only for a valid active asset and makes the trigger inspectable.

**Why this priority**: Trigger creation and visibility are the minimum control plane required before any automatic execution can be trusted.

**Independent Test**: Create a one-shot trigger for a saved asset through the API and verify the trigger detail includes schedule, status, next run time, inputs, and asset reference.

**Acceptance Scenarios**:

1. **Given** an active saved personal-space asset, **When** a one-shot trigger request is submitted with a future time and inputs, **Then** the system creates an active trigger with a computed `next_run_at`.
2. **Given** an active saved personal-space asset, **When** a daily or weekly trigger request is submitted, **Then** the system creates an active trigger with the next matching run time.
3. **Given** the asset is missing or disabled, **When** a trigger create request is submitted, **Then** the system returns a structured failure and does not create an active trigger.
4. **Given** a user has multiple triggers, **When** the user lists triggers, **Then** only that user's trigger records are returned.

---

### User Story 2 - Execute Due Triggers (Priority: P1)

A trigger becomes due. The system executes the referenced saved second-level skill through the existing personal-space path, records execution evidence, and computes the next run if applicable.

**Why this priority**: This is the P2-7 minimum closed loop: saved skill, trigger, execution, and result state update.

**Independent Test**: Create a due trigger, run the deterministic tick, and verify the trigger records `last_run_at`, `last_run_id`, `last_result_summary`, artifact references, status, and `next_run_at`.

**Acceptance Scenarios**:

1. **Given** an active due one-shot trigger, **When** due triggers are run, **Then** the referenced personal-space asset is executed and the trigger is disabled after success or structured failure.
2. **Given** an active due daily trigger, **When** due triggers are run, **Then** the referenced asset is executed and `next_run_at` moves to the next day.
3. **Given** an active due weekly trigger, **When** due triggers are run, **Then** the referenced asset is executed and `next_run_at` moves to the next matching weekday.
4. **Given** the referenced asset is disabled before trigger execution, **When** the trigger fires, **Then** execution is blocked with a structured failure and the trigger stores `last_error`.

---

### User Story 3 - Manage Trigger Lifecycle (Priority: P2)

A user needs to stop, resume, disable, or remove automatic execution for a saved capability. The system updates trigger state predictably and prevents paused or disabled triggers from running.

**Why this priority**: Users must have explicit control over automatic execution.

**Independent Test**: Pause a due trigger, run due triggers, verify it is skipped; resume it, run due triggers again, and verify it can execute.

**Acceptance Scenarios**:

1. **Given** a due trigger is paused, **When** due triggers are run, **Then** the trigger is skipped and no execution occurs.
2. **Given** a paused trigger is resumed, **When** it is due, **Then** the trigger can execute.
3. **Given** a trigger is disabled, **When** due triggers are run or manual fire is requested, **Then** execution is blocked with structured status.
4. **Given** a trigger is deleted, **When** detail is requested, **Then** the system reports not found.

---

### User Story 4 - Natural-Language Trigger Management (Priority: P2)

A user asks naturally to run a saved capability tomorrow, daily, or weekly, or asks to pause or resume a scheduled task. The system guides the user through asset and schedule confirmation without requiring technical words.

**Why this priority**: P2-7 must be reachable from the P2 natural-language main interaction, but the implementation remains minimal and confirmation-gated.

**Independent Test**: Drive `/api/chat` with a saved weather asset and a request such as "每天早上 8 点帮我运行这个上海天气能力", then verify the system asks for confirmation before creating the trigger.

**Acceptance Scenarios**:

1. **Given** a natural-language trigger request identifies one saved asset and a valid time, **When** the user confirms, **Then** a trigger is created.
2. **Given** multiple saved assets may match the request, **When** the user asks for a trigger, **Then** the system asks the user to choose rather than guessing.
3. **Given** the request is missing time, frequency, asset, or required inputs, **When** the system responds, **Then** it asks for the missing information and does not create a trigger.
4. **Given** the user asks to pause or resume a trigger, **When** the target trigger is clear and the user confirms, **Then** the trigger state changes.

### Edge Cases

- A trigger references an asset that was deleted or disabled after trigger creation.
- The second-level skill definition referenced by the asset is missing or inactive.
- A trigger has invalid schedule data or a next run time that cannot be computed.
- Due-run processing encounters both successful and failed triggers in the same tick.
- Manual fire is requested for a paused, disabled, or missing trigger.
- Streaming `/api/chat` must continue to support the P2-6D main interaction and must not auto-create triggers without confirmation.

## Core Workflow *(mandatory)*

- **Trigger**: A user creates a trigger through API, runtime tool, or confirmed natural-language chat for an existing personal-space second-level skill asset.
- **Main path**:
  1. Validate user id, asset id, schedule, timezone, inputs, and trigger status.
  2. Confirm the personal-space asset exists and is active before creating or firing a trigger.
  3. Store the trigger with `next_run_at`.
  4. A deterministic tick or manual fire finds eligible active triggers.
  5. Each trigger delegates execution to the existing personal-space execution API.
  6. Execution result or structured failure updates trigger run metadata, summary, artifact refs, error, and next-run state.
  7. Lifecycle operations update state without deleting execution evidence.
- **Affected modules**: `shared/schemas`, `modules/task_triggers`, `modules/personal_space`, `modules/skill_lifecycle`, `modules/orchestration/api`, `modules/orchestration/runtime/tools`, `docs`, `specs`, and tests.
- **Failure and partial-result behavior**: Failures are structured and persisted on the trigger. One trigger failure does not stop the same tick from processing other due triggers. Mock execution cannot satisfy real validation.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST define a trigger record with trigger id, user id, asset id, trigger type, schedule or condition configuration, timezone, input values, status, last run metadata, result summary, error metadata, and timestamps.
- **FR-002**: System MUST support one-shot, recurring daily, and recurring weekly time-based triggers.
- **FR-003**: System MUST compute `next_run_at` deterministically from schedule, timezone, and current time.
- **FR-004**: System MUST create triggers only for active personal-space second-level skill assets.
- **FR-005**: System MUST provide create, list, detail, pause, resume, disable, delete, run-due, and manual-fire API operations.
- **FR-006**: System MUST provide runtime tools for creating, querying, controlling, and firing triggers with structured outputs.
- **FR-007**: System MUST execute triggers only through the existing personal-space asset execution API.
- **FR-008**: System MUST record run id, artifact references, status, result summary, last run time, next run time, and structured error for each trigger fire attempt.
- **FR-009**: System MUST skip paused triggers and block disabled triggers from automatic and manual execution.
- **FR-010**: System MUST block execution when the personal-space asset is missing, disabled, invalid, or references an inactive/missing second-level skill, and MUST persist the structured failure.
- **FR-011**: System MUST disable one-shot triggers after their fire attempt completes.
- **FR-012**: System MUST continue recurring triggers after successful or failed attempts by computing their next eligible run.
- **FR-013**: `/api/chat` MUST support minimum natural-language trigger creation and trigger control with explicit confirmation before creating or modifying triggers.
- **FR-014**: `/api/chat` MUST ask for clarification when the asset, time, frequency, or required inputs are missing or ambiguous.
- **FR-015**: Streaming `/api/chat` MUST preserve the existing P2-6D main interaction and MUST NOT bypass trigger confirmation.
- **FR-016**: System MUST update roadmap, matrix, architecture, quickstart, and spec-kit artifacts without marking P3, Market, distributed scheduler, or renderer-skill work complete.

### Key Entities *(include if feature involves data)*

- **Trigger**: User-owned schedule record for a saved personal-space second-level skill asset.
- **Trigger Schedule**: One-shot, daily, or weekly time configuration plus timezone and next-run computation.
- **Trigger Run Result**: The persisted outcome of a trigger fire attempt, including execution status, run id, artifact references, summary, and structured error.
- **Trigger Confirmation Pending State**: Temporary chat state that holds a proposed trigger or lifecycle action until the user confirms.

### Governance Requirements *(include if applicable)*

- **GR-001**: Trigger execution MUST remain local to saved personal-space assets and MUST NOT call Market or remote second-level retrieval.
- **GR-002**: Trigger execution MUST remain traceable through existing second-level run and artifact evidence.
- **GR-003**: Automatic execution MUST be user-controlled through active, paused, disabled, and deleted states.
- **GR-004**: Real validation MUST NOT count mock/demo skill execution as successful Open-Meteo validation.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Automated tests prove trigger schema validation, next-run calculation, lifecycle operations, due-run execution, manual fire, and disabled asset failure.
- **SC-002**: Automated tests prove trigger execution delegates through personal-space and second-level skill execution, recording run ids, summaries, artifacts, and structured errors.
- **SC-003**: Automated tests prove `/api/chat` trigger creation/control requires confirmation and clarifies ambiguous or incomplete requests.
- **SC-004**: Required P2-6D, personal-space, skill lifecycle, and startup regression commands pass or have concrete environment blockers recorded.
- **SC-005**: Real validation proves a Shanghai weather personal-space asset can be triggered through a one-shot schedule and returns Open-Meteo-backed evidence, or records exact real LLM/network/provider blockers after escalated retry.
- **SC-006**: Mock pollution check reports no generated or used mock weather skill as real validation success.

## Assumptions

- `default_user` remains the user identity until a later identity slice exists.
- Trigger storage is local and private to the current OpenUniflo workspace.
- The minimum natural-language parser only needs one-shot, daily, and weekly time expressions common to the acceptance examples.
- The existing background jobs scheduler is legacy-compatible infrastructure and is not the P2-7 execution path because it does not execute personal-space assets through P2-4/P2-3.
- Condition triggers remain represented in the model for future compatibility, but P2-7 implements only deterministic time-based execution.
