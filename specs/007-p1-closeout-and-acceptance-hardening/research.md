# Research: P1 Closeout And Acceptance Hardening

## Decision 1: Use the current roadmap docs and follow-up index as the authoritative status surfaces

**Decision**: Treat `docs/feature_requirements/roadmap/README.md`, `docs/feature_requirements/roadmap/core_function_requirements.md`, `docs/feature_requirements/roadmap/capability_matrices/implementation_framework_core_function_matrix.md`, and `docs/architecture/followups/README.md` as the active repository surfaces that must be synchronized for P1 closeout.

**Rationale**:

- These are the exact documents the repository already presents as current roadmap and follow-up entrypoints.
- They are closer to the user-requested surfaces than the older historical docs under `docs/local/`.
- Updating these documents is sufficient to make current repository truth readable without rewriting all archived material.

**Alternatives considered**:

- Rewrite all historical `docs/local/` status documents: rejected because that broadens scope and duplicates history cleanup work.
- Keep status truth only inside `specs/007...`: rejected because a closeout claim should live in the main docs tree.

## Decision 2: Publish one canonical closeout record under `docs/architecture/`

**Decision**: Add one new closeout document under `docs/architecture/` and use it as the canonical P1 completion statement, with explicit sections for completed P1 scope, accepted residual follow-ups, and out-of-scope items.

**Rationale**:

- `docs/architecture/` already houses current architecture ownership and repository-boundary documents.
- A closeout record in the main docs tree is easier to find than a spec-only summary.
- One canonical record reduces the chance of multiple contradictory status summaries.

**Alternatives considered**:

- Put the closeout record only in `specs/007...`: rejected because it hides the accepted current state inside feature-local artifacts.
- Put it in `docs/local/reports/`: rejected because that area reads as historical or ad hoc reporting, not canonical current-state guidance.

## Decision 3: Freeze acceptance in `specs/007.../quickstart.md`

**Decision**: Use `specs/007-p1-closeout-and-acceptance-hardening/quickstart.md` as the executable acceptance runbook for both the automated regression gate and the real-scene validation flow.

**Rationale**:

- Existing slices already use quickstart files as the operational validation record.
- Keeping the acceptance commands in one place makes closeout reproducible.
- The runbook can record both exact commands and observed outcomes without overloading the canonical closeout narrative.

**Alternatives considered**:

- Put the command set only in the closeout document: rejected because quickstart is the existing operational convention in this repo.
- Leave validation instructions split across earlier slice quickstarts: rejected because P1 closeout needs one consolidated acceptance entrypoint.

## Decision 4: Start with documentation-only expectations and only fix real blockers if validation fails

**Decision**: Assume `007` will mainly touch documentation and spec-kit artifacts. Only touch runtime code if the regression gate or real-scene validation exposes a concrete blocker in the shipped mainline.

**Rationale**:

- The user explicitly scoped `007` as a closeout slice rather than a new feature slice.
- The current repo already appears to contain the core `003`-`006` behavior and the corresponding regression tests.
- Preemptive code cleanup would create scope drift and blur the definition of P1 completion.

**Alternatives considered**:

- Perform proactive refactors while in closeout: rejected because they are harder to justify as acceptance hardening.
- Skip validation and close out on document review alone: rejected because P1 completion must be supported by actual regression and real-scene evidence.

## Decision 5: Keep blocker fixes inside the existing run-chain owners only

**Decision**: If validation finds a blocker, limit the fix to the current run-chain owners: `modules/orchestration/run/`, `modules/business_logic/services/`, `modules/audit_trace/store/`, `shared/schemas/`, and any directly affected API/CLI/test files.

**Rationale**:

- These modules already own the shipped P1 mainline behavior.
- Limiting changes to owned surfaces reduces the risk of accidental expansion into new architecture work.
- The user explicitly listed these modules as the acceptable correction boundary.

**Alternatives considered**:

- Fix issues by adding new bridging or orchestration layers: rejected because that would create a second mainline risk.
- Absorb broader roadmap cleanup into `007`: rejected because it should become follow-up instead.

## Decision 6: Use follow-up docs to capture anything broader than acceptance hardening

**Decision**: Any issue found during closeout that requires routing policy cleanup, checkpoint lifecycle expansion beyond the current minimum, scheduler semantics, memory/recommendation, or frontend work must be recorded under `docs/architecture/followups/`.

**Rationale**:

- The repo already uses `docs/architecture/followups/` as the bounded place for accepted deferred architecture work.
- That lets `007` remain decision-complete without silently dropping newly observed issues.
- It keeps the P1 closeout claim honest: shipped now vs deferred next.

**Alternatives considered**:

- Leave broader issues as informal notes in the final summary: rejected because they would be easy to miss and would not integrate with the current follow-up index.
