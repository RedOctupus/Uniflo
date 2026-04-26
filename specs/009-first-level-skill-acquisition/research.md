# Research: First-level Skill Retrieval And Acquisition

## Decision: Interpret natural-language needs only into first-level acquisition hints

**Rationale**: P2-2 needs natural-language search, not P3 planning. A narrow interpreter can derive normalized query terms, platform/category hints, and bounded constraints while leaving execution planning and multi-skill orchestration out of scope.

**Alternatives considered**: Passing raw user text directly to every source was rejected because Chinese natural-language requests do not reliably match local manifest names/descriptions. Adding a planner was rejected because it would enter P3/P2-3 scope.

## Decision: Use LLM when available, with deterministic rule fallback

**Rationale**: Real-scene validation requires a live LLM path, while automated tests must remain deterministic. The service can accept an injectable need interpreter and fall back to `NormalizeService.normalize_task_semantics` when LLM parsing is unavailable or invalid.

**Alternatives considered**: LLM-only parsing was rejected because tests and offline development would become provider-dependent. Rule-only parsing was rejected because the acceptance criteria explicitly require real LLM validation.

## Decision: Make local, remote, and creation paths independently switchable

**Rationale**: Acceptance requires single, pair, and all-enabled modes. Explicit switches also allow tests to prove disabled paths are not called.

**Alternatives considered**: Keeping only `allow_create_fallback` was rejected because it cannot represent local-only, remote-only, or create-only validation.

## Decision: Remote search hit returns pending confirmation before install

**Rationale**: Remote install is side-effectful. The contract must expose the selected candidate, source, install reason, and risk/boundary summary before any download/install.

**Alternatives considered**: Immediate install was rejected because it violates the user's confirmation requirement. Adding a separate public HTTP API was rejected because P2-2 scope only needs service/public API/runtime tool entry.

## Decision: Use one runtime tool for both acquisition and confirmation

**Rationale**: A single `skill_first_level_acquire` tool with confirmation fields keeps the P2-2 surface small and avoids unrelated API sprawl. The result shape remains identical for initial and confirmation calls.

**Alternatives considered**: A second confirmation tool was considered but deferred unless the single-tool contract becomes unmaintainable.

## Decision: Continue to creation fallback after remote reject/failure only when enabled

**Rationale**: Creation fallback is the final P2-2 supply branch. It should handle remote miss, rejection, or install failure only when the caller explicitly allows it.

**Alternatives considered**: Always falling back was rejected because disabled creation must be visible and respected. Treating rejection as terminal was rejected because the acceptance criteria allow fallback after rejection.

## Decision: Real SkillsMP attempt is required, deterministic fake remote remains required

**Rationale**: Deterministic fake remote tests prove contract behavior without external dependencies. Live SkillsMP attempts prove provider integration is not silently skipped. A provider/environment blocker is acceptable only after the required attempt and escalation retry rules are followed.

**Alternatives considered**: Optional live validation was rejected because the updated acceptance criteria require attempting SkillsMP with configured environment.

## Decision: Remote install success requires a usability gate

**Rationale**: A remote SKILL.md can be importable while still unusable because external CLI dependencies are missing or because document-style examples are not safe to execute as a full linear script. P2-2 must therefore distinguish importability, local eligibility, dependency readiness, and minimum execution verification.

**Alternatives considered**: Keeping local eligibility as the only gate was rejected because it allows fake runnable results. Verifying only browser skills was rejected because the user selected all remote installs.

## Decision: Missing external dependencies require user confirmation before install

**Rationale**: Installing external CLI/browser dependencies is side-effectful and can affect the host environment. The service must return a pending dependency confirmation result for allowlisted dependencies and must never silently install arbitrary dependencies.

**Alternatives considered**: Automatic dependency install was rejected for safety. Blocking all missing dependencies was rejected because the user selected user-confirmed installation for allowlisted dependencies.

## Decision: Minimal execution chooses one safe verification candidate for bash-document skills

**Rationale**: Some remote skills are documentation-style and include multiple bash examples. Treating every example as mandatory can fail on unrelated examples even when the relevant command solves the user need. P2-2 verification should execute one safe, relevant command for document-style skills, while structured JSON skills continue through the existing skill engine path.

**Alternatives considered**: Executing every bash block was rejected because it caused false failures. Trusting any command without execution was rejected because it reintroduces fake runnable behavior.
