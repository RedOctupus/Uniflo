# Feature Specification: P2-8 Complex Mainline Closeout

**Feature Branch**: `022-p2-complex-mainline-closeout`  
**Created**: 2026-04-25  
**Status**: Draft  
**Input**: User description: "P2-8 Complex Mainline Closeout: close the P2 natural-language mainline gaps for complex reusable multi-skill tasks without entering P3 or Market."

## Product Fit & Scope *(mandatory)*

**Uniflo Goal Alignment**: This feature closes the current P2 mainline for real complex reusable tasks. A user can describe a trip-planning need in ordinary language, and Uniflo must determine when the task needs a reusable second-level skill, evaluate whether existing candidates cover all required capability areas, acquire or compose missing first-level capabilities through governed P2 paths, execute only after confirmation, offer personal-space save, and preserve the P2-7 trigger flow. The feature strengthens real-provider evidence, mock policy, and provenance while staying within explicit P2 sequential skill execution.

**In Scope**:

- Coverage-aware local second-level candidate evaluation for complex reusable tasks.
- Continuation from rejected insufficient candidates into P2-5 auto-compose fallback.
- Multi-first-level auto-compose for complex P2 tasks using explicit sequential refs.
- First-level need normalization and local runnable capability matching for travel, local life, weather, and route-planning expressions.
- Resumable remote/dependency confirmation inside auto-compose acquisition.
- Semantic remote usability verification that rejects unrelated fixed outputs, command help, placeholders, and mock/demo success.
- Provider/source/mock metadata correction in candidates, execution evidence, and chat metadata.
- Generic city/location propagation for data-source skills such as the default Meituan travel skill.
- P2-7 trigger regression for saved complex second-level assets.
- Documentation, spec-kit artifacts, automated validation, and real-scenario validation evidence.

**Out of Scope**:

- P3 memory, recommendation, learning, long-term preference routing, or feedback weighting.
- Market, Store, remote second-level skill marketplace search, publishing, login, identity, permissions, or provider ecosystem governance.
- Formal first-level renderer skill.
- Complete LLM dialog policy beyond focused P2 continuation safety.
- Distributed scheduler worker or complex condition engine.
- OpenManus naming cleanup.
- Hardcoding `skills/default/meituan-travel` as the only valid local-life/travel target.

**External References**:

- None. This is a direct OpenUniflo P2 continuation based on completed P2-1 through P2-7 artifacts.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Reject Partial Candidate Coverage (Priority: P1)

A user asks for a complete reusable family trip plan that needs local-life/travel data, weather, and itinerary/route planning. The system must not present a weather-only second-level skill as a sufficient complete solution.

**Why this priority**: This is the primary correctness gap exposed by real complex validation.

**Independent Test**: Route a complex trip request against a local weather-only second-level definition and verify the candidate metadata marks missing capability areas and does not treat the candidate as sufficient.

**Acceptance Scenarios**:

1. **Given** a request requiring local-life/travel data, weather, and itinerary planning, **When** only a weather candidate matches, **Then** the candidate is marked coverage-insufficient with missing local-life/travel and itinerary areas.
2. **Given** a coverage-insufficient candidate is shown, **When** the user rejects it because it only covers weather, **Then** the same chat session enters auto-compose fallback and waits for a new candidate confirmation.

---

### User Story 2 - Compose Explicit Multi-Skill Candidate (Priority: P1)

A user describes the representative Shanghai family trip need without technical terms. The system uses P2-5 to compose a second-level skill from multiple first-level needs when no existing local second-level candidate fully covers the request.

**Why this priority**: P2 complex reusable tasks need 2-3 explicit first-level skills, but must not become P3 dynamic orchestration.

**Independent Test**: Drive chat fallback with the representative request and verify `max_first_level_skills >= 2`, a sequential second-level definition, and candidate confirmation before execution.

**Acceptance Scenarios**:

1. **Given** the request mentions hotel, meals, attractions, weather, and daily routes, **When** auto-compose runs, **Then** it may request up to three explicit first-level skills.
2. **Given** auto-compose succeeds, **When** the candidate is returned, **Then** the system requires user confirmation before execution.
3. **Given** no valid route-planning remote capability is available, **When** composition cannot satisfy that need, **Then** the system returns a structured failure rather than pretending a complete plan succeeded.

---

### User Story 3 - Local-First First-Level Capability Matching (Priority: P1)

The system normalizes first-level needs such as hotel, restaurants, attractions, tickets, local life, travel recommendation, and route arrangement, then chooses the best runnable local first-level skill by manifest capabilities and metadata.

