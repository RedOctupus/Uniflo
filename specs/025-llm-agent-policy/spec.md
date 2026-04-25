# Feature Specification: P2-11 LLM-Agent Dialog + Tool Argument Policy

**Feature Branch**: `025-llm-agent-policy`  
**Created**: 2026-04-26  
**Status**: Draft  
**Input**: User description: "P2-11 LLM-Agent Dialog + Tool Argument Policy"

## Product Fit & Scope *(mandatory)*

**Uniflo Goal Alignment**: This feature makes the P2 natural-language mainline reliable without asking users to speak internal formats. It moves dialog intent, parameter extraction, tool argument generation, Skill input mapping, and provider config mapping into a unified LLM-agent policy that is auditable, schema-validated, confidence-gated, and safely degradable.

**In Scope**:

- Unified policy for pending-state dialog intent across confirmation, rejection, modification, save, end-without-save, adjustment, missing-input, remote/dependency confirmation, trigger creation/control, and clarification continuation.
- Unified policy for tool argument generation and normalization across `/api/chat`, first-level routing, second-level routing, P2-2 acquisition verification inputs, P2-5 auto-compose generated inputs, P2-7 trigger inputs, `data_ingest_fetch`, and remote command Skill CLI placeholders.
- Skill input mapping from natural-language user replies to manifest, input schema, second-level definition, and tool schema requirements.
- Provider config mapping for data-ingest, weather, local-life, travel, and command-backed providers, with provider contracts and failure honesty preserved.
- Evidence metadata that records policy source, model/provider, confidence, normalized inputs, field sources, schema errors, fallback reasons, safety blocks, and mutation risk.
- Automated tests, real `.env` API/LLM/provider validation, cleanup, quickstart, validation report, roadmap status updates, and follow-up status updates.

**Out of Scope**:

- P2-12 second-level step-to-step dataflow execution.
- P2-13 formal first-level renderer Skill.
- P3 memory, recommendation, learning, long-running autonomous planning, or cross-session personalization.
- P4 login, identity, permission, Market publishing, Market installation governance, reviews, ratings, or remote distribution governance.
- Full provider rewrite or new provider ecosystem.
- Removing all deterministic rules; rules remain as guardrails, validation, fallback, compatibility, and audit evidence.
- Hardcoded fixed phrases, fixed cities, fixed providers, fixed Skill ids, or fixed prompts to satisfy validation.

**External References** *(required if inspired by another project)*:

- Spec Kit workflow -> Borrow -> Use repository governance and task sequencing only; policy behavior remains Uniflo-specific.
- JSON-schema tool calling patterns -> Adapt -> Treat LLM output as untrusted structured proposals that must pass schema, confidence, allowed-action, provider-contract, and safety validation before any mutation.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Safe Dialog Policy For Pending States (Priority: P1)

A user replies naturally to a pending interaction. The system interprets the reply using the current pending state, decides whether the requested action is allowed, and never advances a mutation from an ambiguous answer.

**Why this priority**: Confirmation, dependency installation, remote installation, execution, save, and trigger control are high-risk gates. P2 cannot be considered reliable if ambiguity can bypass them.

**Independent Test**: Create pending candidate, parameter, remote, dependency, post-execution review, and trigger states; send natural-language confirmations, rejections, modifications, questions, and ambiguous replies; verify only state-appropriate explicit decisions advance.

**Acceptance Scenarios**:

1. **Given** a remote or dependency confirmation pending state, **When** the user asks a question or gives an ambiguous reply, **Then** no install, dependency action, verification, or execution starts and the response preserves pending state with policy evidence.
2. **Given** a parameter confirmation pending state, **When** the user replies with a natural-language modification, **Then** the system updates or asks for changed inputs instead of treating the reply as execution confirmation.
3. **Given** a post-execution review pending state, **When** the user naturally asks to save, adjust, or finish without saving, **Then** the system performs only the allowed action for that state and records decision evidence.

