# Research: P2-6A Natural-language Second-level Routing

## Decision: Own routing in `modules.skill_lifecycle`

**Rationale**: The router classifies interaction intent, searches local second-level definitions, and calls the P2-5 lifecycle service on miss. These are skill lifecycle responsibilities. Personal space owns stored asset instances and is accessed through public API only.

**Alternatives considered**:

- `modules.personal_space`: rejected because routing also searches local definitions and calls P2-5.
- `modules.orchestration`: rejected because API/runtime should remain thin adapters.
- `modules.data_ingest`: rejected because P2-4A removed skill lifecycle ownership from data ingestion.

## Decision: Deterministic classifier and scorer for MVP

**Rationale**: P2-6A must be testable without mocking real LLM behavior as the only route. A deterministic classifier can separate chat, simple first-level, complex reusable, and underspecified inputs using stable heuristics. The service keeps injectable seams for future LLM-assisted classification.

**Alternatives considered**:

- LLM-only classifier: rejected because tests would be brittle and environment-dependent.
- Rules with no injection seam: rejected because the roadmap expects later intelligence upgrades.

## Decision: Search personal-space assets before local definitions

**Rationale**: Personal-space assets are user-owned reusable choices. They should rank ahead of raw local definitions when both reference the same second-level skill.

**Alternatives considered**:

- Search definitions first: rejected because it weakens the user-owned personal-space loop from P2-4.
- Merge before scoring without source preference: rejected because duplicate handling would be less predictable.

## Decision: Convert P2-5 fallback into a pending candidate

**Rationale**: P2-6A forms the confirmation gate only. A newly auto-composed second-level skill should be shown with plan/explanation and not treated as confirmed execution.

**Alternatives considered**:

- Execute immediately after P2-5: rejected as P2-6B scope.
- Copy P2-5 creation logic into router: rejected because P2-5 is already the owner of automatic composition.

## Decision: Add a direct route API and main-agent-visible tool

**Rationale**: Real validation needs a natural-language entry and tool visibility, not only a private service. The HTTP route gives deterministic validation, while prompt/tool registration lets chat agents invoke the same route.

**Alternatives considered**:

- Only API route: rejected because the main agent would still lack route guidance.
- Only agent tool: rejected because real validation would depend entirely on agent LLM tool choice.