**Why this priority**: Current local matching can miss the repository's best local-life/travel capability or over-constrain on platform/category.

**Independent Test**: Provide a fixture local runnable skill with travel/local-life capabilities and verify it ranks above less relevant skills without asserting a hardcoded skill id.

**Acceptance Scenarios**:

1. **Given** a first-level need says "上海酒店、吃饭、景点和门票推荐", **When** acquisition runs, **Then** local runnable matching can select a skill whose manifest declares local-life/travel resources.
2. **Given** future local skills are more precise for hotels, restaurants, tickets, or routes, **When** they declare better matching capabilities, **Then** ranking can select them over the default travel capability.

---

### User Story 4 - Resume Remote Confirmation During Auto-Compose (Priority: P2)

Auto-compose may reach a first-level need that requires remote installation or dependency confirmation. The system must pause with user-visible risk metadata, then continue the remaining composition after confirmation.

**Why this priority**: P2-5 acquisition already has remote confirmation, but the chat auto-compose mainline must resume rather than terminate.

**Independent Test**: Inject a remote confirmation pending result for the Nth first-level need, confirm it in chat, and verify remaining needs, assembly, validation, and candidate confirmation continue.

**Acceptance Scenarios**:

1. **Given** a remote candidate is required, **When** acquisition returns pending confirmation, **Then** `/api/chat` stores an auto-compose pending state with plan and completed acquisitions.
2. **Given** the user confirms, **When** the remote skill passes usability verification, **Then** composition continues with remaining needs and still returns a candidate confirmation gate.
3. **Given** the user rejects or the remote candidate fails semantic verification, **When** fallback alternatives are exhausted, **Then** the result is structured failure with no fake success.

---

### User Story 5 - Preserve Save And Trigger Closeout (Priority: P2)

After successful execution, the user can save the complex second-level skill and create a daily 08:00 trigger through the existing P2-7 confirmation flow.

**Why this priority**: P2-8 must close the mainline without regressing P2-6C save or P2-7 triggers.

**Independent Test**: Save a validated complex second-level candidate to personal space, request "每天早上 8 点更新", confirm trigger creation, and manual fire it through personal-space/P2-3.

**Acceptance Scenarios**:

1. **Given** execution succeeds with real or honestly bounded provider evidence, **When** the user asks to save naturally, **Then** the asset is saved through personal space.
2. **Given** the saved asset exists, **When** the user asks for daily 08:00 updates, **Then** `/api/chat` enters trigger confirmation and creates the trigger only after confirmation.
3. **Given** a provider fails later, **When** the trigger fires, **Then** the trigger records structured failure rather than success.

### Edge Cases

- Existing candidates cover only one capability area in a multi-area request.
- User rejection means "candidate insufficient" rather than plain cancellation.
- Remote command skill outputs only help text, placeholders, fixed examples, or unrelated location results.
- A DataResult-looking remote output does not contain requested location or key terms.
- Data-source adapter config has a default city that conflicts with the user query.
- Mock/demo skills are present in local or generated artifacts.
- Trigger creation happens after save in the same session and must not bypass confirmation.

## Core Workflow *(mandatory)*

- **Trigger**: User sends a natural-language complex reusable need through `/api/chat`, for example a Shanghai two-day family trip request with weather, meals, hotels, attractions, and route planning.
- **Main path**:
  1. Route the prompt and identify complex reusable second-level intent.
  2. Normalize required capability areas and search personal-space/local second-level candidates.
  3. Present only coverage-qualified candidates as sufficient; show covered/missing areas for partial candidates.
  4. If the user rejects a partial candidate as insufficient, continue to P2-5 fallback in the same session.
  5. Auto-compose up to three explicit sequential first-level needs, preferring local runnable capability matches.
  6. If remote/dependency confirmation is needed, pause with candidate/risk metadata and resume composition after confirmation.
  7. Assemble and validate the second-level definition through the P2-3 execution path.
  8. Return candidate confirmation, collect inputs, confirm parameters, execute, render the result, and ask whether to save.
  9. Save through personal space after natural-language save confirmation.
  10. Preserve P2-7 trigger clarification/confirmation and manual fire for the saved asset.