---

### User Story 2 - LLM-Agent Tool Arguments And Skill Inputs (Priority: P1)

A user describes what they need in Chinese, English, or mixed language. The system maps the request to executable Skill inputs and tool arguments without requiring `query:`, internal parameter names, or fixed confirmation phrases.

**Why this priority**: The main product promise is natural-language intent-to-result. Scattered provider-specific rules and required internal phrases break that promise.

**Independent Test**: Route natural-language first-level and second-level requests with dates, places, people, targets, search terms, and trigger times; verify mapped inputs match schemas, field sources are recorded, and uncertain fields are requested rather than guessed.

**Acceptance Scenarios**:

1. **Given** a weather or local-life request without `query:`, **When** the policy maps inputs, **Then** `query`, location/date constraints, provider-facing config, and field sources are normalized without using fixed city/provider main-path rules.
2. **Given** a second-level Skill candidate with required inputs, **When** the user supplies missing information in ordinary language, **Then** the policy maps values to the Skill input contract and asks for any unresolved required fields.
3. **Given** a trigger creation or control request, **When** the policy extracts schedule/action/target inputs, **Then** the system still requires explicit confirmation before creating, pausing, resuming, disabling, or deleting a trigger.

---

### User Story 3 - Guarded Provider And Command Mapping (Priority: P1)

Tool/provider calls receive validated arguments and fail honestly when LLM output, provider output, or command-backed Skill output is unsafe, invalid, empty, placeholder, mock/demo, or semantically mismatched.

**Why this priority**: LLM mapping must not turn invalid arguments or provider failures into successful execution.

**Independent Test**: Force invalid JSON, low confidence, schema mismatch, provider contract mismatch, empty output, wrong location, mock/demo output, placeholder output, command-not-found, and unresolved CLI placeholders; verify structured failure or clarification.

**Acceptance Scenarios**:

1. **Given** an LLM-agent mapping response is invalid JSON, low confidence, or schema-incompatible, **When** the policy validates it, **Then** the caller receives fallback evidence and either deterministic guardrail output, structured failure, or a clarification request.
2. **Given** a provider returns empty, wrong-location, mock/demo, placeholder, help/usage, command-not-found, or provider-error output, **When** execution finishes, **Then** no success status is returned.
3. **Given** a remote command Skill includes placeholders, **When** the policy can map them from confirmed user inputs, **Then** placeholders are substituted with bounded evidence; otherwise verification fails with unresolved-placeholder evidence.

---

### User Story 4 - Mainline Regression And Evidence Closeout (Priority: P2)

Existing P2-1 through P2-10 behavior continues to work while P2-11 reports which decisions came from the LLM-agent policy and which were blocked or degraded by guardrails.

**Why this priority**: P2-11 is a governance and usability consolidation slice; it must not break completed Skill creation, acquisition, auto-compose, personal-space, trigger, reliability, or remote dependency flows.

**Independent Test**: Run the required regression suite and real validation through chat-only, first-level route, second-level/P2-5 fallback, candidate confirmation, parameter completion, execution, save/adjust, trigger intent, remote/dependency gates, and cleanup.

**Acceptance Scenarios**:

1. **Given** P2-1 through P2-10 regression flows, **When** automated tests run, **Then** existing behavior remains compatible and policy evidence is available for migrated paths.
2. **Given** real `.env`, real LLM, and real API are available, **When** real validation runs through natural-language scenarios, **Then** the report identifies LLM-agent decisions, guardrail blocks, fallback reasons, provider/source evidence, and cleanup outcome.

### Edge Cases

