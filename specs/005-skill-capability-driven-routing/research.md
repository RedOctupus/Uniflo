# Research: Skill Capability-Driven Routing

## Decision 1: Use a formal optional capability model on `SkillManifest`

**Decision**: Add a structured optional `capabilities` field to `modules.data_ingest.skill_registry.models.SkillManifest` with typed subfields for domains, resources, intents, and executable modes.

**Rationale**:

- The routing refactor needs one explicit schema authority rather than free-form manifest JSON.
- Existing code already centralizes manifest validation through Pydantic.
- An optional typed field keeps all changes additive for legacy manifests and existing API serialization.

**Alternatives considered**:

- Read raw untyped capability blobs from `manifest.json`: rejected because it weakens validation and testability.
- Put capabilities in a sidecar file: rejected because it adds another artifact to load and complicates registry compatibility.

## Decision 2: Keep explicit capabilities primary, legacy inference secondary

**Decision**: The router should build candidate coverage from explicit `manifest.capabilities` when present, and only invoke a bounded compatibility helper when capability declarations are absent.

**Rationale**:

- The fairness follow-up explicitly identifies platform-name inference as the source of routing bias.
- Existing manifests still need a migration path.
- This lets `005` improve architecture without requiring full backfill of every local skill immediately.

**Alternatives considered**:

- Remove all fallback inference immediately: rejected because it would likely break legacy manifests and widen the slice.
- Continue blending explicit and inferred capability data equally: rejected because it would preserve hidden routing bias.

## Decision 3: Remove platform-name branches from the main scorer

**Decision**: Eliminate direct domain boosts and supported-resource expansion branches keyed by `meituan`, `taobao`, `weather`, `ctrip`, and similar platform names from the main `SkillRouterService` scoring path.

**Rationale**:

- Those branches are the concrete fairness issue documented in `docs/architecture/followups/skill_selection_router_fairness_followup.md`.
- Capability-driven scoring should be explainable from manifest data and normalized semantics alone.
- The real path can be preserved by declaring capabilities in `meituan-travel` rather than by hardcoding router knowledge about Meituan.

**Alternatives considered**:

- Keep platform branches with smaller weights: rejected because the architecture debt would remain, just less visible.
- Replace all scoring with text similarity only: rejected because text alone is not explicit enough or stable enough.

## Decision 4: Keep compatibility-first tie-break only after capability equivalence

**Decision**: Candidate ordering should prefer explicit declared capability coverage first, then broader requested-scope coverage, then explicit-over-fallback, then default-skill-over-user-skill source class, and finally stable `skill_id`.

**Rationale**:

- The user explicitly requested compatibility-first tie-breaks to preserve the current real path.
- Applying the tie-break only after coverage equivalence avoids reintroducing broad implicit bias.
- Stable ordering keeps API/CLI/service tests deterministic.

**Alternatives considered**:

- Always return ambiguity on near ties: rejected because the requested plan selected compatibility-first tie-break behavior.
- Prefer current default skills before capability evaluation: rejected because that would keep defaults as a hidden routing policy.

## Decision 5: Preserve `run.second_level_skill_id` as the bridge contract

**Decision**: Successful capability-driven selection continues to bind the chosen skill into `run.second_level_skill_id`, and the `003` execution bridge continues to consume that field as-is.

**Rationale**:

- `003` and `004` already established this field as the authoritative run-owned binding.
- Existing service, API, CLI, store, and audit tests already reason about it.
- Introducing a new binding object would add scope and compatibility risk without solving the routing fairness problem.

**Alternatives considered**:

- Add a separate capability-selection object to the run: rejected because it duplicates ownership and expands contracts.

## Decision 6: Backfill `meituan-travel` as the primary real manifest migration

**Decision**: Explicitly add capability metadata to `skills/default/meituan-travel/manifest.json` in this slice and rely on tests or controlled comparison manifests for broader fairness validation.

**Rationale**:

- `meituan-travel` is the known real-path skill that must continue to bind and execute successfully.
- The user asked not to solve the problem by hardcoding `meituan-travel`; declaring its capabilities in the manifest is the correct migration path.
- Full capability backfill for every skill is beyond this slice.

**Alternatives considered**:

- Rely on fallback inference for `meituan-travel` too: rejected because that would not prove capability-driven routing on the real path.
- Backfill every manifest in the repo now: rejected as unnecessary scope expansion.

## Decision 7: Extend existing regression surfaces instead of creating a new harness

**Decision**: Validate `005` primarily by extending the existing selector, service, API, CLI, skill-registry, audit, and privacy tests already built for `003` and `004`.

**Rationale**:

- The main risk is regression across the current run-owned path, not isolated algorithm behavior alone.
- Existing tests already cover create-time binding, approve-time reuse, audit visibility, and compatibility-sensitive output.
- This gives the best confidence that `005` remains an internal routing refactor rather than a behavioral rewrite.

**Alternatives considered**:

- Add only router unit tests: rejected because service and approve-path regressions could slip through.
- Rely only on manual validation: rejected because fairness and compatibility behavior require deterministic coverage.