- **Affected modules**: `shared/schemas`, `modules/skill_lifecycle`, `modules/orchestration/api`, `modules/personal_space`, `modules/task_triggers`, `modules/data_ingest`, `docs`, `specs`, and tests.
- **Failure and partial-result behavior**: Remote or provider failures remain structured. Mock/demo execution cannot satisfy real validation. Partial coverage is explicit and recoverable. Unavailable route-planning capability is reported honestly. Confirmation gates remain required before remote install, execution, save, and trigger mutation.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST derive required capability areas for complex reusable natural-language tasks.
- **FR-002**: System MUST score second-level candidates by covered and missing capability areas in addition to metadata term overlap.
- **FR-003**: System MUST NOT treat a single-area candidate as sufficient for a multi-area complex request.
- **FR-004**: Candidate metadata MUST expose required, covered, missing, and sufficiency fields for capability coverage.
- **FR-005**: Candidate presentation MUST explain which areas are covered and missing.
- **FR-006**: User rejection that indicates insufficiency MUST continue to P2-5 auto-compose fallback in the same chat session.
- **FR-007**: Plain candidate cancellation MUST remain a cancellation and MUST NOT execute or auto-compose unless the user asks to continue.
- **FR-008**: Complex P2 auto-compose from chat MUST allow at least two and no more than three first-level skills by default.
- **FR-009**: Auto-composed complex second-level definitions MUST use explicit sequential first-level refs and MUST NOT enable dynamic orchestration.
- **FR-010**: First-level need normalization MUST include hotel, lodging, dining, restaurants, attractions, tickets, local life, travel recommendation, route, and itinerary expressions.
- **FR-011**: Local first-level matching MUST use manifest capabilities, platform, category, domain/resource metadata, description, tags, and runnable status.
- **FR-012**: Current local matching SHOULD rank the repository default local-life/travel skill highly for the representative trip request without hardcoding that id.
- **FR-013**: Auto-compose MUST preserve completed acquisition results and pending acquisition context when remote or dependency confirmation interrupts the flow.
- **FR-014**: `/api/chat` MUST resume interrupted auto-compose after user confirmation and continue remaining acquisition, assembly, validation, candidate confirmation, and execution.
- **FR-015**: Remote rejection or failed remote usability MUST attempt allowed alternatives or return structured failure without fake success.
- **FR-016**: Remote usability verification MUST reject unrelated fixed outputs, command help, placeholders, examples, and mock/demo output for real validation.
- **FR-017**: Remote usability verification MUST check requested location or key terms when verification inputs include them.
- **FR-018**: DataResult-like output MUST still fail semantic verification when it is unrelated to the query/location/key constraints.
- **FR-019**: Provider/source/mock metadata MUST distinguish remote command skills from mock adapters.
- **FR-020**: Mock/demo candidates MUST be labeled and downgraded or rejected in real validation.
- **FR-021**: Data-source execution MUST propagate city/location/constraints from user input, validation inputs, execution inputs, or constraints before adapter defaults.
- **FR-022**: A Shanghai query MUST NOT execute a local data-source skill with a conflicting Beijing city default.
- **FR-023**: Execution metadata MUST include run id, first-level skill ids, artifact refs, provider/source metadata, and mock status where known.
- **FR-024**: Post-execution save confirmation MUST keep using personal-space APIs.
- **FR-025**: Trigger clarification, confirmation, daily 08:00 creation, and manual fire MUST keep working for saved complex second-level assets.
- **FR-026**: Documentation and quickstart evidence MUST record automated validation, real validation, blockers, cleanup, and remaining follow-ups.
- **FR-027**: Personal-space assets saved after successful complex second-level execution MUST persist confirmed execution inputs as default and last-successful inputs.
- **FR-028**: Trigger creation for a saved personal-space asset MUST inherit the asset default and last-successful inputs unless the user explicitly overrides business inputs in the trigger request.
- **FR-029**: Trigger confirmation MUST display the final `input_values` that will be persisted and used by manual fire or due-trigger execution.
- **FR-030**: Manual fire and due-trigger execution MUST reuse the trigger's persisted `input_values`; missing required inputs MUST produce structured failure rather than silently replacing them with trigger phrasing.
- **FR-031**: Candidate routing MUST use an LLM-assisted structured constraint matcher to compare the current request against candidate definitions, metadata, and saved asset inputs; hardcoded city, tourism, entity, prompt, skill, asset, or session special cases MUST NOT determine candidate sufficiency.
- **FR-032**: Candidates with high-confidence task-object, domain, location, entity, time, resource, or saved-input conflicts MUST be demoted or withheld from direct confirmation and MUST NOT be marked `coverage_sufficient=true`.
- **FR-033**: Candidate confirmation MUST treat natural mismatch feedback such as "这个不对", "我要的是 X 不是 Y", and "继续重新安排" as continuation into re-search or P2-5 fallback rather than repeating confirmation for the mismatched candidate.
- **FR-034**: Natural parameter extraction MUST normalize common date/time ranges, destinations, people/party descriptions, resources, and task objects into compatible execution field aliases without requiring developer-style `key: value` input.
- **FR-035**: Recoverable auto-compose execution validation failures caused by missing user inputs MUST enter input-completion pending state and continue after the user supplies natural-language values.
- **FR-036**: Multi-first-level execution results MUST be aggregated into a user-facing summary that includes the main non-weather business result when present; weather-only rendering MUST NOT hide itinerary, meeting, task, risk, or equivalent complex outputs.

