# Feature Specification: P2-6B LLM-Assisted Routing And Execution Loop

**Feature Branch**: `017-llm-routing-execution-loop`  
**Created**: 2026-04-25  
**Status**: Draft  
**Input**: User description: "P2-6B: LLM/检索辅助自然语言路由 + 候选确认、参数补全与执行闭环"

## Product Fit & Scope *(mandatory)*

**Uniflo Goal Alignment**: This feature lets users express an ordinary natural-language need and move from intent classification to skill-backed execution without knowing first-level skills, second-level skills, routes, or execution contracts. It improves the main interaction loop while preserving Uniflo's existing skill lifecycle boundaries, traceability, and confirmation gates.

**In Scope**:

- LLM-assisted natural-language route classification with capability-context retrieval and deterministic fallback.
- Structured route decision validation and metadata for classifier source, confidence, reason, candidate need summary, and required input suggestions.
- `/api/chat` pending-state handling for candidate confirmation, input completion, parameter confirmation, first-level remote/dependency confirmation, and clarification continuation.
- Second-level candidate confirmation, required input extraction, missing input prompts, parameter confirmation, and execution through the existing P2-3 second-level execution path.
- P2-5 auto-composed candidates reuse the same confirmation, input, and execution loop without saving after execution.
- First-level routes call existing P2-2 first-level acquisition and surface pending remote/dependency confirmations without pretending execution succeeded.
- User-visible natural-language summaries plus structured session/run metadata.
- Automated tests with fake classifier/extractor injection and real `/api/chat` validation evidence.

**Out of Scope**:

- Saving execution results or auto-composed candidates after execution.
- User dissatisfaction adjustment or regeneration after execution.
- Timed or conditional triggers.
- Market/store, identity, permission systems, or publishing workflows.
- Long-term memory, recommendation, self-learning, or vector databases.
- Remote second-level skill search.
- Mocking real LLM/network validation as successful.

**External References** *(required if inspired by another project)*:

- None. This extends existing OpenUniflo P2 skill lifecycle and main-interaction artifacts.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Assisted route decision (Priority: P1)

A user describes a need in natural language without using internal skill terminology. The system considers available local and personal capabilities, uses an LLM-assisted classifier when available, and returns the correct path or a safe deterministic fallback.

**Why this priority**: Reliable classification is the entry point for every P2-6B continuation path.

**Independent Test**: Can be tested by injecting a fake classifier and by calling `/api/chat` with chat-only, first-level, second-level, and ambiguous prompts.

**Acceptance Scenarios**:

1. **Given** a valid LLM classifier decision, **When** the user submits a task prompt, **Then** the system uses the structured decision and records classifier metadata.
2. **Given** invalid classifier output or an LLM exception, **When** the user submits a task prompt, **Then** the system falls back to deterministic classification and `/api/chat` does not fail.
3. **Given** local first-level manifests, local second-level definitions, and personal-space assets, **When** classification runs, **Then** the classifier input includes bounded summaries of all three capability sources and pending session state when present.

---

### User Story 2 - Confirm and execute a second-level candidate (Priority: P1)

A user asks for a reusable or complex task. The system finds or creates a candidate, explains it in user-friendly language, accepts natural-language confirmation, collects required inputs, asks for missing values, confirms parameters, and executes the second-level skill.

**Why this priority**: It closes the P2-6A candidate gate and proves the main interaction can reach real execution.

**Independent Test**: Can be tested through `/api/chat` using a seeded local second-level skill or personal-space asset and fake execution dependencies in automated tests.

**Acceptance Scenarios**:

1. **Given** a local or personal second-level match, **When** the user confirms "use the first one", **Then** the system attempts parameter extraction and moves to missing-input or parameter-confirmation state.
2. **Given** required inputs are missing, **When** the user supplies them, **Then** the system summarizes parameters and waits for confirmation.
3. **Given** confirmed parameters, **When** the user confirms execution, **Then** the system calls the existing second-level execution path and returns the result with structured metadata.
4. **Given** no local candidate matches, **When** P2-5 creates a candidate, **Then** the same confirmation and execution loop applies without saving after execution.

---

### User Story 3 - First-level and clarification continuations (Priority: P2)

A user asks for a simple atomic capability or an underspecified task. The system either acquires a first-level skill through P2-2 or asks for clarification and continues assisted classification after the user replies.

**Why this priority**: It prevents P2-6B from only handling second-level cases and keeps the main route set complete.

**Independent Test**: Can be tested by injecting acquisition results and by continuing the same chat session after a clarification question.

**Acceptance Scenarios**:

1. **Given** a first-level route decision, **When** the user submits a simple task, **Then** the system calls P2-2 acquisition and reports local/create/remote-pending/dependency-pending status.
2. **Given** remote or dependency confirmation is required, **When** the user confirms or rejects, **Then** the system continues the acquisition path and never labels pending work as successful execution.
3. **Given** a clarification-required decision, **When** the user provides missing details in the same session, **Then** the system re-runs assisted classification with pending context.

### Edge Cases

