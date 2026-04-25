# Feature Specification: P2-6D Natural-Language Provider And Renderer Closeout

**Feature Branch**: `019-p2-6d-natural-provider-renderer`  
**Created**: 2026-04-25  
**Status**: Draft  
**Input**: User description: "P2-6D：自然语言参数抽取、Dialog Intent、真实 Provider 与结果渲染收尾"

## Product Fit & Scope *(mandatory)*

**Uniflo Goal Alignment**: This feature makes the P2 natural-language main interaction usable without technical prompt syntax. It preserves the governed skill execution chain, explicit high-risk confirmations, provider provenance, and personal-space reuse while replacing mock-success behavior with real-provider or structured-failure outcomes.

**In Scope**:

- Natural-language parameter extraction for second-level skill required inputs without requiring `query:` syntax.
- State-aware dialog intent decisions for candidate confirmation, execution confirmation, save, end without save, adjustment, missing input, and ambiguous questions.
- Real-provider-first weather acquisition policy and visible mock/demo governance.
- Candidate presentation that exposes source, provider, required inputs, expected output, and risks.
- User-facing execution result rendering for chat responses, including weather summaries and source/limitation notes.
- Automated and real `/api/chat` validation for non-streaming and streaming main interactions.

**Out of Scope**:

- P2-7 scheduled or conditional triggers.
- P3 memory, recommendation, self-learning, or parameter prefill from memory.
- Market, Store, user login, identity, or permission systems.
- Remote second-level skill search, complex diff/version/rollback UI, or complete first-level renderer skill productization.
- Treating mock/demo data as a successful real-provider validation.

**External References** *(required if inspired by another project)*:

- None. This is an OpenUniflo continuation based on existing P2-1 through P2-6C behavior and documented follow-up risks.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Natural Weather Task Execution (Priority: P1)

A user asks in ordinary Chinese for Shanghai weather and mentions future reuse. The system chooses or creates a real-provider-backed capability, explains the candidate, extracts the weather query without technical syntax, executes only after explicit confirmation, and returns a readable weather answer with source information.

**Why this priority**: It is the primary user-visible gap in P2-6C: the main chain works but still requires technical parameter syntax and raw JSON interpretation.

**Independent Test**: Drive `/api/chat` with `帮我查上海明天的天气，并且以后可以复用这个能力`, confirm the recommended candidate, confirm execution, and verify the collected query, execution result, rendered answer, and post-execution review state.

**Acceptance Scenarios**:

1. **Given** no pending state, **When** the user asks for Shanghai tomorrow weather without `query:`, **Then** the system routes to a candidate and presents provider/source/risk/input/output information.
2. **Given** candidate confirmation is pending, **When** the user says `就用你推荐的那个吧`, **Then** the system treats it as candidate confirmation and does not append the confirmation text to `query`.
3. **Given** parameter confirmation is pending, **When** the user says `没问题，开始吧`, **Then** the system treats it as execution confirmation and executes with `query=上海明天天气`.
4. **Given** execution completes, **When** a weather result is available, **Then** the response includes a concise natural-language summary, data source, limitations, and artifact references rather than only raw JSON.

---

### User Story 2 - Safe Dialog Intent Handling (Priority: P1)

A user replies naturally during candidate confirmation, execution confirmation, remote/dependency confirmation, post-execution save/end, or adjustment. The system interprets replies in the current pending-state context and defaults safely for ambiguous or high-risk actions.

**Why this priority**: P2-6B/P2-6C use hardcoded phrase checks today, which is brittle and can trigger unsafe or incorrect transitions.

**Independent Test**: Unit-test intent decisions for each pending state and run service tests proving ambiguous remote/dependency replies do not install or execute.

**Acceptance Scenarios**:

