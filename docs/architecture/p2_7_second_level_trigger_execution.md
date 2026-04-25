# P2-7 Second-Level Trigger Execution

## Status

Implemented as the P2 minimum scheduled execution loop for saved personal-space second-level skills.

## What Changed

P2-7 adds a local trigger control plane for reusable second-level skill assets:

1. Users or callers can create one-shot, daily, and weekly triggers for active personal-space assets.
2. Triggers can be listed, inspected, paused, resumed, disabled, deleted, run when due, or manually fired.
3. Trigger firing delegates to `modules.personal_space.public_api.execute_second_level_skill_asset`.
4. Personal space still validates asset ownership and active status.
5. Skill lifecycle still executes the underlying second-level skill and records run/artifact evidence.
6. `/api/chat` supports minimal trigger creation and control with explicit confirmation before any mutation.
7. Runtime tools expose structured trigger create/query/control/run-due/manual-fire operations.

## Closeout Fix

The P2-7 chat path now persists incomplete trigger requests as `trigger_clarification` pending state instead of only returning transient response metadata. Missing saved asset, schedule, or target trigger information is stored with the original prompt, trigger action, missing fields, candidate triggers when relevant, and any partial proposal that was already inferred.

When the user replies in the same session, `/api/chat` resumes this pending state, combines the supplement with the original request, and rebuilds the trigger create proposal or trigger control target. If information is still ambiguous it remains in `trigger_clarification`; if complete it transitions to `trigger_confirmation`. The continuation step never creates or modifies a trigger directly. Create, pause, resume, and disable still require a separate explicit confirmation message.

## Boundary

P2-7 belongs to P2 core automation. It does not implement P3 memory, recommendation, learning, or a full dialog policy. It does not depend on Market, Store, identity, login, permission governance, remote second-level retrieval, or remote distribution.

The trigger target is only a saved local personal-space second-level skill asset. If the asset is missing, disabled, invalid, or points to an inactive/missing second-level definition, the trigger records a structured failure instead of reporting success.

## Scheduler Decision

This slice intentionally implements deterministic `run_due_triggers` and manual fire entrypoints instead of a distributed scheduler or persistent worker cluster. That is enough to prove the closed loop and keep tests deterministic. A later scheduler platform can call the same service entrypoint without changing the P2 asset/execution boundary.

## Reuse Of Existing P2 Work

- P2-3: actual second-level execution path and run/artifact evidence.
- P2-4: personal-space asset validation, active/disabled enforcement, and asset execution API.
- P2-6D: chat pending-state style and safe confirmation behavior.

## Deferred Work

- Condition engine beyond reserved schema fields.
- Distributed scheduler worker lifecycle.
- P3 memory-aware trigger recommendations.
- Market/identity/provider governance.
- Formal first-level renderer skill.
