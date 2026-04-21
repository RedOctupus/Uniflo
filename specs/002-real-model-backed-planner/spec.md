# Feature Specification: Real Model Backed Planner

**Feature Branch**: `002-real-model-backed-planner`  
**Created**: 2026-04-21  
**Status**: Draft  
**Input**: User description: "Create a new implementation slice for real LLM-driven structured Plan generation. Build on the completed 001 run-plan-event backend loop, keep POST /api/runs compatible, reuse the existing model runtime entrypoint, validate model output into the current Plan / PlanStep contract, and safely fall back to the current rule-based minimal plan whenever model planning is unavailable or unsafe."

## Product Fit & Scope *(mandatory)*

**Uniflo Goal Alignment**: This slice improves the P1 Plan control foundation by making the plan shown to users substantially more specific and useful for open-ended tasks while preserving the already completed Run / Plan / Event / Audit backend loop. It supports Uniflo's goal of turning user intent into usable, structured, traceable plans before execution, without expanding into execution, market, scheduler, memory, recommendation, or full skill lifecycle scope.

**Problem / Context**: `001-run-plan-event-backend-loop` delivered the backend-first minimum loop: a task creates a run, returns a structured plan, supports approve/reject/replan, records ordered events, and exposes audit/timeline queries. That loop intentionally used a minimal rule-based planner so the platform contract could stabilize first. The current product now needs an initial experiential upgrade: plans for open-ended user tasks should look like real task decomposition rather than fixed fallback templates, but the contract and safety guarantees from `001` must remain intact.

**Why This Slice Now**: The next most valuable step for early product experience is not full execution or UI work; it is making the plan itself credible. Users can already create a run and inspect a plan. If that plan is generic, the experience still feels like scaffolding. A model-backed planner lets the same backend loop produce more contextual steps, risks, and expected outputs while still stopping at the confirmation boundary.

**Relationship to `001-run-plan-event-backend-loop`**: This feature depends on `001` and extends only the plan generation behavior inside the existing run-plan loop. It does not replace the `Run`, `Plan`, `PlanStep`, `RunEvent`, audit query, or plan-action contracts created in `001`. The same task submission and replan flows remain the acceptance surface, but the plan may now originate from a model-backed path when safe.

**Why Separate From `001`**: `001` established platform contracts, state transitions, event ordering, and backend verification. Reopening it to add model behavior would mix foundation stabilization with quality-of-plan improvement, making regression analysis harder and weakening the record of what the first slice proved. This separate slice keeps the original backend loop stable while adding a bounded enhancement with its own fallbacks and tests.

**Backend-first Delivery Strategy**: Acceptance is proven through backend API and service validation. Frontend work is not a gating item. The existing run creation response shape must remain compatible so any current CLI, API, or future frontend consumer built against `001` continues to work.

**In Scope**:

- Add a model-backed plan generation path behind the existing planner role.
- Reuse the existing model runtime capability as the single model-call entrypoint.
- Convert the user task and normalized task understanding into a structured planning request suitable for plan generation.
- Parse model output into the current structured `Plan` and `PlanStep` contract.
- Validate model output with JSON parsing and contract validation before exposing or storing it.
- Fall back to the current minimal rule-based plan when model configuration is missing, the model is unavailable, output is invalid, a timeout occurs, or any model/planning exception is raised.
- Preserve the current `POST /api/runs` response structure and plan-action behavior.
- Allow replan to use the same model-backed planning path and the same fallback behavior.
- Add a minimal safe planner source marker, such as `planner_mode`, with values that distinguish model-backed planning from rule fallback without revealing prompt, credentials, chain-of-thought, or sensitive context.
- Add validation coverage for model success, invalid model output, model errors, missing credentials or configuration, fallback behavior, replan behavior, and sensitive payload non-disclosure.

**Out of Scope**:

- Executing the plan.
- Complete skill reuse or skill creation lifecycle.
- Market publish, install, browse, trust, or governance workflows.
- Scheduler, recovery, recurring job execution, or scheduled run history.
- Memory, feedback, recommendation, personalization, or self-learning behavior.
- Frontend page implementation or UI redesign.
- Full prompt visualization or prompt debugging surfaces.
- Multi-provider comparison, provider ranking, or optimization across model providers.
- Large-scale planner orchestration refactor, role protocol expansion, or multi-agent planning architecture.

**External References** *(required if inspired by another project)*:

- Current P1 governance and capability matrices -> Adapt -> Keep this slice inside the Plan control and Run traceability foundation.
- `001-run-plan-event-backend-loop` -> Extend -> Reuse the existing run-plan-event acceptance surface and preserve its behavior.
- Historical phase or roadmap material -> Do not copy -> Treat as boundary context only; do not pull deferred Market, Scheduler, Memory, Recommendation, or self-learning scope into this slice.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Generate Specific Plan (Priority: P1)

As a user submitting an open-ended task, I need the returned plan to contain task-specific steps, caveats, and expected outputs, so I can decide whether the system understood my goal before approving or replanning.

**Why this priority**: This is the core product experience improvement. The run-plan loop already exists; the plan must now become useful enough for early user evaluation.

**Independent Test**: Submit a representative open-ended task through the existing backend run creation path with model planning available, then verify the returned plan is still contract-compatible and contains task-specific steps rather than only the generic minimal fallback steps.

**Acceptance Scenarios**:

1. **Given** model planning is configured and available, **When** a user submits an open-ended task, **Then** the response includes the same run and plan structure as before, with a plan that contains task-specific summary, ordered steps, and expected outputs.
2. **Given** model planning succeeds, **When** the plan is inspected through run creation or plan query, **Then** the plan is marked with a safe source indicator showing model-backed planning without exposing prompt text, credentials, chain-of-thought, or hidden context.
3. **Given** the returned plan is used in the existing approval flow, **When** the user approves it, **Then** existing plan-action behavior and event ordering remain compatible with the previous backend loop.

---

### User Story 2 - Fall Back Safely (Priority: P1)

As a developer or operator, I need the system to keep returning a valid minimal plan when model planning cannot be used, so local development, tests, and degraded environments remain functional.

**Why this priority**: The current backend loop must remain reliable without model credentials or network availability. Model planning is an enhancement, not a hard dependency.

**Independent Test**: Simulate missing model credentials, model errors, invalid JSON, timeout, and contract validation failure, then verify the existing minimal plan is returned with a fallback source indicator and no broken run state.

**Acceptance Scenarios**:

1. **Given** model configuration is missing, **When** a user submits a task, **Then** the system returns a valid structured plan from the rule fallback path and keeps the run creation response compatible.
2. **Given** the model returns invalid JSON or a plan that does not pass contract validation, **When** planning completes, **Then** the invalid model output is discarded and a valid rule fallback plan is returned.
3. **Given** the model call times out or raises an error, **When** planning completes, **Then** the run remains usable, a valid fallback plan is returned, and no sensitive model error details are exposed to the user-facing payload.

---

### User Story 3 - Replan With Same Planner Guarantees (Priority: P2)

As a user requesting replan, I need the replacement plan to use the same model-backed quality path when available and the same fallback behavior when not, so replan does not regress to a separate or inconsistent planning experience.

**Why this priority**: Replan was part of the completed control loop and must stay aligned with the primary planner behavior, but it depends on the create-plan path being stable first.

**Independent Test**: Create a run and request replan with model planning available and unavailable, then verify the new plan version, supersession traceability, planner source marker, and fallback behavior.

**Acceptance Scenarios**:

1. **Given** an existing plan awaiting confirmation and model planning available, **When** replan is requested, **Then** the new plan version is generated through the same model-backed planning path and preserves previous-to-new plan traceability.
2. **Given** replan is requested while model planning fails or is unavailable, **When** planning completes, **Then** the new plan version is produced through the rule fallback path and existing replan traceability remains intact.

### Edge Cases