### Key Entities

- **Capability Coverage**: Required, covered, missing, and sufficiency metadata for a candidate relative to a user request.
- **Auto-Compose Continuation**: Pending state that preserves the plan, completed acquisition results, current first-level need, pending remote/dependency request, and original chat context.
- **Provider Evidence**: Metadata showing provider/source type, adapter name if applicable, mock/demo status, report paths, artifact refs, and semantic validation outcome.
- **Constraint Propagation Context**: Query-derived and input-derived location/city/date constraints passed into data-source skill execution.
- **Personal Asset Execution Inputs**: Default and last-successful input values captured from confirmed second-level execution and reused by personal-space triggers.
- **Constraint Match**: LLM-structured metadata that records whether the candidate matches the current request constraints, confidence, matched constraints, mismatched constraints, missing constraints, and the reason for any demotion.

### Governance Requirements

- **GR-001**: Real validation MUST NOT count mock/demo skill execution as success.
- **GR-002**: Remote installation, dependency installation, execution, save, and trigger mutation MUST remain explicit confirmation-gated.
- **GR-003**: The implementation MUST preserve module ownership: skill lifecycle for acquisition/composition/execution definitions, personal space for saved assets, task triggers for scheduled execution, orchestration for chat state/API facade, and data ingest for provider adapters.
- **GR-004**: The feature MUST NOT mark P3, Market, identity, formal renderer skill, or full dialog policy work complete.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Automated routing tests prove a weather-only candidate is coverage-insufficient for the representative complex trip request and reports missing areas.
- **SC-002**: Automated chat tests prove rejection of an insufficient candidate enters auto-compose fallback and waits for confirmation.
- **SC-003**: Automated auto-compose/chat tests prove complex requests allow at least two first-level skills and produce explicit sequential second-level definitions.
- **SC-004**: Automated acquisition tests prove local-life/travel first-level needs match the most suitable local runnable capability by manifest metadata.
- **SC-005**: Automated remote continuation tests prove confirm and reject paths are resumable and honest.
- **SC-006**: Automated usability tests prove Shanghai input with London-only output fails semantic verification.
- **SC-007**: Automated metadata tests prove remote command skills are not labeled as mock providers and mock candidates cannot pass real validation.
- **SC-008**: Automated data-source tests prove Shanghai queries do not execute with Beijing adapter defaults.
- **SC-009**: P2-7 regression tests prove trigger clarification, confirmation, daily 08:00 creation, and manual fire still work.
- **SC-010**: Required regression commands pass or record explicit environment blockers.
- **SC-011**: Real `/api/chat` validation either completes the complex mainline through save and trigger or records the exact external provider/remote capability boundary that prevents completion.
- **SC-012**: Regression tests prove saved complex assets persist `trip_dates`, trigger confirmation inherits it, explicit trigger input overrides work, and manual fire no longer fails because confirmed inputs were dropped.
- **SC-013**: Automated tests prove an LLM-declared candidate constraint mismatch cannot become the first sufficient candidate, while an LLM-declared match can continue to confirmation.
- **SC-014**: Automated tests prove natural mismatch rejection continues to P2-5 fallback and auto-compose missing-input validation enters input completion rather than final failure.
- **SC-015**: Automated tests prove natural date, party, and destination extraction works through compatible field aliases.
- **SC-016**: Automated renderer tests prove a complex multi-first-level result includes the main business result and is not reduced to a weather summary.
- **SC-017**: Real validation covers both the representative travel prompt and one non-travel complex prompt to prove the matcher and continuation behavior are not tourism-specific.

## Assumptions

- The exact branch and spec directory are `022-p2-complex-mainline-closeout`.
- `skills/default/meituan-travel` is the expected best local match under the current repository manifests, but it is not a hardcoded target.
- If no valid remote itinerary or route-planning skill exists, structured honest failure is acceptable and preferable to fake completion.
- Development-only mock usage requires explicit configuration and cannot satisfy real validation.
- Real network or SkillsMP validation may require escalated network permissions.
