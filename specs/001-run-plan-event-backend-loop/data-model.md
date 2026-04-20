# Data Model: Run Plan Event Backend Loop

## Run

Represents the P1 execution spine for a user task.

Fields:

- `run_id`: required stable identifier.
- `session_id`: optional; present for chat/session-originated runs.
- `owner_id`: required owner or actor identifier.
- `source`: required; P1 values are `chat`, `skill`, `create`, `api`. This slice uses `chat` and `api`/CLI-compatible values.
- `target_type`: required; P1 values are `prompt`, `skill`, `artifact`, `plan`.
- `target_id`: optional; required only when target is an existing object.
- `state`: required lifecycle state.
- `stage`: required current stage.
- `environment`: optional minimal `RunEnvironment` reference or unavailable placeholder.
- `artifact_refs`: list of `ArtifactRef` summaries or empty list.
- `relation_refs`: list of `AuditRelationRef` summaries or empty list.
- `created_at`, `updated_at`: required timestamps.
- `parent_run_id`: optional; reference-only for future subtask/coordinator traceability.

State values:

- `created`
- `planning`
- `awaiting_confirmation`
- `running`
- `paused`
- `failed`
- `completed`
- `cancelled`

Stage values:

- `intake`
- `plan`
- `confirm`
- `execute`
- `checkpoint`
- `audit`
- `complete`

Validation rules:

- `run_id`, `owner_id`, `source`, `target_type`, `state`, `stage`, `created_at`, and `updated_at` are required.
- Source must stay in P1 allowed values; market and scheduler are deferred.
- Run payload must not contain secrets, raw credentials, full private files, or unbounded transcript content.
- Terminal state must be singular: one of `failed`, `completed`, or `cancelled`.

Minimum transitions for this slice:

- `created/intake` -> `planning/plan`
- `planning/plan` -> `awaiting_confirmation/confirm`
- `awaiting_confirmation/confirm` -> approved handoff state chosen during implementation
- `awaiting_confirmation/confirm` -> `cancelled/complete` or equivalent controlled rejected state
- `awaiting_confirmation/confirm` -> `planning/plan` for replan
- Illegal transitions are rejected or recorded as failed transitions without state mutation.

## SessionMessageLink

Represents the minimal link between a submitted task, session/message order, and the run.

Fields:

- `session_id`: required for chat-originated runs.
- `message_id`: optional if the existing chat store does not expose stable message ids.
- `run_id`: required.
- `role`: required when message is represented; expected value for this slice is `user`.
- `content_ref` or `content_summary`: optional safe reference/summary.
- `created_at`: required when persisted.

Validation rules:

- The link must be enough to query ordered session history and associated run references.
- The link must not force frontend reconstruction from events alone.

## Plan

Represents the structured plan generated before execution proceeds.

Fields:

- `plan_id`: required stable identifier.
- `run_id`: required parent run id.
- `version`: required integer or comparable version.
- `status`: required lifecycle status.
- `summary`: required user-visible plan summary.
- `steps`: required ordered list of `PlanStep`.
- `risks`: optional user-visible caveats or missing information.
- `confirmation_required`: required boolean.
- `supersedes_plan_id`: optional for replan traceability.
- `superseded_by_plan_id`: optional after replacement.
- `created_at`, `updated_at`: required timestamps.

Status values:

- `draft`
- `awaiting_confirmation`
- `approved`
- `rejected`
- `replanning`
- `superseded`

Validation rules:

- `plan_id`, `run_id`, `version`, `status`, `summary`, `steps`, and timestamps are required.
- A plan awaiting confirmation must allow `approve`, `reject`, and `replan`.
- A stale `version` must be rejected for mutating actions.
- Replan must preserve the prior version or supersession relation.

## PlanStep

Represents an ordered step in a plan.

Fields:

- `step_id`: required stable identifier.
- `title`: required.
- `description`: optional.
- `depends_on`: optional list of step ids.
- `status`: required.
- `assigned_role`: optional P1 role label.
- `expected_output`: optional.
- `order`: required or implied by list order.

Status values:

- `pending`
- `ready`
- `running`
- `blocked`
- `completed`
- `failed`
- `skipped`

Validation rules:

- Step ids must be unique within a plan.
- Dependencies must reference steps in the same plan.
- Initial plan generation should produce at least one step.

## PlanActionRequest

Represents a user/developer decision applied to a plan.

Fields:

- `run_id`: required.
- `plan_id`: required.
- `version`: required.
- `action`: required; `approve`, `reject`, `replan`, or deferred `edit`.
- `reason`: optional safe user-visible reason for reject/replan.
- `requested_by`: required or defaulted owner/actor.
- `requested_at`: required timestamp.

Validation rules:

- `approve`, `reject`, and `replan` are supported in this slice.
- `edit` returns explicit unsupported/deferred behavior unless later tasks define a safe minimal edit.
- Missing, unknown, stale, or mismatched `run_id`/`plan_id`/`version` must fail without mutation.
- Duplicate action must be deterministic: idempotent same-action success or conflict.

## RunEvent

Represents the ordered event timeline for a run.

Fields:

- `event_id`: required stable identifier.
- `run_id`: required parent run id.
- `session_id`: optional.
- `event_type`: required typed event name.
- `stage`: optional run stage at event time.
- `state`: optional run state after event.
- `seq`: required monotonic per-run sequence.
- `timestamp`: required.
- `payload`: optional small structured payload.
- `visibility`: required; `internal`, `user`, or `audit`.

P1 event types for this slice:

- `run.created`
- `run.state_changed`
- `run.stage_changed`
- `message.received`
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

Validation rules:

- `seq` must be strictly increasing per run.
- Timeline queries must return events sorted by `seq`.
- Payloads must be bounded and redaction-friendly.

## Checkpoint

Represents minimal checkpoint metadata or placeholder reference only.

Fields:

- `checkpoint_id`: required when available.
- `run_id`: required.
- `stage`: required when available.
- `step_id`: optional.
- `context_summary`: optional redacted summary.
- `environment_ref`: optional.
- `artifact_refs`: optional list.
- `kind`: optional; `manual`, `stage_boundary`, `failure_boundary`, or `system`.
- `status`: optional; `available`, `superseded`, `invalidated`, or `deleted`.
- `created_at`: required when available.

Validation rules:

- No full restore state or private runtime state is stored in this slice.
- Empty/unavailable checkpoint arrays are valid query results.

## RunEnvironment

Represents minimal environment context for boundaries and audit visibility.

Fields:

- `environment_id`: required when available.
- `run_id`: required.
- `workspace_ref`: optional redacted reference.
- `sandbox_ref`: optional.
- `permission_scope`: required when environment is present.
- `toolset_ref`: optional.
- `mcp_refs`: optional list of references, not secrets.
- `status`: optional; `bound`, `ready`, `unavailable`, or `deleted`.
- `created_at`: required when available.

Validation rules:

- No credentials, tokens, secret env vars, or unrestricted local paths.
- Environment may be unavailable in this slice but must be represented explicitly if queried.

## ArtifactRef

Represents a safe pointer to a run output or placeholder.

Fields:

- `artifact_id`: required when available.
- `run_id`: required.
- `artifact_type`: required when available; `plan`, `result`, `log`, `skill_candidate`, or `dependency_snapshot`.
- `title`: optional safe label.
- `content_ref`: required when available.
- `shareability`: required when available; default `private`.
- `status`: optional; `available`, `unavailable`, `deleted`, or `deferred`.
- `created_at`: required when available.

Validation rules:

- Raw generated content is referenced, not embedded.
- Empty/deferred artifact arrays are valid in this slice.

## AuditRelationRef

Represents a safe relationship between a run and related entities.

Fields:

- `relation_id`: required when available.
- `run_id`: required.
- `from_type`, `from_id`: required.
- `to_type`, `to_id`: required.
- `relation_type`: required.
- `visibility`: required; `internal`, `user`, or `audit`.
- `created_at`: required.

Relation types:

- `created_by`
- `produced_artifact`
- `has_checkpoint`
- `has_plan`
- `belongs_to_session`
- Future P1-safe reference values may include `uses_skill`, `uses_tool`, and `has_subtask` only as references, not full skill loops.

Validation rules:

- Relations contain identifiers and safe labels only.
- Deleted/unavailable targets must be represented with tombstone or unavailable metadata when audit continuity matters.