- Model planning is disabled, unconfigured, or missing credentials.
- Model service returns invalid JSON, empty output, partial output, or a structurally valid object that does not satisfy the plan contract.
- Model call exceeds the allowed planning time or raises an authentication, rate limit, network, validation, or unexpected error.
- Model output includes extra fields, unsafe fields, hidden reasoning, prompt echoes, raw credentials, local file paths, or large private text.
- Model output includes zero steps, duplicate step identifiers, invalid dependencies, unsupported statuses, or steps that cannot be ordered.
- Replan receives a reason that includes sensitive content or a stale plan version.
- Fallback plan generation itself must remain deterministic and safe when model planning fails.

## Core Workflow *(mandatory)*

- **Trigger**: A user submits a task through the existing backend run creation path, or requests replan through the existing plan-action path.
- **Main path**:
  1. The task enters the existing run-plan loop and receives normalized task understanding.
  2. If model planning is enabled and usable, the planner creates a bounded structured planning request from the user task and normalized understanding.
  3. The model returns a structured plan candidate.
  4. The candidate is parsed, validated, bounded, and converted into the current plan contract.
  5. If validation succeeds, the run stores and returns the model-backed plan with a safe planner source marker.
  6. If any model path condition fails, the planner generates the existing minimal rule-based plan and marks it as fallback.
  7. The existing run event, plan action, plan query, audit query, and replan flows continue to operate on the resulting contract-compatible plan.
- **Affected modules**: Existing backend planner service, normalization service, model runtime, run engine, API route surface, shared plan contract consumers, and backend tests. Frontend remains a future consumer only.
- **Failure and partial-result behavior**: Model failures must not fail run creation or replan when the rule fallback can produce a valid plan. Unsafe or invalid model output must not be stored or returned. User-facing payloads may identify that fallback occurred but must not expose raw prompts, credentials, chain-of-thought, full hidden context, or provider-internal error details.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST attempt model-backed plan generation when model planning is enabled and model configuration is usable.
- **FR-002**: System MUST preserve the current run creation response structure, including the structured plan returned for the submitted task.
- **FR-003**: System MUST preserve the current `Plan` and `PlanStep` contract for every returned and stored plan, regardless of planner source.
- **FR-004**: System MUST use the existing model runtime capability as the model-call entrypoint and MUST NOT introduce a second independent model-call gateway.
- **FR-005**: System MUST combine the original user task and normalized task understanding into a bounded planning input.
- **FR-006**: System MUST parse model output as structured JSON before treating it as a plan candidate.
- **FR-007**: System MUST validate parsed model output against the current plan contract before storing, returning, or using it in plan actions.
- **FR-008**: System MUST discard model output and use the rule fallback plan when JSON parsing fails, contract validation fails, the model is unavailable, model configuration is missing, a timeout occurs, or any model path exception is raised.
- **FR-009**: System MUST keep the existing minimal rule-based plan path available for local development, automated tests, and degraded runtime environments.
- **FR-010**: System MUST include a minimal safe planner source marker for generated plans or related events, distinguishing model-backed planning from rule fallback.
- **FR-011**: System MUST NOT expose raw prompts, credentials, chain-of-thought, hidden planning context, raw provider responses, stack traces, or sensitive model error details in user-facing plan, event, run, or audit payloads.
- **FR-012**: System MUST apply the same model-backed planning and fallback rules to replan as to initial plan generation.
- **FR-013**: System MUST preserve existing approve, reject, replan, status, plan query, event query, and audit query behavior from the completed backend loop.
- **FR-014**: System MUST allow automated tests to inject or simulate model success, invalid JSON, model error, missing configuration, and sensitive payload cases without requiring live model access.
- **FR-015**: System MUST produce a valid fallback plan even when model planning cannot run, so missing model credentials do not block local backend validation.

### Key Entities *(include if feature involves data)*