- LLM returns syntactically valid JSON with an action not allowed by the current pending state.
- LLM returns high-confidence mapped inputs that violate the Skill input schema or provider contract.
- User reply contains multiple intents, such as "not that one, use the other and save it if it works".
- User asks a question in a confirmation state instead of confirming or rejecting.
- User supplies partial inputs with mixed Chinese/English locations, dates, travelers, or search terms.
- Provider output succeeds at process level but contains no useful records, wrong location, placeholder text, help/usage text, mock/demo data, or command-not-found text.
- LLM is unavailable, times out, or returns low confidence.
- Existing deterministic test fakes are used for automated tests but must not be treated as real validation success.

## Core Workflow *(mandatory)*

- **Trigger**: User sends `/api/chat`, continues a pending interaction, invokes first-level acquisition, runs P2-5 auto-compose, creates or controls a trigger, calls `data_ingest_fetch`, or verifies a command-backed remote Skill.
- **Main path**:
  1. Build a policy context from user text, pending state, allowed actions, current candidate or Skill manifest, input schema, provider/tool schema, and existing confirmed inputs.
  2. Ask the LLM-agent for a structured decision or mapping proposal when available.
  3. Validate the proposal against JSON schema, confidence thresholds, allowed actions, mutation risk, required inputs, Skill/tool/provider contracts, and safety boundaries.
  4. Apply the validated decision only if it is state-appropriate and safe; otherwise return clarification, structured failure, or deterministic fallback with evidence.
  5. Store bounded evidence in chat metadata, execution metadata, acquisition evidence, trigger evidence, validation reports, or audit-facing metadata.
  6. Keep user-facing responses concise while preserving detailed evidence in metadata/report artifacts.
- **Affected modules**: `modules/orchestration/api`, `modules/orchestration/skill_runtime`, `modules/skill_lifecycle`, `modules/data_ingest`, `modules/task_triggers`, `shared/schemas`, `tests`, `docs/feature_requirements`, `docs/architecture/followups`, and `specs/025-llm-agent-policy`.
- **Failure and partial-result behavior**: LLM failures, schema errors, low confidence, disallowed actions, missing inputs, provider/tool contract violations, mock/demo outputs, placeholder outputs, and command failures return structured failure, waiting-input, or guarded fallback. They must not be converted into mutation success.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST centralize P2 mainline dialog intent decisions in a policy contract that includes decision, confidence, allowed action, reason, missing inputs, next mutation, and risk.
- **FR-002**: System MUST restrict every dialog decision by current pending state and MUST NOT treat non-rejection as confirmation.
- **FR-003**: System MUST classify confirm, reject, modify, save, end-without-save, adjustment request, input completion, parameter confirmation, remote confirmation, dependency confirmation, trigger create, trigger control, and clarification continuation intents.
- **FR-004**: System MUST treat ambiguous replies, questions, low confidence, invalid JSON, schema mismatch, and disallowed actions as non-advancing decisions for mutation gates.
- **FR-005**: System MUST centralize tool argument and input mapping in a policy contract that includes normalized inputs, field sources, schema errors, fallback reason, and safety blocks.
- **FR-006**: System MUST map natural-language inputs to Skill input contracts without requiring users to know parameter names or use `query:` formatting.
- **FR-007**: System MUST support Chinese, English, and mixed-language extraction for dates, locations, people, targets, search terms, trigger times, save/adjust intent, and provider-facing constraints.
- **FR-008**: System MUST ask for unresolved required inputs instead of guessing and executing.
- **FR-009**: System MUST apply policy mapping to `/api/chat` first-level route and second-level route parameter collection/confirmation.
- **FR-010**: System MUST apply policy mapping to P2-2 acquisition verification inputs and P2-5 auto-compose generated inputs.
- **FR-011**: System MUST apply policy mapping to P2-7 trigger inherited/default inputs and trigger create/control intents while preserving explicit confirmation.
- **FR-012**: System MUST apply policy mapping to `data_ingest_fetch` business/provider mode arguments and provider-facing config.
- **FR-013**: System MUST apply policy mapping to remote command Skill CLI placeholders and fail verification when required placeholders cannot be mapped.
- **FR-014**: System MUST preserve deterministic guardrails for schema validation, allowed-action enforcement, safety boundaries, provider/tool failure classification, compatibility, test control, and bounded fallback.
- **FR-015**: System MUST record policy source, model/provider, confidence, normalized inputs, field sources, schema errors, fallback reason, safety blocks, and mutation risk in metadata or validation evidence.
- **FR-016**: System MUST return structured failure or clarification when LLM output is unavailable, times out, low confidence, invalid JSON, schema-invalid, or provider-contract-invalid.
- **FR-017**: System MUST reject empty, wrong-location, mock/demo, placeholder, help/usage, command-not-found, no-result, or provider-error outputs as success.
- **FR-018**: System MUST preserve P2-10 remote and dependency confirmation semantics, including ambiguous replies not advancing install or dependency actions.
- **FR-019**: Existing P2-1 through P2-10 flows MUST remain compatible.

