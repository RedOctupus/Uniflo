# Feature Specification: P2-6A Natural-language Second-level Routing

**Feature Branch**: `016-natural-language-skill-routing`  
**Created**: 2026-04-25  
**Status**: Draft  
**Input**: User description: "P2-6A natural-language main interaction routing with local second-level skill search, personal-space search, confirmation gate, and P2-5 auto-composition fallback."

## Product Fit & Scope *(mandatory)*

**Uniflo Goal Alignment**: This slice moves the completed P2 skill capabilities into the natural-language main interaction. Users describe a need in ordinary language; Uniflo decides whether no skill, a first-level skill, an existing second-level skill, or a clarification is appropriate. Complex reusable needs search local personal-space and second-level skill definitions before falling back to the completed P2-5 auto-composition flow.

**In Scope**:

- Classify natural-language input as pure chat, first-level route, second-level route, or clarification required.
- Keep pure chat out of skill search and return a structured chat-only result.
- Return a structured first-level route result for simple tasks without creating a second-level skill.
- Search personal-space second-level assets first for the requesting user.
- Search local second-level skill definitions after personal-space assets.
- Score candidates using user-visible metadata and return match reasons, required inputs, capability summary, and input/output summary.
- Stop on a confirmation gate when candidates are found.
- On local miss, skip Market and remote second-level search, then call P2-5 `auto_compose_second_level_skill` as the fallback.
- Expose a public API, runtime tool, main-agent-visible tool registration, prompt guidance, and one real natural-language API/chat entry path.
- Add docs, spec-kit artifacts, automated tests, regressions, import checks, and real validation evidence.

**Out of Scope**:

- Parameter completion, user confirmation handling, or confirmed execution after candidate selection.
- Execution after P2-5 fallback creation.
- Execution result save/adjust behavior.
- Scheduler, timed triggers, or condition triggers.
- Market search, Market install, Market publish, identity, authorization, or remote second-level retrieval.
- Memory routing, memory parameter prefill, recommendation, learning, or ranking personalization.
- Rewriting P2-1/P2-2/P2-3/P2-4/P2-5 services or moving skill lifecycle ownership into `data_ingest`.

**External References**:

- `specs/015-second-level-auto-composition` -> Reuse -> Miss fallback must call the P2-5 public service instead of copying composition logic.
- `specs/013-personal-space-minimum-assetization` -> Reuse -> Personal assets remain owned by `modules.personal_space` and are searched through its public API.
- `specs/010-second-level-skill-minimum-assembly-execution` -> Reuse -> Local second-level definitions are the executable objects searched by P2-6A.
- `docs/feature_requirements/roadmap/core_function_requirements.md` -> Preserve -> P2-6A must precede P2-6B/C and P2-7, and must not introduce Market or memory behavior.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Classify Main Interaction Requests (Priority: P1)

As a user, I want to describe my need without skill terminology, so the system can decide whether to chat, route to a first-level skill, search reusable second-level skills, or ask for clarification.

**Why this priority**: This is the main interaction gate. Without classification, the system either over-creates second-level skills or misses reusable capabilities.

**Independent Test**: Submit representative natural-language inputs for chat, simple first-level work, complex reusable work, and underspecified input. Verify structured route decisions and that pure chat/simple routes do not call second-level search or P2-5.

**Acceptance Scenarios**:

1. **Given** a greeting or conversational question, **When** routing runs, **Then** the result is `chat_only` and no skill search occurs.
2. **Given** a simple weather/search/travel query that one first-level skill can handle, **When** routing runs, **Then** the result is `first_level_route` and no second-level skill is created.
3. **Given** an underspecified request such as "help me handle this", **When** routing runs, **Then** the result is `clarification_required` with bounded clarification prompts.

---

### User Story 2 - Reuse Local Second-level Skills Before Creating (Priority: P1)

As a user with existing reusable skills, I want the system to find local saved or defined second-level skills before creating a new one.

**Why this priority**: P2-6A is primarily about reuse-first behavior. Creating on every complex request would bypass P2-3 and P2-4 value.

**Independent Test**: Save a personal-space asset and keep a local second-level definition, then route natural-language needs that match each. Verify personal-space results are preferred, local definitions are returned when no personal asset matches, and both return pending confirmation gates.

