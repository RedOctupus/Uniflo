# Feature Specification: Skill Capability-Driven Routing

**Feature Branch**: `005-skill-capability-driven-routing`  
**Created**: 2026-04-23  
**Status**: Draft  
**Input**: User description: "把当前 skill selection 从平台启发式 + 平台能力映射推进到以 skill capability metadata 为主的公平路由；逐步移除 `skill_router.py` 中对 `meituan`、`taobao`、`weather`、`ctrip` 等平台的硬编码能力映射和显式 domain 加分；扩展 manifest / capability schema，使 skill 自身显式声明支持的 domain / resource / intent / executable mode；保持 `003-approved-plan-execution-bridge` 和 `004-skill-selection-and-run-binding` 建立的 run / selection / approve / execution 主链不回归；保持 API / CLI / audit / events / privacy 兼容；不扩展到多 skill 自动组装、scheduler、checkpoint/recovery、memory/recommendation 或前端大改。"

## Product Fit & Scope *(mandatory)*

**Uniflo Goal Alignment**: This slice improves Uniflo's run-centric execution path by making skill selection more explainable, more extensible, and less platform-biased. It keeps user intent flowing through the same `Run -> Plan -> Skill binding -> Approve -> Execute` mainline, but changes the routing authority from implicit code knowledge to explicit manifest-declared capabilities that can be audited, tested, and evolved without growing a platform whitelist inside business logic.

**Problem / Context**: `004-skill-selection-and-run-binding` made the `003` approve bridge operational by auto-binding a single skill into `run.second_level_skill_id`, but the current router still derives part of its ranking and scope coverage from hardcoded platform rules. The known follow-up in `docs/architecture/followups/skill_selection_router_fairness_followup.md` records that the current implementation is functional but not yet fair or capability-driven. The next slice must move the selection model toward manifest-declared capabilities while preserving the real planner and execution path already working for `skills/default/meituan-travel`.

**Relationship to `003-approved-plan-execution-bridge`**:

- `005` does not change the execution mainline introduced in `003`.
- `005` keeps `run.second_level_skill_id` as the authoritative bound skill consumed by the bridge.
- `005` must preserve `003` event, audit, artifact, relation, and privacy guarantees.

**Relationship to `004-skill-selection-and-run-binding`**:

- `005` extends `004` by replacing platform-heavy routing internals with capability-driven routing internals.
- `005` keeps the single-skill selector contract, failure categories, and run-binding semantics from `004`.
- `005` must continue to support create-time auto-binding and approve-time reuse without manual run mutation.

**In Scope**:

- Add formal, additive capability metadata to `SkillManifest`.
- Allow skills to declare supported domains, resources, intents, and executable modes in manifest data.
- Refactor `SkillRouterService` scoring and supported-scope derivation to prefer manifest-declared capabilities.
- Keep a bounded compatibility inference layer for legacy manifests that do not yet declare capabilities.
- Preserve the current `003` and `004` run-owned binding and execution flow.
- Add or update tests that prove routing is driven by capability metadata rather than platform-name heuristics.
- Perform real-scene validation on the planner -> bind -> approve -> execute path.

**Out of Scope**:

- Multi-skill assembly, skill graphs, or automatic skill composition.
- Scheduler, retry loops, checkpoint/recovery, or long-running orchestration changes.
- Memory, recommendation, self-learning, or richer ranking systems outside the current selector.
- Frontend redesign or new frontend workflow surfaces.
- Replacing `platform` and `category` as stored registry metadata.
- Full backfill of capability metadata for every existing or future skill in one slice.

**External References** *(required if inspired by another project)*:

- `003-approved-plan-execution-bridge` -> Extend -> Keep one run-owned approve-to-execute mainline with no second execution path.
- `004-skill-selection-and-run-binding` -> Extend -> Preserve single-skill selection, binding, and failure semantics while changing routing authority.
- `docs/architecture/followups/skill_selection_router_fairness_followup.md` -> Implement -> Resolve the recorded fairness gap by preferring declared capability metadata over platform heuristics.
- Roadmap and capability matrices -> Adapt -> Stay inside `P1-Core Platform` and explicitly defer scheduling, memory, recommendation, and multi-skill orchestration.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Capability-Driven Binding For A Real Run (Priority: P1)

