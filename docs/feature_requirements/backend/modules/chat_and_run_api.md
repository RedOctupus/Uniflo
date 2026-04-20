# Chat and Run API

## Purpose

Define the P1 backend API boundary that connects chat sessions, messages, streaming output, and run lifecycle state.

## In Scope

- Session creation and recovery APIs.
- Message persistence and ordered retrieval.
- Streaming or event-forwarding API behavior for P1 run progress.
- Mapping user requests to run creation or run continuation.
- Query endpoints for current session/run linkage.

## Out of Scope

- Market, scheduler, memory, feedback, recommendation, and self-learning APIs.
- Full asset library management outside P1 skill/run references.
- Advanced personalization or recommendation-driven chat behavior.

## Main Entities / APIs / Services

- `Session`
- `Message`
- `RunReference`
- `RunEvent` stream or stream-compatible payload.
- session create, message append, history fetch, run status fetch, and stream subscribe endpoints.

## Related Shared Contracts

- [Run / Plan / Event contract](../../shared_contracts/schemas/run_plan_event.md)
- [Core function requirements index](../../roadmap/core_function_requirements.md)
- [User interaction matrix](../../roadmap/capability_matrices/user_interaction_core_function_matrix.md)

## Governance Boundary

- [Governance principles](../../governance/principles.md)
- [Reference boundary](../../governance/reference_boundary.md)

## Minimum Acceptance Signals

- A user message is persisted with session identity and order before execution or planning continues.
- Creating or continuing a chat task returns a `RunReference` with `run_id`, state, and stage.
- Session reload returns ordered messages and associated run references without requiring frontend reconstruction from events alone.
- Stream responses or event polling use `RunEvent`-compatible shapes and preserve sequence ordering.
- Stream interruption does not lose persisted output and exposes a deterministic retry/recovery status.
- API error responses distinguish validation, missing session, missing run, stream failure, and backend execution failure.
- Responses use shared contract objects instead of page-specific ad hoc payloads.
