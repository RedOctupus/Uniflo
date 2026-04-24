# Chat Facade And Runs Lifecycle Integration Follow-up

## Status

Deferred until after the current P2 sequence is complete.

## Problem

OpenUniflo currently has two interaction surfaces with different responsibilities:

- `/api/runs` is the P1 canonical execution lifecycle: create run, plan, bind skill, approve, execute, checkpoint, and recover.
- `/api/chat` is a conversational facade for user-facing dialogue, clarification, and agent-style interaction.

The long-term product experience may expose only a chat-style entrypoint to users. In that shape, users submit natural language to `/api/chat`, and the agent decides whether the message is casual conversation, clarification, or an executable task. When the message is executable, the system should create or advance a run internally.

The architectural risk is that `/api/chat` could become a parallel execution path that bypasses the P1 run lifecycle. That would weaken approval, audit, checkpoint, recovery, remote skill install confirmation, dependency confirmation, and later asset governance.

## Desired Direction

For user experience, `/api/chat` may become the primary external facade.

For system governance, every executable task must still land in the run lifecycle:

```text
/api/chat
  -> classify message as chat-only or executable task
  -> if executable, create/advance run internally
  -> generate or update plan
  -> return run_id, plan summary, and required user action
  -> user confirms through the facade
  -> facade maps confirmation to run-owned action
  -> execute/checkpoint/recover through the run lifecycle
```

`/api/runs` should remain the canonical internal and automation API even if normal users do not call it directly.

## P2-2 Implication

`P2-2` first-level skill acquisition now has its own service/tool contract:

- local skill search
- remote skill search
- remote install confirmation
- dependency install confirmation
- remote install usability verification
- controlled creation fallback

After P2 is complete, this needs a run-owned bridge so that acquisition is not an orphaned side effect. A missing first-level skill during a run should produce a structured run state or action, for example:

```text
requires_skill_acquisition_confirmation
requires_dependency_install_confirmation
skill_acquisition_failed
skill_acquisition_verified
```

The confirmation should be auditable and recoverable as part of the run, not hidden inside free-form chat text.

## Deferred Scope

This follow-up should not be handled inside the current P2-2 implementation because it would expand the slice into interaction orchestration. It should be revisited after P2 is complete and before treating chat as the only user-facing product API.

Deferred work includes:

- Define a stable chat response contract that can carry `run_id`, `plan_id`, `required_user_action`, and skill acquisition state.
- Decide whether `/api/runs` remains public, internal-only, or both.
- Add run-owned action types for remote skill confirmation and dependency installation confirmation.
- Attach P2-2 acquisition explanation and usability verification to run audit/events.
- Ensure recovery can resume pending skill acquisition or dependency confirmation.
- Keep casual chat and executable task creation clearly separated.

## Non-goals

This follow-up is not:

- P2-3 second-level skill assembly or execution.
- P2-4 second-level skill retrieval.
- A P3 autonomous orchestration or memory system.
- A replacement for the P1 run lifecycle.
- A license to bypass user approval for remote skill or dependency installation.
