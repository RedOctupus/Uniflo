# Research: P2-5 Second-level Skill Automatic Composition And Save

## Decision: P2-5 owns composition in `modules/skill_lifecycle`

**Rationale**: The feature creates a reusable second-level skill definition. P2-4A moved skill lifecycle ownership out of `data_ingest`, and P2-4 keeps personal asset instances in `personal_space`. Automatic composition sits between first-level acquisition and second-level definition lifecycle, so `modules/skill_lifecycle` is the correct owner.

**Alternatives considered**:

- `modules/orchestration`: rejected because runtime/API should remain a thin adapter and should not own skill lifecycle policy.
- `modules/personal_space`: rejected because save is only the final assetization step, not the composition owner.
- `modules/data_ingest`: rejected by P2-4A boundary.

## Decision: Use real LLM planning with injectable planner dependency

**Rationale**: P2-5 requires natural-language decomposition. The existing `modules.orchestration.runtime.llm_impl.LLM` path already supports configured real providers and environment proxy behavior. Tests can inject a fake planner without claiming real validation success.

**Alternatives considered**:

- Pure rule fallback: rejected because P2-5 explicitly requires real LLM/planning logic.
- Reusing P1 run planner directly: rejected because P1 planner produces run plans, not bounded second-level skill composition contracts.

## Decision: Reuse P2-2 acquisition exactly

**Rationale**: P2-2 already owns local search, remote confirmation, dependency confirmation, remote usability verification, and controlled creation fallback. Reimplementing any of those inside P2-5 would fork safety gates and regress 014 hardening.

**Alternatives considered**:

- Direct local manifest search: rejected because it bypasses acquisition explanation and fallback.
- Auto-confirm remote installs: rejected because P2-2 requires explicit confirmation.

## Decision: Reuse P2-3 assembly/execution exactly

**Rationale**: P2-3 defines the formal executable second-level object and audit-backed execution path. P2-5 must create a real definition and prove it runs; direct file writes or first-level execution would create a parallel path.

**Alternatives considered**:

- Build `SecondLevelSkillDefinition` in P2-5 and save files directly: rejected because it bypasses P2-3 validation/persistence.
- Validate by only schema-checking: rejected because acceptance requires execution validation.

## Decision: Save only after validation through P2-4 personal space

**Rationale**: P2-4 owns reusable personal asset instances and validates second-level definitions before save. A generated definition should only become a personal asset after execution validation succeeds.

**Alternatives considered**:

- Save before validation with draft status: rejected for this minimum closed loop.
- Store run results as assets: rejected because P2-4 explicitly forbids treating one-time run results as reusable skills.
