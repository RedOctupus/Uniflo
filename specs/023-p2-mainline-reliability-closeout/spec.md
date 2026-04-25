# Feature Specification: P2-9 Mainline Reliability Closeout

**Feature Branch**: `023-p2-mainline-reliability-closeout`  
**Created**: 2026-04-25  
**Status**: Draft  
**Input**: User description: "P2-9 Mainline Reliability Closeout"

## Product Fit & Scope *(mandatory)*

**Uniflo Goal Alignment**: This feature protects the P2 intent-to-result mainline by ensuring real user requests are routed, clarified, executed, saved, and triggered without false success. It strengthens data access provenance, Skill orchestration, pending-state continuity, trigger execution traceability, and failure honesty.

**In Scope**:

- Enforce real provider/mock policy for first-level and second-level execution results.
- Persist and continue clarification pending state across non-streaming and streaming `/api/chat`.
- Propagate downstream trigger failures and partial results honestly.
- Preserve confirmed personal-space inputs when creating and firing triggers.
- Keep non-tourism complex task failures structured and recoverable when the current skill ecosystem lacks required capabilities.
- Update tests, quickstart, architecture/feature-requirement status, and real validation evidence.

**Out of Scope**:

- P2-10 remote skill install and dependency execution closeout.
- P2-11 second-level step-to-step dataflow execution.
- P2-12 complete LLM dialog policy.
- P2-13 formal first-level renderer skill.
- P3 memory, recommendation, learning, broad recovery, or proactive automation.
- P4 identity, permission, Market publishing, installation governance, and remote distribution.
- New meeting, office, product-launch, Market, login, or provider integrations.
- Hardcoded prompt strings, city names, or fixed skill ids to pass validation.

**External References**:

- Spec Kit workflow -> Borrow -> Used only as the repository feature-governance workflow.
- Open-Meteo weather provider -> Borrow -> Used as the preferred real weather source where current local first-level capability supports it.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Honest Provider Results (Priority: P1)

A user asks a simple real-world request such as weather. The system either uses a real provider with provenance or returns a structured provider failure; it never silently treats mock/demo output as success.

**Why this priority**: False success corrupts every later save, trigger, and real validation result.

**Independent Test**: Run first-level weather route tests with a mock provider candidate in real mode and verify the user-visible status is failed or waiting for clarification, not success.

**Acceptance Scenarios**:

1. **Given** no explicit mock/debug request, **When** a first-level weather path returns mock/demo output, **Then** the response is structured failure and records provider/source.
2. **Given** a real provider returns records, **When** the request completes, **Then** the response includes real provider/source evidence.
3. **Given** a real provider returns empty records or provider error, **When** the request completes, **Then** no success status is returned.

---

### User Story 2 - Pending Continuation Safety (Priority: P1)

A user enters a vague request, receives a clarification question, then provides missing details. The system continues the original mainline from persisted pending state in both streaming and non-streaming chat.

**Why this priority**: P2 natural-language routing is not reliable if pending exists only in response metadata or can be bypassed.

**Independent Test**: Send "帮我安排一下", inspect persisted pending state, then send travel details in the same session through `run()` and `stream()` paths.

**Acceptance Scenarios**:

1. **Given** a vague user request, **When** route classification cannot identify goal/input/output, **Then** the session stores `clarification` pending.
2. **Given** `clarification` pending, **When** the user provides details, **Then** routing receives the original input plus pending summary and continues skill routing.
3. **Given** streaming `/api/chat`, **When** the same flow occurs, **Then** it emits `requires_input` or completion from the same pending gate.

---

### User Story 3 - Trigger Execution Truthfulness (Priority: P1)

A user saves a successful complex asset and creates a recurring trigger. Trigger creation inherits confirmed inputs, trigger confirmation shows them, and manual/due fire reports downstream success, partial, or failure honestly.

**Why this priority**: Scheduled automation must not report wrapper success while downstream execution failed.

**Independent Test**: Create triggers from saved assets and fire them with successful, failed, partial, empty, and provider-error execution payloads.

**Acceptance Scenarios**:

1. **Given** an asset with confirmed inputs, **When** a user says "每天早上 8 点更新", **Then** the proposed trigger includes inherited inputs and no scheduling control text in business query.
2. **Given** a trigger fire receives a failed downstream result, **When** the wrapper completes, **Then** trigger status is failed with run id, failed step, provider/source, artifact refs, and error summary where available.
3. **Given** a trigger fire receives partial or empty provider output, **When** the wrapper completes, **Then** trigger status is partial or failed, not success.

---

### User Story 4 - Non-Tourism Complex Recovery (Priority: P2)

A user asks for a product launch or meeting-preparation workflow. If no real current first-level capabilities can support it, the system returns a structured acquisition failure or pending recovery instead of tourism/weather candidates or generic chat.

**Why this priority**: P2-9 must keep the mainline honest beyond the tourism validation path without expanding provider scope.

**Independent Test**: Route a non-tourism complex prompt and verify it avoids travel/weather/old-city candidates and preserves structured failure or pending state.

