# Feature Specification: P2-6C Post-Execution Save Adjustment Loop

**Feature Branch**: `018-post-execution-review`  
**Created**: 2026-04-25  
**Status**: Draft  
**Input**: User description: "P2-6C: execution after-save and dissatisfaction adjustment loop for natural-language second-level skill execution"

## Product Fit & Scope *(mandatory)*

**Uniflo Goal Alignment**: This feature completes the immediate P2 natural-language interaction loop by letting users decide what happens after a second-level skill execution. Successful or structured failed executions become reviewable moments where users can save reusable capability to personal space, end without saving, or request an adjusted candidate that re-enters the existing confirmation and execution loop.

**In Scope**:

- Post-execution pending state after confirmed second-level execution in `/api/chat`.
- User-controlled save of reusable second-level skill assets through existing personal-space APIs.
- User-controlled no-save/end path that clears pending state without creating an asset.
- Dissatisfaction or adjustment requests that generate a new candidate through existing P2-5 auto-composition when no formal revision mechanism exists.
- Re-entry of adjusted candidates into the existing P2-6B candidate confirmation, input completion, parameter confirmation, and execution loop.
- Streaming and non-streaming `/api/chat` parity for post-execution review, save, end, and adjustment paths.
- Documentation, quickstart evidence, and roadmap/matrix updates for P2-6C only.

**Out of Scope**:

- Timed or condition-triggered execution.
- Global long-term memory, recommendation, self-learning, or automatic preference tuning.
- Market/store, remote second-level skill retrieval, publishing, identity, permissions, or user login.
- Vector databases or recommendation ranking.
- Complex version management, diff UI, or automatic overwrite of existing second-level skills.
- Automatic saving of every execution result.
- Saving a one-time run result as if it were a reusable skill asset.

**External References** *(required if inspired by another project)*:

- None. This extends the existing OpenUniflo P2 skill lifecycle, personal-space, and natural-language interaction artifacts.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Review after execution (Priority: P1)

A user completes a natural-language second-level skill execution. Instead of ending immediately, the system summarizes the result and asks whether the reusable capability should be saved, adjusted, or ended.

**Why this priority**: This is the required transition from P2-6B execution into the P2-6C post-execution loop.

**Independent Test**: Can be tested by executing a second-level candidate through `/api/chat` with a fake or local execution dependency and inspecting pending state plus user-visible response.

**Acceptance Scenarios**:

1. **Given** a confirmed second-level candidate executes successfully, **When** execution completes, **Then** the system stores a post-execution review pending state with candidate, input, execution, run, and source metadata.
2. **Given** a confirmed second-level candidate returns a structured failure, **When** execution completes, **Then** the system stores a post-execution review pending state with failure summary and allows save, adjustment, or end decisions.
3. **Given** `/api/chat` is called with `stream: true`, **When** execution completes, **Then** the SSE response emits a `requires_input` event for post-execution review.

---

### User Story 2 - Save reusable capability (Priority: P1)

A user confirms that the executed capability should be reusable later. The system saves the underlying second-level skill to personal space and returns an asset summary.

**Why this priority**: P2-6C must turn useful second-level executions into personal-space assets only after explicit user confirmation.

**Independent Test**: Can be tested by replying "保存" or "save it" to a post-execution pending state and verifying personal-space list/detail plus later routing hit.

**Acceptance Scenarios**:

1. **Given** a post-execution review pending state, **When** the user clearly asks to save, **Then** the system calls the existing personal-space save API with the executed second-level skill id and run metadata.
2. **Given** personal-space save succeeds, **When** the response is returned, **Then** it includes a user-readable asset summary and clears the pending state.
3. **Given** personal-space save fails validation or persistence, **When** the response is returned, **Then** the failure is structured and not reported as a successful save.
4. **Given** a saved asset exists, **When** a similar future natural-language request is routed, **Then** the personal-space candidate can be returned by existing P2-6A/P2-6B search.

---

### User Story 3 - End without saving (Priority: P2)

A user decides the executed capability should not be saved. The system ends the review cleanly without creating personal-space assets.

**Why this priority**: Saving must remain explicitly user-controlled and reversible by simply declining.

**Independent Test**: Can be tested by replying "不保存" or "结束" to a post-execution pending state and verifying no save call and no stored pending state.

**Acceptance Scenarios**:

1. **Given** a post-execution review pending state, **When** the user clearly declines saving or ends the interaction, **Then** the system clears pending state and creates no asset.
2. **Given** the no-save path completes, **When** the user sends a new prompt, **Then** the prompt starts normal P2-6B routing without stale review context.

---

### User Story 4 - Adjust and retry (Priority: P2)

A user is dissatisfied with the result or wants the capability changed. The system records the adjustment request, generates an adjusted candidate, and sends it back through the existing confirmation and execution loop.

**Why this priority**: P2-6C must support the minimum user repair loop after execution without implementing full version management.

**Independent Test**: Can be tested by replying "不满意，改成..." to a post-execution pending state, injecting P2-5 auto-composition, and confirming the returned adjusted candidate.

**Acceptance Scenarios**:

