# Frontend Compatibility Contract

Frontend work is not a gating item for this implementation slice. This document records only the minimum response shapes future frontend modules can consume.

## Chat and Run Console

Required backend fields:

- `run_id`
- `session_id` when applicable
- `state`
- `stage`
- `created_at`
- `updated_at`
- compact current plan status when available

Deferred:

- Chat page redesign.
- Complete frontend state-machine migration.
- Streaming UI changes beyond consuming `RunEvent`-compatible shapes later.

## Plan Control

Required backend fields:

- `plan_id`
- `run_id`
- `version`
- `status`
- `summary`
- `steps`
- `risks`
- `confirmation_required`
- supported actions: `approve`, `reject`, `replan`
- deferred/unsupported response for `edit`

Deferred:

- Rich plan editor.
- Version diff UI.
- Full approve/reject/replan interaction page.

## Run Timeline and Audit

Required backend fields:

- `events[]` sorted by `seq`
- `event_id`
- `event_type`
- `stage`
- `state`
- `timestamp`
- `visibility`
- safe `payload`
- `checkpoints[]`
- `artifact_refs[]`
- `relation_refs[]`

Deferred:

- Timeline visualization.
- Artifact browser.
- Checkpoint restore UI.
- Skill relation graph.

## Completion Proof Without Frontend

This slice is complete when API and CLI validation can prove:

- Run creation.
- Structured plan return.
- Approve/reject/replan behavior.
- Ordered event timeline.
- Run, plan, and audit/reference queries.

No browser-based acceptance test is required for this slice.

## Compatibility Assertions

Backend tests assert these response shapes without implementing UI:

- `tests/service/test_run_plan_frontend_compat.py` verifies chat/run response fields, plan-control action result fields, timeline event fields, audit reference arrays, and explicit deferred `edit` behavior.
- The assertions are limited to JSON field presence, enum-compatible values, and array/object shape.
- No React component, route, browser test, Vite workflow, or visual acceptance is required in this slice.
