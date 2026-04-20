# Feature Specification: Run Plan Event Backend Loop

**Feature Branch**: `001-run-plan-event-backend-loop`  
**Created**: 2026-04-20  
**Status**: Draft  
**Input**: User description: "Backend-first P1 implementation slice for user task input -> Run creation -> structured Plan generation -> approve / reject / replan -> ordered RunEvent recording -> minimal audit / timeline queries, verifiable through API or CLI without requiring a completed frontend."

## Product Fit & Scope *(mandatory)*

**Uniflo Goal Alignment**: This slice strengthens the P1 platform foundation by making user intent enter a unified `Run`, producing a structured `Plan` before execution control, recording lifecycle and plan-control events, and exposing enough audit/timeline data for users and developers to verify what happened. It supports Uniflo's goal of turning user intent into usable plans and traceable execution results while keeping governance, privacy, and future frontend consumption grounded in shared contracts.

**Problem / Context**: Current P1 documentation identifies `Run`, `Plan`, `RunEvent`, and run-centric audit as platform-critical gaps. Chat and task flows already exist in partial form, but the user-visible control loop is not yet consistently expressed as a backend-verifiable run lifecycle with a structured plan, explicit user decisions, ordered events, and queryable timeline data. This feature starts a backend-first implementation slice that can be proven through service calls or CLI commands before a complete frontend interaction is available.

**Goal**: Deliver the smallest executable and verifiable backend loop where a user task creates a run, returns a structured plan, accepts plan decisions, records ordered run events, and exposes current run state, plan state, event timeline, and minimal artifact/relation references.

**In Scope**:

- Create a `Run` from a user task with generated `run_id`, owner/source/target metadata, minimal session/message linkage, and initial state/stage.
- Maintain the minimum `RunState` and `RunStage` transitions needed for intake, plan generation, confirmation, replan, and terminal or deferred execution handoff states.
- Generate a structured `Plan` linked to the run, including status, version, summary, ordered steps, confirmation requirement, and user-visible caveats when needed.
- Support plan actions: `approve`, `reject`, and `replan`; keep `edit` as a contract-level placeholder unless later planning chooses a minimal safe behavior.
- Record key lifecycle, message, plan, and decision changes as ordered `RunEvent` entries with monotonic per-run sequence values.
- Query a single run's current status, current or latest plan, ordered event timeline, and minimal artifact/relation reference structures.
- Provide API-verifiable and CLI-verifiable paths for the loop, without depending on frontend pages for acceptance.
- Keep frontend scope to shared-contract compatibility only: the future UI must be able to consume run references, plan objects, plan actions, and timeline events produced by this slice.

**Out of Scope**:

- Frontend interface redesign or a complete UI interaction loop.
- Market publish/install/governance workflows.
- Scheduler, recurring execution, production recovery orchestration, or scheduled run history.
- Memory, feedback, recommendation, personalization, self-learning, or skill optimization loops.
- Complete skill creation and reuse lifecycle, advanced multi-agent orchestration, or role/subtask protocol expansion beyond minimal trace references.
- Long-term checkpoint restore behavior beyond placeholder references and explicit deferred status.
- Complex artifact management, large content storage, or share/public artifact flows.
- Historical phase-based planning structures; this slice follows the current P1 module and shared-contract document system.

**Backend-first Delivery Strategy**:

- Backend first implements run creation, plan generation, plan decision handling, event append/query behavior, and run-centric audit/timeline queries.
- Frontend remains deferred except for minimal compatibility constraints: future screens must be able to consume shared `Run`, `Plan`, `RunEvent`, `ArtifactRef`, and `AuditRelationRef` shapes without page-specific payloads.
- API validation proves that a user task can create a run, retrieve a plan, approve/reject/replan that plan, and query the resulting state, plan, events, and references.
- CLI validation proves the same loop using command-line invocation or scripted service calls, suitable for developers and automated checks.
- Acceptance does not require a chat page, plan-control page, or timeline page; frontend completion can be verified later against the same shared contracts.

**Shared Contract Dependencies**:

- `Run` is the execution spine and must include stable identity, owner, source, target, state, stage, timestamps, and session linkage when chat-originated.
- `Plan` must follow the P1 shared contract with `plan_id`, `run_id`, `version`, `status`, `summary`, ordered `steps`, optional `risks`, and `confirmation_required`.
- `RunEvent` must follow the P1 shared contract with stable identity, `run_id`, optional `session_id`, `event_type`, optional state/stage, monotonic `seq`, timestamp, structured payload, and visibility.
- `ArtifactRef` and `AuditRelationRef` must be returned as minimal reference structures only; private content, raw local paths, secrets, and unbounded generated text must not be embedded.
- Plan and run state names must stay within the current P1 `run_plan_event.md` contract unless a later shared-contract change explicitly updates that document.