1. **Given** a post-execution review pending state, **When** the user asks for an adjustment, **Then** the system records the adjustment note and calls existing P2-5 auto-composition with the original need, original candidate context, collected inputs, execution summary, and adjustment note.
2. **Given** adjusted candidate generation succeeds, **When** the response is returned, **Then** the system stores candidate confirmation pending state for the adjusted candidate.
3. **Given** adjusted candidate generation fails, **When** the response is returned, **Then** the failure is structured and the system does not overwrite the original second-level skill.

### Edge Cases

- The executed second-level skill id is missing or the referenced definition is inactive.
- Personal-space save fails contract validation, second-level validation, or persistence.
- The user reply is ambiguous and does not clearly save, end, or adjust.
- Adjustment generation fails because LLM planning, first-level acquisition, assembly, or execution validation is unavailable.
- Streaming `/api/chat` must not bypass post-execution review.
- Existing `chat_only`, `first_level_route`, `second_level_route`, and `clarification_required` flows must continue to work.

## Core Workflow *(mandatory)*

- **Trigger**: User reaches confirmed second-level execution through existing `/api/chat` P2-6B flow.
- **Main path**: Execute through P2-3, summarize output or structured failure, persist post-execution review pending state, then process a later user decision as save, no-save/end, or adjustment. Save uses P2-4 personal space. Adjustment uses P2-5 auto-composition and returns to P2-6B candidate confirmation.
- **Affected modules**: `shared/schemas`, `modules/orchestration/api`, `modules/skill_lifecycle`, `modules/personal_space`, `docs`, `specs`, and tests under `tests/service`, `tests/personal_space`, and `tests/skill_library`.
- **Failure and partial-result behavior**: Save and adjustment failures return structured user-visible errors with metadata. Pending state is cleared only for successful save or explicit end. No path reports mock success for real LLM, network, or save failures.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST enter post-execution review pending state after confirmed second-level execution returns success.
- **FR-002**: System MUST enter post-execution review pending state after confirmed second-level execution returns a structured failure.
- **FR-003**: Post-execution pending state MUST include executed second-level skill id, candidate source, original user input, collected inputs, execution summary, run/source run id, and auto-composed candidate metadata when present.
- **FR-004**: System MUST ask the user whether to save the reusable capability, adjust and retry, or end.
- **FR-005**: System MUST save only after explicit user save intent and MUST call the existing `modules.personal_space` public API.
- **FR-006**: System MUST validate save failures as structured failures and MUST NOT pretend an asset was saved.
- **FR-007**: Saved assets MUST be visible through existing personal-space list/detail behavior.
- **FR-008**: Saved assets MUST remain available to existing P2-6A/P2-6B personal-space candidate search.
- **FR-009**: System MUST clear post-execution pending state without saving when the user explicitly declines or ends.
- **FR-010**: System MUST treat dissatisfaction or adjustment language as an adjustment request and preserve the user adjustment note.
- **FR-011**: System MUST generate adjusted candidates by reusing existing second-level update/assembly capability if available, otherwise existing P2-5 auto-composition with `auto_save=false`.
- **FR-012**: Adjusted candidates MUST NOT overwrite the original second-level skill unless a formal repository update/version mechanism exists.
- **FR-013**: Adjusted candidates MUST re-enter candidate confirmation, input completion, parameter confirmation, and execution before any later save decision.
- **FR-014**: Non-streaming `/api/chat` MUST support post-execution review, save, end, and adjustment states.
- **FR-015**: Streaming `/api/chat` MUST support the same post-execution review, save, end, and adjustment states through SSE events.
- **FR-016**: System MUST update architecture, roadmap, matrix, spec-kit artifacts, and quickstart evidence for P2-6C without marking P2-7, P3, or Market complete.

### Key Entities *(include if feature involves data)*

- **Post-Execution Review Pending State**: Session metadata that holds the executed candidate, inputs, execution summary, and enough source metadata to save or adjust.
- **Save Decision**: User decision to save or not save the reusable second-level skill asset.
- **Adjustment Request**: User-provided dissatisfaction or change note plus original candidate and execution context.
- **Adjusted Candidate**: A new candidate generated from adjustment context that returns to P2-6B confirmation before execution.

### Governance Requirements *(include if applicable)*

- **GR-001**: The system MUST save reusable second-level skill assets only after explicit user confirmation.
- **GR-002**: The system MUST reuse personal-space persistence and must not introduce a duplicate asset system.
- **GR-003**: The system MUST record true real-validation blockers for LLM, network, proxy, or credential failures and must not mock them as success.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Automated tests demonstrate that successful and structured failed executions enter post-execution review pending state.
- **SC-002**: Automated tests demonstrate save success, save failure, no-save/end, and adjustment candidate generation paths.
- **SC-003**: Automated tests demonstrate streaming and non-streaming `/api/chat` parity for post-execution review.
- **SC-004**: Required P2-1 through P2-6B regression suites pass after implementation.
- **SC-005**: Real validation records non-streaming `/api/chat`, streaming `/api/chat`, adjustment path, personal-space list/detail, and later personal-space routing hit, or records exact real LLM/network/credential blockers after escalated retry.

## Assumptions

- `default_user` remains the user identity until a later identity slice exists.
- The current P2-6B branch and implementation are the baseline.
- Existing personal-space save validation is the authoritative reusable/active skill check.
- P2-5 auto-composition is the minimum adjustment mechanism unless a formal second-level revision mechanism is discovered during implementation.
- P2-7 triggers, P3 memory/recommendation/learning, and P4 Market/identity remain out of scope.