**Acceptance Scenarios**:

1. **Given** a matching active personal-space second-level skill asset, **When** routing runs, **Then** the result includes a `personal_space_asset` candidate with match score, reasons, required inputs, and confirmation state.
2. **Given** no matching personal asset but a matching local second-level definition, **When** routing runs, **Then** the result includes a `local_second_level_definition` candidate with explanation and confirmation state.
3. **Given** duplicate personal and local references to the same second-level skill, **When** routing merges candidates, **Then** the personal-space candidate is preferred.

---

### User Story 3 - Fallback To P2-5 On Local Miss (Priority: P2)

As a user with a complex reusable need that is not local yet, I want the system to automatically create a candidate reusable second-level skill without requiring me to say "create skill".

**Why this priority**: This connects P2-6A to the completed P2-5 automation and removes professional terminology from the user path.

**Independent Test**: Route a complex reusable request with no matching personal/local candidate and inject or use a real P2-5 service. Verify the fallback calls P2-5 and returns an auto-composed candidate awaiting confirmation.

**Acceptance Scenarios**:

1. **Given** no local candidate matches a complex reusable request, **When** routing runs, **Then** it calls P2-5 `auto_compose_second_level_skill` and does not search Market.
2. **Given** P2-5 returns a created second-level skill, **When** routing returns, **Then** the result includes the created skill, plan, steps/inputs/risks or equivalent explanation, expected output, and confirmation gate.
3. **Given** P2-5 returns structured failure, **When** routing returns, **Then** it returns a bounded route failure without claiming success.

---

### User Story 4 - Make The Route Reachable From Main Interaction (Priority: P3)

As a maintainer, I need public API, runtime tool, and prompt guidance so the natural-language entry can call P2-6A instead of relying on a special internal API.

**Why this priority**: The feature is not complete if only a private service can call it.

**Independent Test**: Import the public API and runtime tools, inspect the main agent tool collection, and call the HTTP/chat route with natural-language inputs.

**Acceptance Scenarios**:

1. **Given** runtime tools are loaded, **When** the main agent tool collection is inspected, **Then** the P2-6A routing tool is present alongside existing skill tools.
2. **Given** the chat or API natural-language entry receives a complex task, **When** the route is invoked, **Then** P2-6A returns structured routing output rather than requiring the user to name a skill.

### Edge Cases

- Empty or extremely short input.
- Mixed chat and task input.
- Personal-space asset references a missing or inactive second-level definition.
- Local definition JSON is malformed or inactive.
- Candidate scores tie across personal-space and local definition sources.
- P2-5 fallback returns pending first-level acquisition, failure, save failure, or validation failure.
- Real LLM, API startup, or network validation is blocked by sandbox, credentials, proxy, or provider errors.

## Core Workflow *(mandatory)*

- **Trigger**: A natural-language main interaction or API/runtime caller submits `user_input` and `user_id`.
- **Main path**:
  1. Validate request and classify the input.
  2. Return `chat_only`, `first_level_route`, or `clarification_required` immediately when appropriate.
  3. For second-level needs, list personal-space assets for `user_id` and enrich them by loading their source second-level definitions.
  4. Search local `skills/second_level/*/definition.json`.
  5. Score and merge candidates, preferring personal-space assets for duplicate second-level ids.
  6. If candidates meet threshold, return them with confirmation gate and do not execute.
  7. If no local candidate matches, call P2-5 public API with confirmation-safe fallback settings and return the auto-composed candidate awaiting confirmation.