**API / CLI Validation Strategy**:

- API validation must cover one complete happy path: submit a user task, receive a run reference and structured plan, approve the plan, then retrieve run state, plan, event timeline, and reference placeholders.
- API validation must cover at least one controlled-change path: reject or replan a plan and confirm that plan status, run state/stage, and events change consistently.
- CLI validation must provide an equivalent developer-facing path that can create or drive the same run-plan-event loop and print the resulting identifiers, statuses, and ordered event sequence.
- Validation output must be deterministic enough for automated checks to assert required fields, allowed statuses, event ordering, and absence of raw private payloads.
- Frontend validation is explicitly not required for this slice, though later frontend work must be able to use the same contracts without shape changes.

**External References**:

- Current P1 module documents -> Adapt -> Use `Run`, `Plan`, `RunEvent`, audit, and testing module boundaries as the authoritative scope.
- Historical phase documents -> Do not copy -> Treat them as archive/reference only and do not reintroduce phase-based scope.
- Deferred capability documents -> Borrow boundaries only -> Market, scheduler, memory, recommendation, and self-learning remain deferred.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Create Run and Plan (Priority: P1)

As a user or developer submitting a task, I need the system to create a traceable run and return a structured plan before the task proceeds, so I can inspect the planned work and decide what happens next.

**Why this priority**: Without this story, the platform still lacks the unified run spine and plan-first control point required by P1.

**Independent Test**: Can be fully tested by submitting a single task through an API or CLI path and verifying that the response includes a run reference, a structured plan, an awaiting-confirmation status, and initial events.

**Acceptance Scenarios**:

1. **Given** a valid user task and optional session context, **When** the task is submitted, **Then** a new run is created with a stable `run_id`, valid state/stage, and minimal session/message linkage when session context is present.
2. **Given** a newly created run, **When** planning completes, **Then** the system returns a structured plan with a stable `plan_id`, matching `run_id`, version, status, summary, ordered steps, and confirmation requirement.
3. **Given** a run and plan have been created, **When** the run's events are queried, **Then** the timeline includes ordered creation and plan events with monotonic sequence values.

---

### User Story 2 - Control Plan Decision (Priority: P1)

As a user or developer reviewing a generated plan, I need to approve, reject, or request replanning so the system records my decision and updates the run consistently.

**Why this priority**: Plan control is the minimum human-in-the-loop mechanism for P1 and is required before later execution, skill, or UI loops can depend on predictable state.

**Independent Test**: Can be tested by applying each supported plan action to a run-plan pair and verifying plan status, run state/stage, and emitted events.

**Acceptance Scenarios**:

1. **Given** a plan awaiting confirmation, **When** the user approves it, **Then** the plan status becomes approved, the run advances out of confirmation, and a plan-approved event is recorded.
2. **Given** a plan awaiting confirmation, **When** the user rejects it with a reason, **Then** the plan status becomes rejected, the run enters a non-running terminal or controlled stopped state, and a plan-rejected event records a safe reason reference or summary.
3. **Given** a plan awaiting confirmation or rejected, **When** the user requests replan, **Then** a new plan version is produced or marked in progress, the previous plan remains traceable, and ordered replan events are recorded.

---

### User Story 3 - Query Audit Timeline (Priority: P1)

As a user or developer investigating a run, I need to query current run state, current plan, ordered events, and minimal artifact/relation references so I can understand what happened without relying on a frontend page.

**Why this priority**: This validates the audit/timeline foundation needed for future UI, debugging, and service tests.

**Independent Test**: Can be tested by querying a completed or controlled run after plan actions and verifying that state, plan, events, and references are consistent and safe to display.

**Acceptance Scenarios**:

1. **Given** a run with plan actions, **When** the run status is queried, **Then** the current state/stage, run identity, timestamps, and safe reference fields are returned.
2. **Given** a run with one or more plan versions, **When** the plan is queried, **Then** the latest plan and status are returned with version traceability.
3. **Given** a run with lifecycle and plan events, **When** the event timeline is queried, **Then** events are returned in deterministic `seq` order and include safe display/audit fields.
4. **Given** artifact or relation data is not fully implemented in this slice, **When** references are queried, **Then** the response returns explicit empty, placeholder, unavailable, or deferred structures rather than omitting the contract field silently.

### Edge Cases

- Duplicate plan action requests for the same plan/version must produce a deterministic result: either idempotent success for an already-applied same action or a clear conflict response.
- Missing, unknown, or stale `run_id`, `plan_id`, or plan version must be rejected without mutating run state.
- Illegal run state/stage transitions must be rejected or recorded as failed transitions rather than silently changing state.
- Event sequence conflicts must be rejected or resolved deterministically so timeline order remains stable.
- Replan must preserve traceability from the previous plan version to the new version or replan-in-progress marker.
- Audit and event payloads must avoid raw secrets, unrestricted local paths, full private transcripts, and unbounded generated content.
- Deleted, redacted, unavailable, or deferred reference data must be represented explicitly.

