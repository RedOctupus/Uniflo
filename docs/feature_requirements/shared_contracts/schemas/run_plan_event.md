# Run / Plan / Event Shared Contract

## Purpose

This document defines the first stable P1 shared contract boundary for `Run`, `Plan`, `RunEvent`, `Checkpoint`, `RunEnvironment`, `ArtifactRef`, and `AuditRelationRef`.

It is intentionally limited to `P1-Core Platform`. Market, Scheduler, Memory, Feedback, Recommendation, and self-learning contracts remain deferred and must not be expanded here beyond nullable references needed to avoid future schema churn.

## Related Modules

Frontend modules:

- [Chat and Run Console](../../frontend/modules/chat_and_run_console.md)
- [Plan Control](../../frontend/modules/plan_control.md)
- [Run Timeline and Audit](../../frontend/modules/run_timeline_and_audit.md)

Backend modules:

- [Run Kernel](../../backend/modules/run_kernel.md)
- [Chat and Run API](../../backend/modules/chat_and_run_api.md)
- [Planning and Coordination](../../backend/modules/planning_and_coordination.md)
- [Audit Trace and Artifacts](../../backend/modules/audit_trace_and_artifacts.md)

Testing:

- [Unit and Service Testing](../../testing/unit_and_service.md)
- [Integration Testing](../../testing/integration.md)
- [E2E Flows](../../testing/e2e_flows.md)

Governance:

- [Governance principles](../../governance/principles.md)
- [Reference boundary](../../governance/reference_boundary.md)
- [Core function requirements index](../../roadmap/core_function_requirements.md)

## Contract Objects

### Run

**Purpose**

`Run` is the P1 execution spine. Chat, plan control, event/audit, checkpoint, and P1 skill execution/creation must attach to a `Run` instead of using separate workflow-only state.

**Core fields**

| Field | Required | Notes |
| ----- | -------- | ----- |
| `run_id` | Required | Stable unique identifier. |
| `session_id` | Optional | Required for chat-originated runs. |
| `owner_id` | Required | User or actor that owns the run. |
| `source` | Required | P1 values: `chat`, `skill`, `create`, `api`. P2 values such as `market` and `scheduler` are deferred. |
| `target_type` | Required | P1 values: `prompt`, `skill`, `artifact`, `plan`. |
| `target_id` | Optional | Required when target is an existing object. |
| `state` | Required | Lifecycle state. |
| `stage` | Required | Current execution stage. |
| `environment` | Optional | `RunEnvironment` reference or embedded P1 summary. |
| `created_at` / `updated_at` | Required | Timestamps for sorting and recovery. |
| `parent_run_id` | Optional | Reserved for P1 subtask/coordinator traceability. |

**States / enums**

- `RunState`: `created`, `planning`, `awaiting_confirmation`, `running`, `paused`, `failed`, `completed`, `cancelled`.
- `RunStage`: `intake`, `plan`, `confirm`, `execute`, `checkpoint`, `audit`, `complete`.

**Privacy / deletion / shareability**

- Do not place secrets, raw credentials, private file contents, or long transcript bodies directly on `Run`.
- Deletion must preserve enough tombstone metadata for audit integrity without retaining private payloads.
- Shareable run summaries should reference controlled artifacts or summaries, not raw local paths.

**Frontend dependencies**

- Chat and Run Console needs `run_id`, `session_id`, `state`, `stage`, timestamps.
- Plan Control needs state/stage transitions around plan approval.
- Run Timeline and Audit needs stable identity and lifecycle status.

**Backend producers / consumers**

- Run Kernel produces and mutates `Run`.
- Chat and Run API creates chat-originated runs and reads status.
- Planning and Coordination consumes run context and advances plan stages.
- Audit Trace and Artifacts consumes run identity for event and artifact queries.

### Plan

**Purpose**

`Plan` is the structured, user-controllable execution plan generated before P1 execution proceeds.

**Core fields**

| Field | Required | Notes |
| ----- | -------- | ----- |
| `plan_id` | Required | Stable plan identifier. |
| `run_id` | Required | Parent run. |
| `version` | Required | Incremented or replaced on replan. |
| `status` | Required | Plan lifecycle status. |
| `summary` | Required | Short user-visible description. |
| `steps` | Required | Ordered `PlanStep` list. |
| `risks` | Optional | User-visible caveats or missing info. |
| `confirmation_required` | Required | Boolean gate before execution. |
| `created_at` / `updated_at` | Required | Timestamps. |

