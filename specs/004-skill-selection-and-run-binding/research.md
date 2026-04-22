# Research: Skill Selection and Run Binding

## Decision 1: Run selection after plan materialization, before approval

**Decision**: Trigger automatic single-skill selection immediately after a current plan is created or replanned and before the run is returned for approval, while the run stays in `waiting_input/plan_build`.

**Rationale**:

- `RunEngine.create_run_for_task(...)` and replan flow already own the point where the current plan version becomes authoritative.
- `003` bridge already assumes approval consumes a prepared run state.
- This keeps approval as a pure control action rather than the place where new selection policy is invented.

**Alternatives considered**:

- Run selection during approve: rejected because it mixes approval with selector policy and makes failure harder to audit independently.
- Run selection during execution bridge start only: rejected because it preserves the current operational gap and weakens explainability.

## Decision 2: Put selection policy in business logic and lifecycle ownership in run orchestration

**Decision**: Keep policy and ranking in `modules/business_logic/services/`, and keep trigger timing, run mutation, and event emission in `modules/orchestration/run/`.

**Rationale**:

- Existing repository patterns already separate planning/execution policy from route/store layers.
- The user explicitly requires that API, CLI, store, and persistence not own new selection policy.
- `RunEngine` already owns create/replan/approve lifecycle mutation.

**Alternatives considered**:

- Put selection in API or CLI service: rejected because it violates thin-entrypoint boundaries.
- Put selection in `RunStore`: rejected because persistence must not own orchestration policy.

## Decision 3: Reuse normalized semantics plus local manifests as the minimum selector input

**Decision**: The selector should read:

- `run.goal`
- current `Plan.summary` and `Plan.steps`
- normalized semantics from `PlannerService.plan(...)` / `NormalizeService.normalize_task_semantics(...)`
- bounded `Run.shared_context`
- local manifest metadata from `modules.data_ingest.public_api.list_skill_manifests(...)`

**Rationale**:

- These inputs already exist in the repository and are sufficient for the current P1 single-skill decision.
- They avoid online market search or installation behavior that would push scope into deferred capability areas.
- They align with the current `SkillRouterService` inputs and the current planner outputs.

**Alternatives considered**:

- Depend on remote market search/install during selection: rejected because Market remains deferred.
- Depend only on `run.second_level_skill_id` or `used_skills`: rejected because that preserves manual binding semantics.

## Decision 4: Keep `run.second_level_skill_id` as the authoritative binding field

**Decision**: Successful selection writes the chosen skill to `run.second_level_skill_id`, which remains the bridge-facing authoritative field for `003`.

**Rationale**:

- The field already exists in `Run`, `RunStore`, and current tests.
- `ApprovedPlanExecutor._resolve_skill_id(...)` already consumes it first.
- Using the existing field avoids creating a second binding object or public contract owner.

**Alternatives considered**:

- Add a brand new run-level selected-skill object as the primary owner: rejected because it adds unnecessary surface area and weakens `003` compatibility.

## Decision 5: Model selector failure classes separately from execution-bridge failures

**Decision**: Use a bounded selector classification with:

- `no_skill_match`
- `ambiguous_skill_match`
- `unsupported_for_execution`

and keep these separate from `003` execution-bridge failure categories such as `bridge_unavailable`, `unsupported_plan`, and `runtime_failure`.

**Rationale**:

- Selector failure happens before execution starts and explains binding readiness, not runtime execution.
- The repository already uses bounded enums for audit-safe categories.
- Separate categories preserve clearer audit and testing semantics.

**Alternatives considered**:

- Reuse `ExecutionBridgeFailureCategory` for selector outcomes: rejected because it conflates pre-bridge and bridge/runtime failure semantics.
- Store raw selector exceptions: rejected because it harms privacy and compatibility.

## Decision 6: Reuse and narrow `SkillRouterService`, do not turn it into a full orchestrator

**Decision**: Extend or wrap `SkillRouterService` to support deterministic single-skill success, ambiguity detection, and unsupported classification, but do not turn it into a multi-skill graph planner.

**Rationale**:

- The repository already has a minimal candidate ranking service.
- Reusing it reduces duplication while preserving a bounded policy surface.
- Multi-skill assembly would require broader orchestration semantics beyond the slice.

**Alternatives considered**:

- Replace the router with a new orchestration subsystem: rejected as scope-expanding.
- Keep using the current router output without tie handling or unsupported classification: rejected because it is not enough for auditable run binding.

## Decision 7: Use additive selector events and existing audit relations

**Decision**: Represent selector visibility through additive run events and existing audit relation contracts, especially `uses_skill` where selection succeeds.

**Rationale**:

- The repository already persists ordered events and relation refs cleanly.
- Existing API and audit surfaces already return ordered events, `artifact_refs`, and `relation_refs`.
- Additive event families preserve compatibility better than a new top-level response object.

**Alternatives considered**:

- Add a new dedicated selector query route: rejected because it violates current compatibility goals.
- Put all selector state only in the run record: rejected because it weakens timeline auditability.

## Decision 8: Keep the selector offline and local for this slice

**Decision**: Limit `004` to repository-local manifest inspection and existing run/planner context. Do not search remote sources, install new skills, or synthesize missing skills during selection.

**Rationale**:

- This maintains the P1 single-skill binding boundary.
- Remote acquisition belongs to broader skill lifecycle and market-adjacent capability work.
- Local-only selection is enough to close the immediate `003` dependency gap.

**Alternatives considered**:

- Auto-install or auto-create skills on selector miss: rejected because it expands into deferred lifecycle and governance scope.

## Decision 9: Validation should be regression-first and bridge-aware

**Decision**: Extend the existing test surface instead of creating a new isolated validation harness.

**Rationale**:

- `001`-`003` already established a stable regression surface for create/status/plan/events/audit and approve behavior.
- The main risk in `004` is compatibility and run-bridge integration, not isolated algorithm correctness alone.

**Alternatives considered**:

- Validate only with unit tests: rejected because API/CLI compatibility is a hard requirement.
- Validate only through manual API checks: rejected because selector edge cases need deterministic coverage.
