# Research: P2-7 Second-Level Trigger Execution

## Decision: Create `modules/task_triggers`

**Rationale**: Trigger lifecycle and deterministic tick semantics are their own P2 capability. Personal space owns saved assets, skill lifecycle owns second-level definitions and execution, and orchestration owns adapters. A dedicated module keeps these boundaries explicit.

**Alternatives considered**:

- Extend `modules/personal_space`: rejected because personal space should not own scheduling semantics.
- Extend `modules/skill_lifecycle`: rejected because skill lifecycle should not own user trigger state.
- Reuse legacy background jobs: rejected because it creates generic runs and does not execute personal-space assets through P2-4/P2-3.

## Decision: Local SQLite Store Under `workspace/`

**Rationale**: Existing personal-space storage is local SQLite. P2-7 does not require distributed workers, cross-device synchronization, or identity-based isolation beyond `user_id`.

**Alternatives considered**:

- Workflow store background job table: rejected because its schema is generic and legacy.
- In-memory state: rejected because trigger state must survive API calls.
- External scheduler database: rejected as beyond P2.

## Decision: Deterministic Tick And Manual Fire

**Rationale**: P2-7 needs a minimum closed loop and real validation. `run_due_triggers(now)` and `manual_fire_trigger(trigger_id)` are deterministic, testable, and sufficient without introducing a worker cluster.

**Alternatives considered**:

- Always-on distributed scheduler: rejected as P3/P4-scale infrastructure.
- Cron expression engine: rejected as unnecessary for one-shot, daily, and weekly minimum support.

## Decision: Delegate Execution To Personal Space

**Rationale**: The trigger target is a saved personal-space asset. Calling `execute_second_level_skill_asset` preserves P2-4 asset validation and P2-3 execution/audit path.

**Alternatives considered**:

- Execute second-level definitions directly: rejected because it bypasses personal-space active/disabled checks.
- Create a new trigger executor: rejected because it would duplicate P2-3.

## Decision: Minimal Chat Trigger Intent

**Rationale**: P2-7 must be reachable through natural language, but full dialog policy and memory belong to later slices. A deterministic, confirmation-gated flow can support the required examples and ask clarifying questions when uncertain.

**Alternatives considered**:

- Full LLM dialog policy: rejected as deferred by P2-6D follow-up.
- No chat support: rejected because P2-7 explicitly requires minimal natural-language management.