**Acceptance Scenarios**:

1. **Given** a product-launch preparation request, **When** no suitable capability exists, **Then** the response reports structured acquisition failure or recoverable pending.
2. **Given** the user adds more detail after that failure/pending, **When** the session continues, **Then** the system does not drop to context-free chat.

### Edge Cases

- Mock or demo output appears inside nested step output rather than top-level provider metadata.
- A provider returns `status=completed` with empty records.
- A personal-space wrapper returns `status=success` while nested second-level execution is failed.
- A trigger request contains only control text and no business parameters.
- A trigger request explicitly overrides one inherited input while preserving all others.
- Streaming path receives a pending state created by non-streaming path, and vice versa.

## Core Workflow *(mandatory)*

- **Trigger**: User sends natural-language chat, saves a second-level asset, creates a trigger, or fires/runs due triggers.
- **Main path**:
  1. `/api/chat` creates or resumes a chat session and checks persisted pending interaction.
  2. Routing classifies into chat-only, first-level, second-level, or clarification.
  3. Provider policy validates real provider evidence before reporting success.
  4. Clarification, candidate confirmation, input completion, parameter confirmation, post-execution review, and trigger confirmation are persisted in session metadata.
  5. Saved personal-space assets persist confirmed inputs.
  6. Trigger creation merges asset defaults, last successful inputs, and explicit user overrides.
  7. Trigger fire executes through personal-space and second-level paths, then records success/partial/failure from downstream evidence.
- **Affected modules**: `modules/orchestration/api`, `modules/skill_lifecycle`, `modules/personal_space`, `modules/task_triggers`, `shared/schemas`, `tests`, `docs/feature_requirements`, `docs/architecture/followups`, and `specs/023-p2-mainline-reliability-closeout`.
- **Failure and partial-result behavior**: Provider errors, mock output, empty records, input mismatch, timeout, and partial step failure are user-visible structured failures or partial trigger results. They must include provenance and must not be transformed into success.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST reject mock/demo/placeholder provider output as success unless the user explicitly requests development or mock debugging.
- **FR-002**: System MUST prefer a real provider for weather first-level paths and expose provider/source metadata for success and failure.
- **FR-003**: System MUST persist clarification pending state for underspecified natural-language requests.
- **FR-004**: System MUST continue pending clarification using the original request, the new user reply, and persisted pending summary.
- **FR-005**: Streaming and non-streaming `/api/chat` MUST share pending/routing/confirmation safety gates.
- **FR-006**: Trigger create MUST merge `default_inputs`, `last_successful_inputs`, and explicit user overrides in that order.
- **FR-007**: Trigger create MUST exclude scheduling/control language from inherited business `query`.
- **FR-008**: Trigger fire and run-due MUST derive success, partial, or failure from downstream personal-space, second-level, first-level, and provider evidence.
- **FR-009**: Trigger fire results MUST include run id, artifact refs, failed step, provider/source, and error summary when available.
- **FR-010**: Trigger execution MUST fail or request clarification when required execution inputs are missing.
- **FR-011**: Non-tourism complex tasks with missing capabilities MUST produce structured acquisition failure or recoverable pending, not generic chat or mock success.
- **FR-012**: Existing P2-1 through P2-8 flows MUST remain compatible.

### Key Entities

- **Provider Evidence**: Provider/source identity, mock/demo flags, record count, errors, artifacts, and step metadata used to decide success.
- **Pending Interaction**: Persisted chat-session state containing route, original input, candidate, collected inputs, missing inputs, and metadata.
- **Trigger Run Evidence**: Trigger fire result with status, run id, artifacts, downstream step status, provider/source, error, and next run time.
- **Confirmed Asset Inputs**: Inputs saved on personal-space assets after successful user-confirmed execution.

### Governance Requirements

- **GR-001**: Results must preserve provenance for provider/source and must not hide mock/demo or provider failure.
- **GR-002**: Trigger runs must be auditable from trigger id to downstream run id, artifacts, failed step, and error summary.
- **GR-003**: Runtime artifacts, logs, `.env`, and temporary mock skills must not be committed.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: All required automated pytest commands and `git diff --check` pass.
- **SC-002**: Six real validation scenarios complete with a written report containing route type, pending state, provider/source, mock status, ids, and acceptance result.
- **SC-003**: No real-mode validation scenario reports success using mock/demo provider output.
- **SC-004**: Clarification continuation remains persisted and resumable in both streaming and non-streaming paths.
- **SC-005**: Trigger fire reports failed or partial for downstream failed, empty, provider-error, or partial executions.
- **SC-006**: No hardcoded validation prompt, city, or fixed skill id is required for routing success.

## Assumptions

- Existing uncommitted `docs/feature_requirements` updates are part of P2-9.
- `skills/default/*` are repository presets and are retained.
- Temporary generated mock skills and runtime validation artifacts can be removed before real validation if untracked and not user-protected.
- Missing non-tourism providers are acceptable only as honest structured failures or recoverable pending.