- **Planner Input**: Bounded planning context derived from the user's task and normalized task understanding. It may include safe intent, domain, constraints, missing information, and resource needs.
- **Plan Candidate**: Model-produced structured object that is not trusted until parsing, validation, and safety checks pass.
- **Plan**: Contract-compatible structured plan linked to a run, including summary, status, version, ordered steps, risks, and confirmation requirement.
- **PlanStep**: Ordered unit of planned work with stable identity, title, description, dependency references, status, role label, and expected output.
- **Planner Source Marker**: Safe metadata that identifies whether the accepted plan came from model-backed planning or rule fallback.
- **Fallback Reason Category**: Bounded internal or audit-safe category describing why fallback occurred, such as missing configuration, invalid model output, timeout, or model error, without sensitive details.

### Governance Requirements *(include if applicable)*

- **GR-001**: This feature MUST remain within P1 Plan control and Run traceability scope and MUST NOT introduce detailed Market, Scheduler, Memory, Feedback, Recommendation, self-learning, execution, or full skill lifecycle behavior.
- **GR-002**: Shared plan contracts MUST continue to lead cross-boundary behavior; backend routes, CLI flows, events, and future frontend consumers must receive compatible plan shapes.
- **GR-003**: User-visible planner source state MUST be traceable through backend-verifiable plan or event data without revealing sensitive internals.
- **GR-004**: Planning input, model output, events, and fallback data MUST be minimized, bounded, and safe for audit or display.
- **GR-005**: Local development and automated test environments MUST remain usable without live model credentials.
- **GR-006**: Model-backed output MUST be treated as untrusted until parsed, validated, and filtered into the current contract.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: With model planning available, at least 90% of representative open-ended planning test cases return contract-valid plans with task-specific steps beyond the generic fallback template.
- **SC-002**: With model planning unavailable or failing, 100% of covered failure cases return a contract-valid rule fallback plan instead of failing run creation or replan.
- **SC-003**: Existing backend loop tests from `001-run-plan-event-backend-loop` continue to pass after this slice is implemented.
- **SC-004**: The existing task submission path returns the same top-level run and plan response structure as before for both model-backed and fallback plans.
- **SC-005**: Automated tests cover successful model output, invalid JSON, model error, missing configuration, and sensitive payload non-disclosure.
- **SC-006**: Replan produces a new contract-valid plan version with the same planner source and fallback guarantees as initial plan generation.
- **SC-007**: User-facing plan, event, run, and audit payloads expose no raw prompt, credential, chain-of-thought, provider stack trace, or sensitive hidden context in validation tests.

### Acceptance Criteria

- **AC-001**: Given the existing run creation request, when model planning succeeds, the response remains compatible and the returned plan has `planner_mode` or equivalent safe source metadata indicating model-backed planning.
- **AC-002**: Given an open-ended task, when model planning succeeds, the returned plan contains a more specific summary and ordered steps than the minimal fallback template.
- **AC-003**: Given missing model credentials or disabled model planning, when a task is submitted, the response still includes a valid structured fallback plan.
- **AC-004**: Given invalid model JSON, invalid plan structure, model timeout, or model exception, when planning completes, the returned plan is the rule fallback plan and no unsafe model payload is exposed.
- **AC-005**: Given a model-backed or fallback plan awaiting confirmation, when approve/reject/replan flows are used, existing run state, plan status, and event ordering behavior from `001` remains intact.
- **AC-006**: Given replan is requested, when model planning succeeds or fails, the resulting replacement plan preserves version traceability and uses the same source marking and fallback guarantees.
- **AC-007**: Given backend tests run without a live model key, when model planning is unavailable, tests can still validate the fallback path deterministically.

## Assumptions

- The existing run-plan-event backend loop from `001` is the stable base and remains the compatibility target.
- Model planning is an optional enhancement. Fallback behavior is required, not exceptional.
- The first model-backed planner only needs structured plan generation; it does not need to execute, retrieve skills, call tools, or create assets.
- The safe source marker may live on the plan, a plan event, or both, as long as it is backend-verifiable and does not alter existing required response fields incompatibly.
- Exact model provider selection, timeout value, and configuration names are planning-phase decisions, provided they reuse the existing model runtime capability.
- Prompt content and provider responses are internal implementation details and are not part of user-facing acceptance.

