# E2E Flows

## Purpose

Define the minimum P1 end-to-end flows that prove the platform foundation works from user action through frontend state, backend run lifecycle, shared contracts, and audit visibility.

## P1 Module Coverage

| E2E flow | Frontend modules | Backend modules | Shared contract |
| -------- | ---------------- | --------------- | --------------- |
| Chat task with run state | [Chat and Run Console](../frontend/modules/chat_and_run_console.md) | [Chat and Run API](../backend/modules/chat_and_run_api.md), [Run Kernel](../backend/modules/run_kernel.md) | [Run](../shared_contracts/schemas/run_plan_event.md#run), [RunEvent](../shared_contracts/schemas/run_plan_event.md#runevent) |
| Plan confirmation | [Plan Control](../frontend/modules/plan_control.md) | [Planning and Coordination](../backend/modules/planning_and_coordination.md), [Run Kernel](../backend/modules/run_kernel.md) | [Plan](../shared_contracts/schemas/run_plan_event.md#plan) |
| Timeline and audit visibility | [Run Timeline and Audit](../frontend/modules/run_timeline_and_audit.md) | [Audit Trace and Artifacts](../backend/modules/audit_trace_and_artifacts.md) | [RunEvent](../shared_contracts/schemas/run_plan_event.md#runevent), [ArtifactRef](../shared_contracts/schemas/run_plan_event.md#artifactref), [AuditRelationRef](../shared_contracts/schemas/run_plan_event.md#auditrelationref) |

## What should be tested now

- User submits a chat task, receives a linked run, and can see progress or result state.
- User sees a structured plan and can confirm or request a controlled change.
- Run timeline shows ordered events and final state after execution.
- Refresh/reopen preserves session messages and run references.
- Failure path shows distinct request, stream, backend run, and missing audit states.
- P1 skill reuse or creation path produces visible source/explanation/audit signals when available.
- Post-P1 regression keeps P2-1 creation, P2-2 acquisition, P2-3 second-level execution, P2-4 personal space, and `014` remote usability hardening working.

## Post-P1 E2E Priority

| Priority | E2E focus | Minimum acceptance |
| -------- | --------- | ------------------ |
| `P2-5` | Second-level skill automatic composition and save | Natural language need -> real LLM composition -> first-level skill acquisition/reuse -> second-level definition -> execution verification -> save or explicit save decision. |
| `P2-6A` | Natural-language routing, local second-level retrieval, and P2-5 fallback | User describes a task without skill terminology -> system classifies pure chat / first-level / second-level / clarification -> local second-level or personal asset search -> candidate confirmation gate or local miss falls back to P2-5. Completed in `016`; confirmation execution remains P2-6B. |
| `P2-6B` | Parameter confirmation and execution | Matched or newly created second-level skill -> extract provided inputs -> ask for missing inputs -> user confirms or edits -> execute through P2-3 path. |
| `P2-6C` | Save or adjust after execution | Execution result shown -> user saves, declines, or asks to adjust -> adjusted skill is revalidated and can be saved. |
| `P2-7` | Second-level skill trigger execution | Saved second-level skill -> minimal time or condition trigger -> execution through P2-3 path -> run/artifact/history visible -> enable/pause/delete works. |
| `P2-11` | LLM-agent dialog and tool argument policy | Natural language user input -> LLM-agent intent/parameter/tool-argument policy -> schema and safety guardrails -> no dependency on fixed phrases, `query:` format, or provider-specific extraction rules for mainline success. |
| `P2-12` | Second-level dataflow execution | Multi-step second-level skill -> upstream first-level output becomes downstream input through explicit binding -> intermediate artifacts and failure boundaries are visible. |
| `P2-13` | First-level renderer skill | Raw skill outputs -> formal renderer first-level skill -> user-facing summary artifact with source/provider/audit evidence. |
| P2 final acceptance | Full P2 closeout | Clean-env run covers P2-1 through P2-13, real LLM/API/provider/remote acquisition, dataflow, renderer, save and trigger execution without mock success or leftover generated skills. |
| `P3` | Memory baseline and routing | Conversation and global cross-conversation memory can be extracted, retrieved, injected, disabled, and explained without silently changing user intent. |
| `P4` | Identity and Market | Login/permission exists before publish/install/governance market e2e is treated as mainline. |

## Minimum Test Matrix

| Scenario | Minimum acceptance |
| -------- | ------------------ |
| Happy path chat run | Submit task -> run created -> plan/result/progress visible -> final state shown. |
| Plan control path | Plan visible -> user approves or replans -> backend state/event update appears. |
| Recovery visibility path | Interrupted or failed run shows persisted messages, run state, and available checkpoint/audit refs. |
| Audit path | Timeline shows ordered events, artifact refs, relation refs, and safe unavailable states. |
| P1 skill path | Skill reuse/creation emits explainable source or relation signals without requiring market/memory features. |

## What is deferred

- Complete Scheduler platform lifecycle e2e beyond `P2-7` minimal second-level triggers.
- Memory-driven personalization e2e until `P3`.
- Feedback, recommendation, and self-learning e2e until `P3`.
- Complete market lifecycle e2e until `P4` identity and permission are available.

## Related frontend/backend/shared modules

- [Chat and Run Console](../frontend/modules/chat_and_run_console.md)
- [Plan Control](../frontend/modules/plan_control.md)
- [Run Timeline and Audit](../frontend/modules/run_timeline_and_audit.md)
- [Run Kernel](../backend/modules/run_kernel.md)
- [Chat and Run API](../backend/modules/chat_and_run_api.md)
- [Planning and Coordination](../backend/modules/planning_and_coordination.md)
- [Audit Trace and Artifacts](../backend/modules/audit_trace_and_artifacts.md)
- [Run / Plan / Event contract](../shared_contracts/schemas/run_plan_event.md)

## Governance Boundary

- [Governance principles](../governance/principles.md)
- [Reference boundary](../governance/reference_boundary.md)
- [Core function requirements index](../roadmap/core_function_requirements.md)