As a user or developer creating a run for a real local-life request, I need the system to bind one executable skill based primarily on manifest-declared capability metadata, so the current real planner and execution chain keep working without relying on platform-specific router heuristics.

**Why this priority**: This preserves the current usable mainline while shifting routing authority to explicit capability declarations.

**Independent Test**: Create a run for a real local-life query with capability-declared `meituan-travel`, verify the run auto-binds a single skill during create, then approve it and confirm the execution bridge succeeds without manually setting `run.second_level_skill_id`.

**Acceptance Scenarios**:

1. **Given** a run whose normalized semantics request `local_life` resources covered by one active workflow-compatible skill's declared capabilities, **When** selection runs, **Then** the run binds that skill into `run.second_level_skill_id`.
2. **Given** a run already bound by capability-driven selection, **When** the user approves the current plan, **Then** the `003` execution bridge reuses the bound skill without requiring manual skill mutation.
3. **Given** the selected skill executes successfully, **When** status, events, and audit are queried, **Then** execution events, artifact refs, and relation refs remain present and safe.

---

### User Story 2 - Fair Capability Competition Between Candidate Skills (Priority: P1)

As a maintainer adding more than one candidate skill for a domain, I need routing to evaluate them through one capability model instead of platform-name favoritism, so new skills can compete fairly and routing behavior stays explainable.

**Why this priority**: Fairness and extensibility are the direct purpose of this slice.

**Independent Test**: Compare two same-domain candidates whose manifests declare equivalent or overlapping capabilities and verify the result comes from declared coverage, explicit-vs-fallback precedence, and stable tie-break rules rather than hardcoded platform scoring.

**Acceptance Scenarios**:

1. **Given** two candidates with equivalent requested capability coverage, **When** one candidate uses explicit capability metadata and the other only uses compatibility-inferred coverage, **Then** the explicit candidate ranks higher.
2. **Given** two candidates with equivalent explicit capability coverage, **When** selection runs, **Then** deterministic compatibility-first tie-break rules apply without platform-name scoring branches.
3. **Given** a non-`meituan` skill declares the same capability coverage as a `meituan` skill, **When** selection runs, **Then** the result is not improved solely because the platform name is `meituan`.

---

### User Story 3 - Safe Compatibility For Legacy Manifests (Priority: P2)

As a maintainer with existing manifests that do not yet declare capability metadata, I need the selector to keep functioning through a bounded compatibility layer, so the repository remains usable while routing logic is migrated toward explicit metadata.

**Why this priority**: The repo still contains manifests and tests that depend on current fields like `platform`, `category`, and description text.

**Independent Test**: Route runs against a manifest pool containing both explicit-capability and legacy manifests and verify legacy manifests can still participate, but do not regain ownership of the main routing policy.

**Acceptance Scenarios**:

1. **Given** a legacy manifest without a `capabilities` block, **When** routing runs, **Then** the system derives bounded fallback capabilities without failing manifest loading.
2. **Given** both explicit and fallback-derived candidates are present, **When** routing runs, **Then** explicit metadata remains the preferred routing source of truth.
3. **Given** no single candidate covers the requested resources even after fallback inference, **When** selection runs, **Then** `unsupported_for_execution` remains the bounded result and no multi-skill assembly is attempted.

### Edge Cases

- A manifest declares partial capability metadata, for example domains but no resources.
- A manifest declares capability metadata that conflicts with `platform`/`category` legacy expectations.
- Two explicit-capability candidates tie on coverage and score but differ only by source class or stable identifier.
- A real run depends on `meituan-travel` and routing must keep working after platform heuristics are removed from the main scorer.
- A create path binds a skill successfully but the approve path later fails; binding and failure must remain auditable and privacy-safe.
- Events, audit payloads, and selector reasons must not expose prompt text, secrets, unrestricted paths, or raw private provider output while adding capability-driven explanations.