- LLM output is malformed, incomplete, low confidence, or contradicts retrieved capability context.
- LLM/network/configuration is unavailable.
- User rejects or cancels a pending candidate, parameter set, remote install, or dependency install.
- Required input extraction produces partial or invalid values.
- Second-level execution returns a structured failure.
- P2-5 fallback cannot create a candidate because LLM planning, acquisition, assembly, or validation fails.
- Chat-only input must not trigger skill acquisition, candidate creation, or execution.

## Core Workflow *(mandatory)*

- **Trigger**: User sends a prompt to `/api/chat`; `/api/interaction/route` remains available for route-only callers.
- **Main path**: If chat session metadata contains pending state, process that state first. Otherwise collect bounded capability context, run assisted classification with deterministic fallback, and dispatch to chat-only, first-level acquisition, second-level candidate handling, or clarification.
- **Affected modules**: `shared/schemas`, `modules/skill_lifecycle`, `modules/orchestration/api`, `modules/orchestration/runtime/tools`, `modules/personal_space`, `docs`, `specs`, and tests.
- **Failure and partial-result behavior**: Classifier/extractor failures degrade to deterministic behavior. Execution/acquisition failures return structured user-visible errors and metadata. Pending remote/dependency confirmations remain pending until user action. No credentials, raw tracebacks, or unbounded model output are stored.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST produce a structured classification result containing route type, confidence, reason, candidate need summary, suggested required inputs, existing second-level match likelihood, and first-level sufficiency.
- **FR-002**: System MUST include bounded summaries of local first-level skills, local second-level definitions, personal-space second-level assets, and pending session state in the assisted classifier input.
- **FR-003**: System MUST validate LLM classifier output against schema before using it.
- **FR-004**: System MUST fall back to deterministic classification when LLM invocation fails, output is invalid, confidence is too low, or the decision is unsafe.
- **FR-005**: System MUST keep `chat_only` prompts on the existing chat path without triggering skill acquisition, auto-composition, or execution.
- **FR-006**: System MUST convert second-level route hits into user-friendly pending candidate confirmation responses.
- **FR-007**: System MUST parse natural-language candidate confirmation, rejection, and cancellation for pending second-level candidates.
- **FR-008**: System MUST extract required second-level execution inputs from the original prompt and follow-up messages using rule-based logic with optional schema-validated LLM assistance.
- **FR-009**: System MUST ask for missing required inputs and then summarize parameters for user confirmation before execution.
- **FR-010**: System MUST execute confirmed second-level candidates through the existing P2-3 execution API only after parameter confirmation.
- **FR-011**: System MUST route P2-5 fallback candidates through the same candidate, input, parameter-confirmation, and execution loop without saving after execution.
- **FR-012**: System MUST call existing P2-2 acquisition for first-level route decisions and expose pending remote/dependency confirmations when required.
- **FR-013**: System MUST store enough session/run metadata to trace classification, route decision, pending state, confirmation, parameter extraction, acquisition, and execution.
- **FR-014**: System MUST preserve `/api/interaction/route` compatibility for P2-6A callers.
- **FR-015**: System MUST update roadmap, requirement, matrix, quickstart, and architecture documentation affected by the P2-6B behavior.

### Key Entities *(include if feature involves data)*

- **Capability Context**: Bounded summaries of available first-level and second-level capabilities and pending session state used for assisted classification.
- **Classification Decision**: Structured route decision with confidence, reason, need summary, input suggestions, and fallback metadata.
- **Pending Interaction State**: Session-level state for candidate confirmation, input completion, parameter confirmation, remote/dependency confirmation, and clarification.
- **Parameter Extraction Result**: Structured required-input values, missing inputs, confidence, reason, and extraction source.
- **Interaction Continuation Result**: User-visible response and metadata produced after handling pending state or a new route.

### Governance Requirements *(include if applicable)*

- **GR-001**: LLM prompts and stored metadata MUST use bounded capability/session summaries and MUST NOT store raw credentials, environment secrets, tracebacks, or unbounded provider output.
- **GR-002**: Execution and acquisition metadata MUST identify whether work is completed, failed, or still pending; pending states MUST NOT be reported as successful execution.
- **GR-003**: Real validation evidence MUST distinguish true LLM/network success from fallback or blocked conditions.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Automated tests cover LLM classifier success, invalid output fallback, exception fallback, and capability context contents.
- **SC-002**: Automated tests cover `/api/chat` continuation for chat-only, first-level acquisition, second-level candidate confirmation, missing input, parameter confirmation, execution, P2-5 fallback, clarification, and remote/dependency pending states.
- **SC-003**: Existing P2-1 through P2-6A key regression suites continue to pass.
- **SC-004**: At least one real `/api/chat` validation run records a successful real LLM classifier decision, or records the exact network/credential/proxy blocker after an escalated retry.
- **SC-005**: At least one real `/api/chat` validation run reaches second-level execution through candidate confirmation and parameter confirmation, or records the exact dependency blocker without mock success.

## Assumptions

- Current P2-1 through P2-6A behavior is the baseline and should not regress.
- Session pending state can be stored in existing chat session metadata and messages unless implementation proves a small helper is necessary.
- LLM classifier and parameter extractor are injectable for tests.
- First-level route execution readiness is represented by existing P2-2 acquisition and usability verification paths.