### Key Entities *(include if feature involves data)*

- **Policy Context**: Current user text, pending state, allowed actions, candidate or Skill schema, tool/provider schema, known inputs, and risk boundary used to request a policy decision.
- **Dialog Policy Decision**: Structured intent result with decision, allowed action, confidence, reason, missing inputs, next mutation, risk, source, and fallback evidence.
- **Tool Argument Policy Decision**: Structured mapping result with normalized inputs, field sources, schema errors, provider config, safety blocks, confidence, and fallback evidence.
- **Policy Evidence**: Bounded metadata and report fields proving whether the LLM-agent, deterministic guardrail, schema validator, or provider/tool checker made or blocked a decision.
- **Safety Block**: A structured non-advancing reason such as ambiguous reply, disallowed action, missing input, schema mismatch, provider contract violation, unresolved placeholder, or unsafe mutation.

### Governance Requirements *(include if applicable)*

- **GR-001**: LLM output remains untrusted until schema, confidence, allowed-action, provider/tool contract, and safety validation pass.
- **GR-002**: Mutating actions must be explainable from pending state, allowed action, policy evidence, and user-visible confirmation.
- **GR-003**: Validation reports must distinguish real LLM-agent decisions from deterministic fake LLM tests and guardrail fallback.
- **GR-004**: `.env`, secrets, logs, runtime artifacts, validation-created temporary Skills, personal assets, triggers, and mock Skills must not be committed.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Required automated tests for dialog policy, tool argument policy, data-ingest mapping, trigger policy, remote/dependency safety, provider output honesty, and P2-1 through P2-10 regressions pass.
- **SC-002**: Real validation completes through chat-only, first-level route, second-level/P2-5 fallback, candidate confirmation, input completion, parameter confirmation, execution, save/adjust, trigger intent, and one non-hardcoded LLM-agent mapping scenario.
- **SC-003**: Zero mutation-gate scenarios advance from ambiguous replies in automated and real validation.
- **SC-004**: Natural-language mapping succeeds without `query:`, fixed phrases, fixed cities, fixed provider cases, or fixed Skill ids in mainline validation.
- **SC-005**: Invalid LLM output and unsafe provider/tool output are reported as structured failure, waiting input, or guarded fallback, never as successful execution.
- **SC-006**: Validation report records policy source, model/provider, confidence, field sources, schema errors, fallback reason, safety blocks, provider/source evidence, cleanup, and remaining follow-ups.

## Assumptions

- Existing dirty `docs/feature_requirements` changes are P2-11 priority/order corrections and must be preserved.
- The preferred branch and spec short name is `llm-agent-policy`.
- Deterministic fake LLM is acceptable only for automated tests and must be clearly labeled as fake.
- Real validation may require elevated network access for the local API, LLM, SkillsMP, weather, or provider calls; sandbox blockers must be documented rather than replaced with mock success.
- Existing rules can stay when they are explicitly guardrails or compatibility fallback and no longer represent the main understanding path.