## Core Workflow *(mandatory)*

- **Trigger**: A user task is submitted through a backend-verifiable entry path, with optional session/message context.
- **Main path**:
  1. Persist or associate the user message and session context when provided.
  2. Create a `Run` with required identity, ownership, source, target, state, stage, and timestamps.
  3. Emit initial lifecycle and message events.
  4. Generate a structured `Plan` linked to the run and mark it as awaiting confirmation when user control is required.
  5. Emit plan creation and state/stage transition events.
  6. Accept a supported plan action: approve, reject, or replan.
  7. Update plan status and run state/stage according to the action.
  8. Emit decision and lifecycle events in per-run sequence order.
  9. Expose run status, latest plan, event timeline, and minimal artifact/relation references for API and CLI validation.
- **Affected modules**: `apps/` API and CLI entrypoints, `modules/` run kernel, planning/coordination, chat/run API, audit trace/artifact services, `shared/` schemas/contracts, and backend testing directories. Frontend modules remain consumers of future-compatible contract shapes only.
- **Failure and partial-result behavior**: Validation failures must not mutate state. Partial planning must be represented as a plan/intake state or explicit failure state. Backend failures must emit safe failure events when a run exists. Timeline and audit queries must distinguish missing run, missing plan, missing audit data, redacted data, and deferred reference data.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST create a new `Run` for a valid user task and assign a stable unique `run_id`.
- **FR-002**: System MUST record the run's owner, source, target type, current state, current stage, creation timestamp, and update timestamp.
- **FR-003**: System MUST preserve minimal session and message association for chat-originated or session-originated runs.
- **FR-004**: System MUST expose the run's current state and stage through a backend-verifiable query path.
- **FR-005**: System MUST generate a structured `Plan` for a created run before the run proceeds beyond confirmation-gated work.
- **FR-006**: System MUST include `plan_id`, `run_id`, version, status, summary, ordered steps, and confirmation requirement in returned plan data.
- **FR-007**: System MUST support approving a plan that is awaiting confirmation and update both plan status and run lifecycle consistently.
- **FR-008**: System MUST support rejecting a plan that is awaiting confirmation and record a safe rejection reason or reason reference when provided.
- **FR-009**: System MUST support requesting replan and preserve traceability between the previous plan version and the replacement or replan-in-progress state.
- **FR-010**: System MUST keep `edit` as an explicit deferred or placeholder action unless this slice's later plan defines a minimal safe edit behavior.
- **FR-011**: System MUST validate `run_id`, `plan_id`, and plan version before applying any plan action.
- **FR-012**: System MUST reject stale or illegal plan actions without silently mutating run or plan state.
- **FR-013**: System MUST append `RunEvent` records for run creation, message receipt when applicable, plan creation, state/stage changes, and plan actions.
- **FR-014**: System MUST assign deterministic monotonic `seq` values for events within each run.
- **FR-015**: System MUST return a run's event list in deterministic `seq` order.
- **FR-016**: System MUST expose the latest plan and plan version/status for a run through a backend-verifiable query path.
- **FR-017**: System MUST expose minimal artifact and audit relation reference structures for a run, even when the structures are empty, unavailable, or deferred.
- **FR-018**: System MUST keep event payloads, artifact references, and relation references small, structured, and safe to display or audit.
- **FR-019**: System MUST default run, plan, artifact, and relation data to private visibility unless a shared contract explicitly allows broader visibility.
- **FR-020**: System MUST provide at least one API validation path and one CLI validation path that prove the minimum loop without using a frontend page.

### Key Entities *(include if feature involves data)*

- **Run**: The P1 execution spine for a user task. Key attributes include stable identity, owner, source, target, state, stage, timestamps, optional session linkage, and safe references.
- **Session / Message Link**: Minimal association between a chat/session-originated task and its run. It preserves ordered user input context without requiring frontend reconstruction.
- **Plan**: Structured user-controllable plan for a run, including identity, version, lifecycle status, summary, ordered steps, risks/caveats, and confirmation requirement.
- **PlanStep**: Ordered step within a plan, with identity, title, optional description, dependencies, status, optional role label, and expected output.
- **PlanAction**: User or developer decision applied to a plan: approve, reject, replan, or deferred edit.
- **RunEvent**: Ordered event representing lifecycle, message, plan, action, audit, artifact, or failure milestones for a run.
- **ArtifactRef**: Minimal safe reference to an output or generated object associated with the run; content remains controlled and private by default.
- **AuditRelationRef**: Minimal safe relationship between a run and sessions, plans, artifacts, skills, tools, or subtasks.