`PlanStep` minimum fields:

- `step_id` required.
- `title` required.
- `description` optional.
- `depends_on` optional list.
- `status` required.
- `assigned_role` optional P1 role label.
- `expected_output` optional.

**States / enums**

- `PlanStatus`: `draft`, `awaiting_confirmation`, `approved`, `rejected`, `replanning`, `superseded`.
- `PlanStepStatus`: `pending`, `ready`, `running`, `blocked`, `completed`, `failed`, `skipped`.
- `PlanAction`: `approve`, `reject`, `edit`, `replan`.

**Privacy / deletion / shareability**

- Plan text may be user-visible and shareable only after removing private prompt details and local paths.
- Edited plans must retain version or supersession trace without storing unnecessary private draft text.

**Frontend dependencies**

- Plan Control renders `Plan`, `PlanStep`, and `PlanAction`.
- Chat and Run Console may show compact plan status.
- Run Timeline and Audit uses plan events for traceability.

**Backend producers / consumers**

- Planning and Coordination produces and mutates `Plan`.
- Run Kernel consumes plan status to advance run state/stage.
- Chat and Run API exposes plan data to frontend.
- Audit Trace and Artifacts records plan events and plan version references.

### RunEvent

**Purpose**

`RunEvent` is the ordered event stream for P1 observability, streaming progress, audit replay, and frontend timelines.

**Core fields**

| Field | Required | Notes |
| ----- | -------- | ----- |
| `event_id` | Required | Stable event identifier. |
| `run_id` | Required | Parent run. |
| `session_id` | Optional | Present when event is chat-visible. |
| `event_type` | Required | Typed event name. |
| `stage` | Optional | Run stage at event time. |
| `state` | Optional | Run state after event. |
| `seq` | Required | Monotonic per-run ordering key. |
| `timestamp` | Required | Event timestamp. |
| `payload` | Optional | Small structured payload. |
| `visibility` | Required | `internal`, `user`, or `audit`. |

**States / enums**

P1 `event_type` values should include:

- `run.created`
- `run.state_changed`
- `run.stage_changed`
- `message.received`
- `message.delta`
- `plan.created`
- `plan.action_requested`
- `plan.approved`
- `plan.rejected`
- `plan.replanned`
- `checkpoint.created`
- `artifact.created`
- `audit.relation_recorded`
- `run.failed`
- `run.completed`

**Privacy / deletion / shareability**

- Event payloads must be small, structured, and redaction-friendly.
- Do not embed raw secrets, full files, or unbounded model output in payloads.
- User-visible events should be safe to display directly or have a safe display payload.

**Frontend dependencies**

- Chat and Run Console consumes streaming or message-related events.
- Plan Control consumes plan and state-change events.
- Run Timeline and Audit consumes ordered event lists.

**Backend producers / consumers**

- Run Kernel emits lifecycle events.
- Chat and Run API emits message and stream events.
- Planning and Coordination emits plan events.
- Audit Trace and Artifacts stores and queries events.

### Checkpoint

**Purpose**

`Checkpoint` records a P1 recovery point reference. It does not guarantee production scheduler recovery; it stabilizes the minimum contract needed for pause/resume and audit visibility.

**Core fields**

| Field | Required | Notes |
| ----- | -------- | ----- |
| `checkpoint_id` | Required | Stable identifier. |
| `run_id` | Required | Parent run. |
| `stage` | Required | Stage at checkpoint creation. |
| `step_id` | Optional | Plan step or execution step reference. |
| `context_summary` | Optional | Redacted summary of recoverable context. |
| `environment_ref` | Optional | Environment snapshot/reference. |
| `artifact_refs` | Optional | Related artifact references. |
| `created_at` | Required | Timestamp. |

**States / enums**

- `CheckpointKind`: `manual`, `stage_boundary`, `failure_boundary`, `system`.
- `CheckpointStatus`: `available`, `superseded`, `invalidated`, `deleted`.

**Privacy / deletion / shareability**

- Store summaries and references, not raw private runtime state.
- Deleted checkpoints should be represented as unavailable rather than silently omitted when audit requires continuity.

**Frontend dependencies**

- Run Timeline and Audit shows checkpoint presence and status.
- Chat and Run Console may show interrupted/recoverable state.

**Backend producers / consumers**

- Run Kernel creates checkpoint references.
- Audit Trace and Artifacts stores and exposes checkpoint metadata.
- Planning and Coordination may reference checkpoints for replan context.

### RunEnvironment

**Purpose**