1. **Given** candidate confirmation is pending, **When** the user says `就用你推荐的那个吧`, **Then** the intent is `confirm_candidate`.
2. **Given** parameter confirmation is pending, **When** the user says `没问题，开始吧`, **Then** the intent is `confirm_execution`.
3. **Given** post-execution review is pending, **When** the user says `这个不错，帮我存下来`, **Then** the intent is `save`.
4. **Given** post-execution review is pending, **When** the user says `不用存了，这次看看就行`, **Then** the intent is `end_without_save`.
5. **Given** remote or dependency confirmation is pending, **When** the user asks a question or gives an ambiguous reply, **Then** the pending state remains and no install occurs.

---

### User Story 3 - Real Provider And Mock Governance (Priority: P2)

A weather skill acquisition or fallback path prefers a real Open-Meteo provider. Mock/demo skills are visibly flagged and deprioritized, and real validation never reports a mock result as real provider success.

**Why this priority**: The existing acquisition fallback still defaults to mock, which undermines real validation and user trust.

**Independent Test**: Run acquisition tests for weather fallback, provider unavailable behavior, and mock/demo candidate ranking/metadata.

**Acceptance Scenarios**:

1. **Given** weather forecast fallback creation is allowed, **When** no local or remote skill is usable, **Then** the default creation request uses a real weather adapter or returns structured failure.
2. **Given** only mock/demo candidates exist, **When** candidates are shown, **Then** they are visibly labeled and ranked below real or unknown non-demo candidates unless the user explicitly allows mock/demo.
3. **Given** a provider fails, **When** the system reports the outcome, **Then** it does not silently downgrade to mock and claim success.

---

### User Story 4 - Save And Adjustment After Rendered Results (Priority: P3)

After a rendered execution result, a user can naturally save the capability or request an adjustment, and the system keeps the P2-6C loop intact with readable output on re-execution.

**Why this priority**: P2-6C is already complete; P2-6D must avoid regressing save/adjustment while improving intent and rendering.

**Independent Test**: Drive post-execution review through save, end, and adjustment paths in non-streaming and streaming chat tests.

**Acceptance Scenarios**:

1. **Given** post-execution review is pending, **When** the user asks to save naturally, **Then** a personal-space asset is saved and can be listed and inspected.
2. **Given** post-execution review is pending, **When** the user requests clothing advice adjustment, **Then** the system creates an adjusted candidate, asks for confirmation, executes after confirmation, and renders a user-readable result.

### Edge Cases

- LLM intent, parameter extraction, or rendering output is invalid, low-confidence, or unavailable.
- The current reply contains only confirmation text and no business parameter.
- Required inputs remain missing after extraction.
- Remote/dependency confirmation receives a question or ambiguous reply.
- Weather provider network, credentials, proxy, or API request fails.
- Candidate provider metadata is missing or indicates mock/demo data.
- Second-level execution fails with structured failure but still needs a clear review response.

## Core Workflow *(mandatory)*

- **Trigger**: User sends a natural-language message to `/api/chat`, either non-streaming or streaming.
- **Main path**:
  1. Existing pending state is checked before new route classification.
  2. State-aware dialog intent classification interprets the reply and either advances, keeps pending, or cancels.
  3. For second-level candidates, natural-language parameter extraction merges original input, current reply, candidate inputs, capability summary, and collected inputs.
  4. Candidate and parameter confirmations use explicit high-confidence intent before execution.
  5. First-level weather fallback uses a real provider policy; mock/demo is allowed only when explicitly requested for development/debugging.
  6. Candidate presentation includes source, provider, required input, expected output, and risk/limitation metadata.
  7. Second-level execution result is rendered into a concise user-facing answer plus source, limitations, and artifacts.
  8. Post-execution review continues to save, end, or adjustment using explicit intent.
