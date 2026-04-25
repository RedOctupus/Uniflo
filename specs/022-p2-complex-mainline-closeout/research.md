# Research: P2-8 Complex Mainline Closeout

## Decision: Add Deterministic Capability-Area Coverage

**Rationale**: Existing local second-level candidate search can match isolated keywords and present a partial candidate. Complex P2 tasks need a fast deterministic check that identifies required areas and explains covered/missing areas before candidate confirmation.

**Alternatives considered**:

- Use only LLM classification: rejected because coverage must be testable and available without LLM.
- Lower score threshold: rejected because it makes partial matches more likely.

## Decision: Continue Insufficient Candidate Rejection To Auto-Compose

**Rationale**: When the user says the candidate is insufficient, the product expectation is to continue creating a complete reusable capability, not cancel the task. A plain cancel still clears state.

**Alternatives considered**:

- Always cancel on rejection: rejected because it strands the complex mainline.
- Auto-execute a generated candidate: rejected because P2 requires confirmation before execution.

## Decision: Use Explicit Sequential Multi-First-Level Composition

**Rationale**: P2 already supports explicit sequential first-level refs. Complex closeout needs two or three refs for local-life/travel data, weather, and itinerary/route planning, while avoiding P3 dynamic orchestration.

**Alternatives considered**:

- Keep `max_first_level_skills=1`: rejected because it cannot satisfy representative complex tasks.
- Add dynamic planning/runtime orchestration: rejected as P3 scope.

## Decision: Model Auto-Compose Confirmation As Resumable State

**Rationale**: P2-2 acquisition can pause for remote or dependency confirmation. P2-5 must preserve the plan and completed acquisitions so confirmation resumes the same composition instead of restarting or terminating.

**Alternatives considered**:

- Return a terminal failure on pending remote confirmation: rejected because it blocks governed remote acquisition.
- Install remotely without user confirmation: rejected by safety governance.

## Decision: Strengthen Semantic Usability Beyond Execution Success

**Rationale**: A command can execute but return help, placeholders, fixed examples, or unrelated city data. Minimum usability must prove relevance to the acquisition need and verification inputs.

**Alternatives considered**:

- Accept any successful command exit: rejected because it admits false remote success.
- Require full domain-specific validation for every provider: rejected as P4 governance; P2 needs bounded semantic checks.

## Decision: Propagate Constraints Before Adapter Defaults

**Rationale**: Preset skill adapter defaults are safe fallbacks, not stronger than user input. The execution layer should pass city/location constraints from query and inputs so Shanghai requests do not execute as Beijing.

**Alternatives considered**:

- Edit only the Meituan preset default city: rejected because the issue is generic precedence.
- Hardcode Shanghai for the validation scenario: rejected because future cities must work.
