# 测试清单

> 本文是 testing 并行开发入口。当前只组织 `P1-Core Platform` 测试任务；Market、Scheduler、Memory、Feedback、Recommendation 和 self-learning 测试继续作为 roadmap / deferred。

## P1 测试入口

- [Unit and Service Testing](./unit_and_service.md)
- [Integration Testing](./integration.md)
- [E2E Flows](./e2e_flows.md)
- Shared contract: [Run / Plan / Event](../shared_contracts/schemas/run_plan_event.md)

## Module: Unit and Service Testing

Testing doc: [unit_and_service.md](./unit_and_service.md)

- [ ] P1: Test Run creation, required fields, state/stage transitions, terminal states, and illegal transition handling; backend: [Run Kernel](../backend/modules/run_kernel.md); contract: [Run](../shared_contracts/schemas/run_plan_event.md#run).
- [ ] P1: Test message persistence, session ordering, and chat-run reference construction; backend: [Chat and Run API](../backend/modules/chat_and_run_api.md); contract: [RunEvent](../shared_contracts/schemas/run_plan_event.md#runevent).
- [ ] P1: Test Plan shape, plan action validation, version handling, and superseded/replanning status; backend: [Planning and Coordination](../backend/modules/planning_and_coordination.md); contract: [Plan](../shared_contracts/schemas/run_plan_event.md#plan).
- [ ] P1: Test event append/query ordering, checkpoint reference fields, artifact refs, and audit relation refs; backend: [Audit Trace and Artifacts](../backend/modules/audit_trace_and_artifacts.md); contract: [RunEvent](../shared_contracts/schemas/run_plan_event.md#runevent).
- [ ] P1: Test privacy/redaction boundaries for environment, event payload, artifact refs, and relation refs; contract: [Run / Plan / Event](../shared_contracts/schemas/run_plan_event.md).

## Module: Integration Testing

Testing doc: [integration.md](./integration.md)

- [ ] P1: Verify chat request creates or resumes session, persists message, creates/attaches run, and returns shared contract shapes; frontend: [Chat and Run Console](../frontend/modules/chat_and_run_console.md); backend: [Chat and Run API](../backend/modules/chat_and_run_api.md).
- [ ] P1: Verify plan generation and plan action APIs update run state/stage and emit plan events consistently; frontend: [Plan Control](../frontend/modules/plan_control.md); backend: [Planning and Coordination](../backend/modules/planning_and_coordination.md).
- [ ] P1: Verify timeline/audit query returns ordered events, checkpoints, artifacts, and relations in shared contract shapes; frontend: [Run Timeline and Audit](../frontend/modules/run_timeline_and_audit.md); backend: [Audit Trace and Artifacts](../backend/modules/audit_trace_and_artifacts.md).
- [ ] P1: Verify RunEnvironment metadata is bound and exposed without secrets; backend: [Run Kernel](../backend/modules/run_kernel.md); contract: [RunEnvironment](../shared_contracts/schemas/run_plan_event.md#runenvironment).

## Module: E2E Flows

Testing doc: [e2e_flows.md](./e2e_flows.md)

- [ ] P1: User submits a chat task, sees linked run state, and can refresh without losing messages or run reference.
- [ ] P1: User receives structured plan, approves or requests replan, and sees resulting run state update.
- [ ] P1: User opens run timeline and sees ordered events, checkpoint refs, artifact refs, and final state.
- [ ] P1: Failure path shows distinct request, stream, backend run, and missing audit states.
- [ ] P1: P1 skill reuse/creation path exposes source/explanation/audit signals when available, without requiring market or memory features.

## Deferred

- Market publish/install/governance tests.
- Scheduler recurring execution and recovery tests.
- Memory, feedback, recommendation, and self-learning tests.
- Long-term asset analytics tests.