`RunEnvironment` records the minimum P1 environment context needed to understand and reproduce run boundaries.

**Core fields**

| Field | Required | Notes |
| ----- | -------- | ----- |
| `environment_id` | Required | Stable environment reference. |
| `run_id` | Required | Parent run. |
| `workspace_ref` | Optional | Redacted workspace reference. |
| `sandbox_ref` | Optional | Sandbox or runtime reference. |
| `permission_scope` | Required | Declared permission boundary. |
| `toolset_ref` | Optional | Toolset snapshot reference. |
| `mcp_refs` | Optional | MCP server references, not secrets. |
| `created_at` | Required | Timestamp. |

**States / enums**

- `EnvironmentStatus`: `bound`, `ready`, `unavailable`, `deleted`.
- `PermissionScope`: project-defined controlled values, not free-form secrets.

**Privacy / deletion / shareability**

- Never store credentials, tokens, secret env vars, or unrestricted local paths.
- Workspace paths should be references or redacted display strings.
- Environment data is not market/share ready by default.

**Frontend dependencies**

- Run Timeline and Audit may show environment status.
- Chat and Run Console may show unavailable environment errors.

**Backend producers / consumers**

- Run Kernel binds environment metadata.
- Chat and Run API may surface environment availability.
- Audit Trace and Artifacts exposes environment references.

### ArtifactRef

**Purpose**

`ArtifactRef` provides a stable pointer to P1 outputs created during a run without embedding large or private content in event payloads.

**Core fields**

| Field | Required | Notes |
| ----- | -------- | ----- |
| `artifact_id` | Required | Stable identifier. |
| `run_id` | Required | Creating run. |
| `artifact_type` | Required | P1 values: `plan`, `result`, `log`, `skill_candidate`, `dependency_snapshot`. |
| `title` | Optional | User-visible label. |
| `content_ref` | Required | Controlled reference to content. |
| `created_at` | Required | Timestamp. |
| `shareability` | Required | Sharing boundary. |

**States / enums**

- `ArtifactType`: `plan`, `result`, `log`, `skill_candidate`, `dependency_snapshot`.
- `Shareability`: `private`, `workspace`, `shareable_summary`.

**Privacy / deletion / shareability**

- Raw generated content should be referenced, not embedded.
- Shareability must default to `private`.
- Deletion should invalidate the reference while keeping safe audit metadata if required.

**Frontend dependencies**

- Run Timeline and Audit links artifacts to events.
- Chat and Run Console can show result references.
- Plan Control can reference plan artifacts when available.

**Backend producers / consumers**

- Audit Trace and Artifacts produces artifact references.
- Run Kernel and Planning and Coordination may attach artifact refs to events.
- Chat and Run API may expose safe result references.

### AuditRelationRef

**Purpose**

`AuditRelationRef` records P1 relationships between runs, sessions, plans, artifacts, skills, tools, and subtasks so the system can explain what happened without relying on phase documents.

**Core fields**

| Field | Required | Notes |
| ----- | -------- | ----- |
| `relation_id` | Required | Stable identifier. |
| `run_id` | Required | Parent run. |
| `from_type` / `from_id` | Required | Source object. |
| `to_type` / `to_id` | Required | Target object. |
| `relation_type` | Required | Typed relationship. |
| `created_at` | Required | Timestamp. |
| `visibility` | Required | `internal`, `user`, or `audit`. |

**States / enums**

P1 `relation_type` values:

- `created_by`
- `uses_skill`
- `uses_tool`
- `produced_artifact`
- `has_checkpoint`
- `has_plan`
- `has_subtask`
- `belongs_to_session`

**Privacy / deletion / shareability**

- Relations should not expose private payload content.
- Deleted target objects should be represented with tombstone metadata when audit continuity is required.
- User-visible relations must use safe labels.

**Frontend dependencies**

- Run Timeline and Audit uses relations for navigation and explanation.
- Chat and Run Console may link session/run/result.

**Backend producers / consumers**

- Audit Trace and Artifacts produces and queries relation refs.
- Run Kernel, Chat and Run API, and Planning and Coordination emit relation references during P1 flows.

## Deferred Contract Boundary

The following objects remain deferred and should not be specified here:

- Market item, publish request, install request, review state, trust marker.
- Scheduler job, recurring run, recovery policy.
- User memory, asset memory, memory pack, feedback, recommendation, self-learning update.

If P1 code needs to point to one of these future domains, use a nullable reference field and document it as deferred instead of defining the full schema now.