## Core Workflow *(mandatory)*

- **Trigger**: A run is created or replanned and the run-owned selector evaluates available workflow-compatible skill manifests before the `003` approve bridge executes the run.
- **Main path**:
  1. Load active workflow-compatible manifests from the local registry.
  2. Parse each manifest's declared capability metadata if present.
  3. If a manifest has no capability declaration, derive bounded compatibility capabilities from existing manifest fields through an isolated fallback layer.
  4. Build candidate coverage and scoring data from capability metadata, normalized semantics, and current single-skill execution constraints.
  5. Rank candidates without platform-name scoring branches in the main router logic.
  6. Bind exactly one selected skill to `run.second_level_skill_id` when one clear executable match exists; otherwise return the existing bounded selector failure categories.
  7. On approval, let the `003` bridge execute using the already bound skill and preserve run/event/audit/artifact behavior.
- **Affected modules**:
  - `modules/data_ingest/skill_registry/` for formal manifest schema updates and legacy compatibility loading.
  - `modules/business_logic/services/skill_router.py` for capability-driven candidate extraction and scoring.
  - `modules/business_logic/services/run_skill_selector.py` for scope coverage and selector outcomes.
  - `modules/orchestration/run/` for continued binding persistence and approve-path reuse.
  - `shared/schemas/` only for additive manifest/run contract compatibility if needed.
  - `skills/default/meituan-travel/manifest.json` as the primary real-path manifest backfill.
- **Failure and partial-result behavior**:
  - Missing capability metadata does not break loading; it falls back through the bounded compatibility layer.
  - If no executable single-skill candidate covers the request, the selector still returns `no_skill_match`, `ambiguous_skill_match`, or `unsupported_for_execution` as defined in `004`.
  - Create, approve, events, audit, and privacy surfaces remain additive and compatible.
  - Real execution failures remain owned by `003`; `005` only changes how the bound skill is chosen.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST add an additive optional `capabilities` field to `SkillManifest`.
- **FR-002**: `SkillManifest.capabilities` MUST support structured subfields for declared supported domains, resources, intents, and executable modes.
- **FR-003**: System MUST continue to load existing manifests that do not declare `capabilities`.
- **FR-004**: `SkillRouterService` MUST prefer declared capability metadata over compatibility-inferred capabilities when building candidate coverage and scores.
- **FR-005**: `SkillRouterService` MUST remove platform-name-specific domain scoring branches from the main scoring path.
- **FR-006**: `SkillRouterService` MUST remove platform-name-specific supported-resource expansion from the main supported-scope path.
- **FR-007**: System MUST isolate any remaining legacy capability inference into a bounded compatibility helper that is used only when declared capability metadata is absent.
- **FR-008**: Candidate ranking MUST consider domain match, requested resource coverage, executable-mode compatibility, workflow compatibility, and active status.
- **FR-009**: Low-weight manifest text matching MAY remain as a secondary routing hint but MUST NOT remain the primary routing authority.
- **FR-010**: `RunSkillSelectorService._covers_requested_scope(...)` MUST rely on capability-derived supported resources rather than platform-derived scope.
- **FR-011**: System MUST keep `run.second_level_skill_id` as the authoritative selected-skill binding consumed by the `003` approve bridge.
- **FR-012**: System MUST preserve `004` selector result categories: `no_skill_match`, `ambiguous_skill_match`, and `unsupported_for_execution`.
- **FR-013**: When an explicit-capability candidate and a compatibility-inferred candidate provide equivalent requested coverage, the explicit-capability candidate MUST rank ahead of the inferred one.
- **FR-014**: When multiple explicit-capability candidates remain materially tied after capability-based ranking, the selector MUST apply deterministic compatibility-first tie-breaks based on source class and then stable identifier, not platform-name heuristics.
- **FR-015**: Repository default skills MAY rank ahead of user-installed skills only after capability-based coverage is equivalent and only through deterministic source-class tie-break rules.
- **FR-016**: System MUST NOT special-case `skills/default/meituan-travel` by skill id in routing logic.
- **FR-017**: `skills/default/meituan-travel/manifest.json` MUST declare enough capability metadata to preserve the current real `local_life`/travel binding path without depending on platform-specific router scoring.
- **FR-018**: Existing API, CLI, events, audit, artifact, relation, and privacy contracts from `003` and `004` MUST remain compatible.
- **FR-019**: System MUST support deterministic automated tests for declared capability routing, fallback inference, explicit-vs-fallback precedence, tie-break behavior, and `003`/`004` run-path regressions.
- **FR-020**: System MUST support a real validation path proving planner-backed create -> auto-bind -> approve -> execute still works without manual skill mutation.
- **FR-021**: If no second real same-domain skill exists in the repo, tests MUST still prove routing is driven by declared capability metadata rather than platform-name heuristics through controlled comparison manifests.
- **FR-022**: This slice MUST NOT introduce multi-skill execution, scheduler semantics, checkpoints, memory/recommendation behavior, or a second execution mainline.