- **Affected modules**: `shared/schemas`, `modules/orchestration/api`, `modules/skill_lifecycle`, `modules/data_ingest`, `modules/personal_space`, `tests`, `docs`, and `specs`.
- **Failure and partial-result behavior**: LLM failures fall back to deterministic behavior; missing parameters trigger natural-language follow-up; real provider failures remain structured failures; remote/dependency/action ambiguity keeps pending state; raw execution evidence remains in metadata and artifacts.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST extract required second-level skill inputs from ordinary natural-language requests without requiring `key: value` syntax.
- **FR-002**: System MUST prevent confirmation-only replies from being appended to extracted business parameters.
- **FR-003**: System MUST classify dialog intent using current pending state and schema-validated decisions for candidate confirmation, execution confirmation, rejection/cancel, save, end without save, adjustment, ambiguous question, and missing-input replies.
- **FR-004**: System MUST fall back deterministically when LLM intent, parameter extraction, or rendering is unavailable or invalid.
- **FR-005**: System MUST require explicit safe intent before remote install, dependency install, execution, save, or adjusted execution.
- **FR-006**: System MUST prefer real weather providers for weather forecast fallback and MUST NOT silently create or execute mock weather skills as real validation success.
- **FR-007**: System MUST label mock/demo candidates and deprioritize them unless the user explicitly allows mock/demo.
- **FR-008**: System MUST present candidates with name, match reason, source, provider/data source, required inputs, expected output, and risks/limitations.
- **FR-009**: System MUST render execution results into user-facing answers that include data source, limitations, and artifact/report references.
- **FR-010**: System MUST keep P2-6B candidate/input/parameter/execution and P2-6C save/end/adjustment flows compatible for non-streaming and streaming chat.
- **FR-011**: System MUST record validation evidence for automated tests and real `/api/chat` scenarios, including any real LLM/network/provider blocker.

### Key Entities *(include if feature involves data)*

- **Dialog Intent Decision**: A state-aware decision describing the user reply intent, confidence, source, reason, and whether it is safe to advance.
- **Parameter Extraction Decision**: Extracted input values, missing inputs, confidence, extraction source, and fallback reason.
- **Candidate Presentation Summary**: User-visible candidate provenance, provider, risks, inputs, expected output, and display metadata.
- **Rendered Execution Result**: User-facing answer, data source summary, limitations, artifact references, and renderer source.
- **Provider Policy Metadata**: Whether a candidate or created skill uses a real provider, remote source, personal asset, local factory, or mock/demo data.

### Governance Requirements *(include if applicable)*

- **GR-001**: Real validation MUST NOT count mock/demo execution as real provider success.
- **GR-002**: Provider/source/risk metadata MUST be visible in response metadata and user-facing candidate or result text.
- **GR-003**: High-risk operations MUST remain pending until explicit intent is detected in the correct state.
- **GR-004**: Execution evidence and artifact references MUST remain available for audit even when rendered summaries are user-facing.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The primary non-streaming weather scenario completes through candidate confirmation, parameter extraction, execution, rendered result, and save without requiring `query:` syntax.
- **SC-002**: The primary streaming weather scenario reaches post-execution review or save using the same natural-language confirmations as non-streaming.
- **SC-003**: Automated tests prove confirmation phrases do not enter extracted `query` values.
- **SC-004**: Automated tests prove ambiguous remote/dependency replies never install dependencies or remote skills.
- **SC-005**: Automated tests prove weather fallback does not default to mock and provider failure does not become mock success.
- **SC-006**: Candidate responses and metadata include provider/source/risk/input/output details in all second-level candidate paths.
- **SC-007**: Execution responses contain a concise user-facing renderer output and are not solely long JSON.
- **SC-008**: Required P2-1 through P2-6C regression commands pass or have explicitly documented environment blockers.

## Assumptions

- Existing P2-1 through P2-6C contracts remain valid and are not redesigned.
- Real weather validation uses the existing Open-Meteo connector when network access is available.
- LLM-backed classifier/extractor/renderer is optional at runtime, but schema validation and deterministic fallback are mandatory.
- The first implementation may use an orchestration-level renderer helper; a formal first-level renderer skill remains a documented follow-up.
- Development-only mock usage requires an explicit request or configuration and cannot be used to satisfy real validation.
