# 前端改造清单

> 本文是 frontend 并行开发入口。当前只组织 `P1-Core Platform` 任务；Market、Scheduler、Memory、Feedback、Recommendation 和 self-learning 继续作为 roadmap / deferred。

## P1 模块入口

- [Chat and Run Console](./modules/chat_and_run_console.md)
- [Plan Control](./modules/plan_control.md)
- [Run Timeline and Audit](./modules/run_timeline_and_audit.md)
- Shared contract: [Run / Plan / Event](../shared_contracts/schemas/run_plan_event.md)
- Testing: [unit/service](../testing/unit_and_service.md), [integration](../testing/integration.md), [e2e flows](../testing/e2e_flows.md)

## Module: Chat and Run Console

Module doc: [chat_and_run_console.md](./modules/chat_and_run_console.md)

- [ ] P1: Update chat task creation UI to persist and display `session_id` and linked `run_id`; contract: [Run](../shared_contracts/schemas/run_plan_event.md#run); tests: [integration](../testing/integration.md).
- [ ] P1: Restore ordered messages, run reference, and last known run state on refresh/reopen; contract: [RunEvent](../shared_contracts/schemas/run_plan_event.md#runevent); tests: [e2e flows](../testing/e2e_flows.md).
- [ ] P1: Render streaming/progress updates in event sequence order without reordering user messages; contract: [RunEvent](../shared_contracts/schemas/run_plan_event.md#runevent); tests: [integration](../testing/integration.md).
- [ ] P1: Add distinct UI states for request failure, stream interruption, backend run failure, missing audit data, and completed run; contract: [Run](../shared_contracts/schemas/run_plan_event.md#run); tests: [e2e flows](../testing/e2e_flows.md).

## Module: Plan Control

Module doc: [plan_control.md](./modules/plan_control.md)

- [ ] P1: Render structured `Plan.summary`, ordered `PlanStep` items, dependencies, risks, and confirmation status; contract: [Plan](../shared_contracts/schemas/run_plan_event.md#plan); tests: [e2e flows](../testing/e2e_flows.md).
- [ ] P1: Wire approve, reject, edit, and replan controls to explicit `PlanAction` values with `plan_id`, `version`, and `run_id`; contract: [Plan](../shared_contracts/schemas/run_plan_event.md#plan); tests: [integration](../testing/integration.md).
- [ ] P1: Display active, replanning, superseded, approved, and rejected plan states without guessing from prose; contract: [Plan](../shared_contracts/schemas/run_plan_event.md#plan); tests: [unit/service](../testing/unit_and_service.md).
- [ ] P1: Disable controls when required plan fields or allowed next actions are missing; contract: [Plan](../shared_contracts/schemas/run_plan_event.md#plan); tests: [e2e flows](../testing/e2e_flows.md).

## Module: Run Timeline and Audit

Module doc: [run_timeline_and_audit.md](./modules/run_timeline_and_audit.md)

- [ ] P1: Render run timeline in ascending `RunEvent.seq` order with stage, timestamp, event type, and safe display payload; contract: [RunEvent](../shared_contracts/schemas/run_plan_event.md#runevent); tests: [integration](../testing/integration.md).
- [ ] P1: Group timeline by intake, plan, confirm, execute, checkpoint, audit, and complete stages; contract: [Run](../shared_contracts/schemas/run_plan_event.md#run); tests: [e2e flows](../testing/e2e_flows.md).
- [ ] P1: Show checkpoint, artifact, and audit relation references without raw local paths or private payloads; contract: [Checkpoint](../shared_contracts/schemas/run_plan_event.md#checkpoint), [ArtifactRef](../shared_contracts/schemas/run_plan_event.md#artifactref), [AuditRelationRef](../shared_contracts/schemas/run_plan_event.md#auditrelationref); tests: [integration](../testing/integration.md).
- [ ] P1: Represent missing, redacted, deleted, or partial audit data explicitly; contract: [RunEvent](../shared_contracts/schemas/run_plan_event.md#runevent); tests: [e2e flows](../testing/e2e_flows.md).

## Deferred

- Market page, install/publish flow, market trust UI.
- Scheduler management and recurring task history UI.
- Memory, feedback, recommendation, and self-learning UI.
- Full personal space asset management beyond P1 run/skill references.