- **Affected modules**: `shared/schemas`, `modules/skill_lifecycle`, `modules/personal_space` public API, `modules/orchestration/runtime/tools`, `modules/orchestration/api`, `modules/orchestration/prompts`, tests, docs, and spec artifacts.
- **Failure and partial-result behavior**: Failures are structured and bounded. Malformed local definitions are skipped with explanation. P2-5 failures are surfaced without creating fake success. No secrets, raw provider payloads, raw stack traces, or unrestricted local paths are exposed.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST define shared P2-6A request, result, failure, candidate, explanation, and confirmation-gate contracts.
- **FR-002**: Routing MUST classify input as `chat_only`, `first_level_route`, `second_level_route`, or `clarification_required`.
- **FR-003**: `chat_only` MUST not perform first-level, second-level, personal-space, Market, or P2-5 calls.
- **FR-004**: `first_level_route` MUST not create or execute second-level skills.
- **FR-005**: Second-level routing MUST search personal-space second-level assets for the requesting user before local definitions.
- **FR-006**: Second-level routing MUST search local second-level definitions by name, description, user goal, intent, first-level refs, capability summary, and input/output summary.
- **FR-007**: Candidate output MUST include source, score, match reasons, required inputs, capability summary, input/output summary, suitability explanation, and confirmation state.
- **FR-008**: Candidate hits MUST return a pending confirmation gate and MUST NOT execute.
- **FR-009**: Local miss MUST skip Market and remote second-level search.
- **FR-010**: Local miss MUST call existing P2-5 `auto_compose_second_level_skill`.
- **FR-011**: P2-6A MUST NOT copy P2-5 composition logic.
- **FR-012**: P2-5 fallback result MUST be represented as an auto-composed candidate awaiting confirmation.
- **FR-013**: System MUST expose `route_natural_language_interaction` from `modules.skill_lifecycle.public_api`.
- **FR-014**: System MUST expose a runtime tool that delegates to the public API.
- **FR-015**: Main agent-visible tool collection MUST include the P2-6A runtime tool without removing existing skill tools.
- **FR-016**: Agent prompt/tool guidance MUST tell the system to use P2-6A for complex natural-language tasks before asking users for skill terminology.
- **FR-017**: System MUST provide a thin HTTP/API route or chat integration for real natural-language validation.
- **FR-018**: Automated tests MUST cover classification, personal-space hit, local definition hit, local miss fallback, clarification, runtime tool, tool registration, API adapter, and startup imports.
- **FR-019**: Real validation MUST include pure chat, simple first-level route, local second-level hit, local miss with real P2-5 LLM fallback, and natural-language main entry reachability.

### Key Entities

- **NaturalLanguageRouteRequest**: User input, user id, candidate limit, thresholds, fallback flags, and optional source run id.
- **NaturalLanguageRouteResult**: Structured route outcome containing classification, candidates, fallback evidence, explanation, and next action.
- **SecondLevelRouteCandidate**: Candidate reusable skill or auto-composed skill with source, score, match explanation, required inputs, summaries, and confirmation gate.
- **NaturalLanguageRouteFailure**: Bounded structured failure with stage, code, message, details, and recoverability.

### Governance Requirements

- **GR-001**: Skill lifecycle owns routing and local second-level search; personal space owns asset storage; orchestration/API/runtime adapters remain thin.
- **GR-002**: `data_ingest` MUST NOT regain skill lifecycle ownership.
- **GR-003**: P2-6A MUST NOT include P2-6B/C, P2-7, P3 memory/recommendation/learning, or P4 Market/identity.
- **GR-004**: Explanation and failure payloads MUST remain privacy-safe and bounded.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Pure chat input returns `chat_only` with zero skill lookup calls in tests.
- **SC-002**: Simple first-level input returns `first_level_route` with zero second-level creation calls in tests.
- **SC-003**: Matching personal-space or local second-level input returns at least one candidate with score, reasons, required inputs, summaries, and pending confirmation.
- **SC-004**: Local miss triggers exactly one P2-5 fallback call and returns an auto-composed confirmation-gated candidate or bounded failure.
- **SC-005**: Runtime/API/main-agent surfaces expose the route without breaking existing skill tools.
- **SC-006**: P2-5, P2-2, P2-3, P2-4, 014 regression suites and import/startup checks pass or record specific environment blockers.
- **SC-007**: Real validation records real main-entry routing and real P2-5 LLM fallback success or exact non-mock blocker details.

## Assumptions

- `user_id` is explicit and defaults to `default_user` for unauthenticated local chat/API entrypoints.
- A deterministic classifier and scorer are acceptable for the minimum closed loop, with injectable LLM classifier support for later improvement.
- Candidate confirmation is only represented as state in P2-6A; P2-6B owns follow-up parameter completion and execution.
- Existing dirty documentation changes are preserved and not reverted.