### Governance Requirements *(include if applicable)*

- **GR-001**: This feature MUST remain within `P1-Core Platform` and MUST NOT introduce detailed Market, Scheduler, Memory, Feedback, Recommendation, or self-learning design.
- **GR-002**: Shared contracts MUST lead cross-boundary behavior; API, CLI, and future frontend payloads must align with the current `run_plan_event.md` contract.
- **GR-003**: User-visible state MUST be traceable to backend run state and testable through service, integration, API, or CLI checks.
- **GR-004**: Event, plan, artifact, and relation payloads MUST default to private, store only minimum necessary information, and avoid secrets, raw credentials, private file contents, or unrestricted local paths.
- **GR-005**: Deletion or redaction-sensitive data MUST be represented through safe tombstone, unavailable, empty, or redacted states rather than exposing private payloads.
- **GR-006**: Historical phase documents MUST NOT define this slice's scope; current governance, roadmap, backend, shared-contract, and testing documents are authoritative.

### Deferred Items

- Full frontend plan-control and timeline UI.
- Plan editing with rich user-authored step modifications and version diffing.
- Execution beyond the approved-plan boundary unless a later plan chooses a minimal no-op or handoff state.
- Production checkpoint restore and long-running recovery.
- Complete artifact content storage, browsing, sharing, and lifecycle management.
- Skill reuse/creation orchestration beyond minimal references needed for future compatibility.
- Market, scheduler, memory, feedback, recommendation, self-learning, and long-term analytics.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A valid task submission produces a queryable run and structured plan in one backend-verifiable flow.
- **SC-002**: The plan decision loop supports approve, reject, and replan outcomes, with each outcome observable in run state, plan status, and event timeline.
- **SC-003**: Every required lifecycle and plan-control state change produces at least one ordered event, and event queries return strictly increasing per-run sequence values.
- **SC-004**: A developer can run a documented API or CLI verification path and observe run creation, plan retrieval, plan action, status query, plan query, and timeline query without opening a frontend page.
- **SC-005**: Query responses include explicit artifact and relation reference structures, even when empty or deferred, so future UI can depend on stable fields.
- **SC-006**: Validation tests cover the happy path plus at least one reject or replan path and can fail deterministically on missing IDs, stale plan versions, or illegal actions.
- **SC-007**: No accepted validation path exposes secrets, raw credentials, unrestricted local file paths, or unbounded private content in run, event, artifact, or relation payloads.

### Acceptance Criteria

- **AC-001**: Given a valid task, the system can create a `Run` with a generated `run_id`.
- **AC-002**: Given the created run, the system can return a structured `Plan` linked to that `run_id`.
- **AC-003**: Given a plan awaiting confirmation, the system can apply `approve` and expose the updated plan status and run lifecycle.
- **AC-004**: Given a plan awaiting confirmation, the system can apply `reject` and expose the updated plan status, run lifecycle, and safe rejection information.
- **AC-005**: Given a plan awaiting confirmation or rejected, the system can apply `replan` and expose traceability from the prior plan to the new or in-progress plan version.
- **AC-006**: Given run creation and plan actions, the system records `RunEvent` entries for the state-changing steps.
- **AC-007**: Given a run with events, the system can query the event timeline in deterministic `seq` order.
- **AC-008**: Given a run, the system can query current run status, latest plan, event timeline, and basic artifact/relation references.
- **AC-009**: Given only API or CLI access, a developer can run the minimum loop and verify all above criteria.
- **AC-010**: Given no frontend page implementation, the slice can still be accepted through backend validation evidence.

## Assumptions

- This slice targets `P1-Core Platform` only and prioritizes backend verification over frontend completeness.
- A created run can stop at approved-plan handoff, rejected, failed, cancelled, or another explicit controlled state if full execution is deferred by the implementation plan.
- The default source for this slice can be chat, API, or CLI, as long as the run contract records the source and future entrypoints can attach to the same lifecycle.
- Session/message linkage is minimal: enough to identify and order the originating user input, not a full chat UI history rebuild.
- Artifact and relation references may be empty placeholders in this slice, but their shape and privacy behavior must already be stable.
- Authentication and authorization reuse existing project assumptions; this spec focuses on run ownership and safe data boundaries rather than introducing a new auth model.
- Performance targets are modest for this backend slice; deterministic correctness, traceability, and validation coverage matter more than scale optimization.

## Open Questions

- None for specification readiness. Plan and task phases may decide exact API route names, CLI command names, storage adapters, and whether approved plans stop at a handoff state or trigger an existing minimal execution path.