### Key Entities *(include if feature involves data)*

- **Skill Capability Declaration**: The manifest-level structured capability metadata that describes a skill's supported domains, resources, intents, and executable modes for routing.
- **Fallback Capability Profile**: The bounded compatibility-derived capability view generated for a legacy manifest when explicit capability declaration is absent.
- **Capability-Routed Candidate**: A ranked skill candidate whose coverage, executability, and explanation are computed from declared or fallback capability metadata.
- **Run Skill Binding**: The persisted `run.second_level_skill_id` selected by the existing single-skill selector for later approve-path execution reuse.

### Governance Requirements *(include if applicable)*

- **GR-001**: This feature MUST remain within the current P1 run-centric skill-selection boundary and MUST NOT expand into multi-skill orchestration, scheduler, checkpoint/recovery, memory, recommendation, or frontend redesign scope.
- **GR-002**: `Run` remains the only formal execution mainline; `005` MUST NOT create a second execution path or shift business semantics back into historical workflow objects.
- **GR-003**: Routing explanations, events, and audit payloads MUST stay bounded and MUST NOT expose prompt text, provider responses, secrets, unrestricted local paths, or private runtime context.
- **GR-004**: The selector architecture should become more explainable, not less: selection reasons must be derivable from declared or fallback capability metadata rather than hidden platform-name preferences.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The main router no longer contains platform-name-specific domain score boosts for `meituan`, `taobao`, `weather`, `ctrip`, or equivalent platform branches in its primary scoring path.
- **SC-002**: `skills/default/meituan-travel` continues to auto-bind and execute successfully for the covered real local-life query path using declared capability metadata.
- **SC-003**: Targeted regression suites for `003` and `004` continue to pass after the routing refactor.
- **SC-004**: Deterministic tests demonstrate that an explicit-capability candidate can compete without receiving or losing score solely due to platform name.
- **SC-005**: Real validation confirms planner-backed create -> bind -> approve -> execute works without manual skill mutation and preserves bounded events, audit refs, and artifact behavior.
- **SC-006**: All new manifest/schema changes are additive; existing create/status/plan/events/audit/API/CLI consumers remain compatible.

## Assumptions

- The current repository still relies on `run.second_level_skill_id` as the correct existing run-owned binding point.
- `skills/default/meituan-travel` is the only guaranteed real-path skill that must be explicitly backfilled with capability metadata in this slice.
- Other legacy manifests may continue to rely on bounded fallback inference until later slices add richer capability declarations.
- Deterministic source-class tie-breaks are acceptable only after capability-based coverage has already been treated as equivalent.
- Real-scene validation can be performed from the repository's current API/CLI surfaces without introducing new frontend behavior.
