# Research: Skill Creation Framework + Controlled First-level Skill Sample

## Decision 1: Use a new `SkillCreationService` as the formal lifecycle coordinator

**Decision**: Add a new service module under `modules/data_ingest/skill_registry/` that coordinates request validation, bundle creation, registration, eligibility checking, and execution verification.

**Rationale**: Current creation-related logic is split across `SkillFactory`, `LocalSkillLibrary`, `LocalSkillSource`, and `SkillEngineExecuteTool`. A dedicated coordinator makes the lifecycle explicit and gives the slice one formal entrypoint with structured outcomes.

**Alternatives considered**:

- Keep orchestrating helpers directly from callers: rejected because it preserves the current fragmented lifecycle
- Move lifecycle coordination into `LocalSkillLibrary`: rejected because registry ownership should stay focused on persistence/scan/load responsibilities

## Decision 2: Keep `SkillFactory` as a deterministic controlled-template bundle builder

**Decision**: Refactor or extend `SkillFactory` so it constructs a bundle with controlled defaults and capability metadata, but does not own the full creation lifecycle result.

**Rationale**: The existing factory already knows how to render `SKILL.md`, `skill.json`, `manifest.json`, and `adapter_config.json`. Reusing it minimizes churn while letting the new service own success/failure semantics.

**Alternatives considered**:

- Replace `SkillFactory` entirely with a new builder: rejected because it duplicates already working bundle-generation logic
- Leave `SkillFactory.create_skill()` as direct-persist behavior: rejected because P2-1 needs one coordinated framework result, not another direct-write helper

## Decision 3: Reuse existing registry and runtime paths for proof, not new verification primitives

**Decision**: Keep registration in `LocalSkillLibrary`, eligibility in `LocalSkillSource`, and execution verification in `SkillEngineExecuteTool`.

**Rationale**: These paths already express repository truth for "recognized locally", "runnable locally", and "can really execute". Reusing them prevents P2-1 from inventing a parallel acceptance story.

**Alternatives considered**:

- Add a new bespoke verification routine inside the framework: rejected because it would drift from the actual runtime path
- Skip execution verification and treat successful persistence as enough: rejected because the slice must prove the framework is real, not just structural

## Decision 4: Treat execution verification as a required success stage

**Decision**: A creation attempt is only successful if it completes bundle generation, registration, eligibility check, and minimal execution verification.

**Rationale**: The user explicitly requires the slice to prove the framework is not a shell. Registry recognition and runnable status are necessary but not sufficient without one real execution proof.

**Alternatives considered**:

- Stop after registration: rejected because it only proves files and manifest persistence
- Stop after eligibility: rejected because runnable claims still need one actual execution confirmation

## Decision 5: Fix the controlled sample to `weather/forecast` with `adapter_name=mock`

**Decision**: The acceptance sample is a first-level `weather/forecast` skill built from a controlled template and verified against mock-backed `DataResult@v1` output.

**Rationale**: This avoids coupling the sample to existing P1 routing behavior around `meituan-travel`, keeps the skill semantics simple, and stays inside the first-level creation boundary.

**Alternatives considered**:

- Use a local command/python sample: rejected because it would prove runtime mechanics but not the current first-level data-ingest skill shape
- Use a Meituan-like sample: rejected because it risks pulling P1 routing assumptions into P2-1 acceptance

## Decision 6: Preserve current compatibility and classify failures explicitly

**Decision**: The framework returns structured stage-specific failures and must not regress existing default skills or legacy capability coercion behavior.

**Rationale**: The repository still contains mixed manifest shapes and shipped default skills. P2-1 is additive infrastructure and cannot become a migration or cleanup slice for unrelated follow-up work.

**Alternatives considered**:

- Enforce repository-wide capability migration as part of P2-1: rejected because that belongs to an accepted follow-up
- Allow unstructured exceptions to bubble from helpers: rejected because the new framework needs stable caller-facing outcomes
