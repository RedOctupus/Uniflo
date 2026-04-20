# Chat and Run Console

## Purpose

Define the P1 frontend surface for starting a task from chat, associating it with a `Run`, showing basic run/session state, and recovering a conversation without depending on phase-based documentation.

## In Scope

- Chat session creation and recovery.
- User message submission and basic streaming response display.
- Display of `run_id`, run state, run stage, and session linkage where useful.
- Basic empty, loading, error, interrupted, and completed states.
- Navigation from chat/session context to run details when audit data exists.

## Out of Scope

- Market browsing, install, publish, and trust UI.
- Scheduler management and recurring task history.
- Memory, feedback, recommendation, and self-learning UI.
- Full personal asset management beyond P1 run/skill references.

## Related Shared Contracts

- [Run / Plan / Event contract](../../shared_contracts/schemas/run_plan_event.md)
- [Core function requirements index](../../roadmap/core_function_requirements.md)
- [User interaction matrix](../../roadmap/capability_matrices/user_interaction_core_function_matrix.md)

## Related Backend Capabilities

- [Run kernel](../../backend/modules/run_kernel.md)
- [Chat and Run API](../../backend/modules/chat_and_run_api.md)
- [Audit trace and artifacts](../../backend/modules/audit_trace_and_artifacts.md)

## Governance Boundary

- [Governance principles](../../governance/principles.md)
- [Reference boundary](../../governance/reference_boundary.md)

This module is limited to `P1-Core Platform`; P2/P3 experiences may be referenced only as deferred entry points.

## Minimum Acceptance Signals

- Starting a new chat task renders a persisted `session_id` and linked `run_id` from the shared contract.
- The visible run badge or equivalent state display maps only to allowed P1 `RunState` / `RunStage` values.
- Refreshing or reopening a session restores ordered messages, the current run reference, and the last known run state without duplicate messages.
- Streaming or progress updates append in `RunEvent.seq` order and never reorder user messages.
- Interrupted streams keep already persisted message content and show a recoverable or failed state based on backend status.
- User-facing errors distinguish request failure, stream interruption, backend run failure, and missing audit data.
- Deferred P2/P3 affordances, if shown, are disabled or labelled as unavailable rather than connected to fake data.
