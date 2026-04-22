# Feature Specification: Skill Selection and Run Binding

**Feature Branch**: `004-skill-selection-and-run-binding`  
**Created**: 2026-04-22  
**Status**: Draft  
**Input**: User description: "在 approve 执行桥接前，自动为 run 选择最合适的单一 skill，并完成 run 绑定；让 003 不再依赖人工手动设置 run.second_level_skill_id；支持从用户任务、planner 输出、normalized semantics、已有 run 上下文中推断单一 skill；当存在明确单一 skill 命中时，把该 skill 写入 run，并让后续 execution bridge 可直接复用；当不存在合适 skill、命中结果歧义、或当前任务不适合单一 skill 执行时，给出明确、可审计、可解释的失败或降级结果；保持 API / CLI / run-plan-event / audit 兼容性；为后续 P1 剩余切片保留边界，但不直接展开到多 skill 自动组装、完整 skill graph 编排、checkpoint/recovery、scheduler 或更大的 skill 生命周期治理。"

## Product Fit & Scope *(mandatory)*

**Uniflo Goal Alignment**: This slice strengthens Uniflo's P1 run-centric path by turning a confirmed plan from "approved and maybe manually pre-bound" into "approved with one already selected reusable skill binding that the run owns." It keeps `Run` as the single public execution mainline, makes skill reuse explicit and auditable before execution starts, and lets `003` bridge logic consume an already prepared run-owned binding instead of relying on manual mutation.

**Problem / Context**: `001-run-plan-event-backend-loop` established the run-plan-event control loop and introduced `run.second_level_skill_id` as an existing run-owned binding point, but did not automate how that binding is chosen. `002-real-model-backed-planner` improved plan quality and normalized semantics without deciding which single skill should own execution. `003-approved-plan-execution-bridge` then made `approve` enter a real execution bridge, but the current repository still depends on a pre-populated `run.second_level_skill_id` or a single `used_skills` fallback to make that bridge work. The largest remaining P1 gap is therefore not a new executor, but a run-owned selector that can bind one clear skill before the bridge starts.

**Why This Slice Now**: This is the most reasonable next P1 slice because the repository already has:

- a stable `Run`, `Plan`, `RunEvent`, and audit/query surface from `001`
- planner and normalized-semantics inputs from `002`
- an approve-to-execution bridge from `003` that already expects one bound skill
- a local skill manifest registry, a minimal skill router, and existing run storage for `second_level_skill_id`

Without this slice, `003` remains operationally incomplete because success still depends on out-of-band manual binding. Adding single-skill selection and run binding closes that gap while staying strictly inside the current P1 boundary.

**Relationship to `001-run-plan-event-backend-loop`**:

- `004` extends `001`'s run-plan-event contract by making skill selection part of the same run-owned lifecycle instead of a side mutation.
- `004` does not change the core meaning of `Run`, `Plan`, `RunEvent`, or the existing confirmation flow.
- `004` keeps API, CLI, timeline, and audit compatibility requirements from `001` as hard constraints.

**Relationship to `002-real-model-backed-planner`**:

- `004` consumes `002` outputs as selection inputs, especially normalized semantics, planner domain/resource hints, fallback markers, and plan structure.
- `004` must work for both `planner_mode=llm` and `planner_mode=rule_fallback`.
- `004` must not leak prompts, provider output, or planner internals into skill-selection surfaces.

**Relationship to `003-approved-plan-execution-bridge`**:

- `004` is an upstream dependency completion slice for `003`, not a replacement.
- `003` keeps owning approve-to-execution bridging and execution lifecycle semantics.
- `004` makes `003` stop depending on manual `run.second_level_skill_id` setup by guaranteeing that approve-path bridge entry receives either a valid bound single skill or an explicit, auditable selector result explaining why bridging should not proceed.

**Naming Note**: The requested name `skill-selection-and-run-binding` is accurate enough for this slice. A longer name such as `single-skill-selection-and-run-binding` would be more explicit, but the current name already matches the bounded goal while keeping the spec directory readable. The slice therefore keeps the requested `004-skill-selection-and-run-binding` name.

**In Scope**:

- Introduce one run-owned single-skill selection step before the `003` approve-to-execution bridge consumes a run.
- Derive the selection decision from the minimum available run-owned inputs: user task, normalized semantics, planner output, current plan shape, current plan version, and existing run context.
- Bind exactly one selected skill to `run.second_level_skill_id` when there is one clear executable match.
- Record additive run/event/audit information that explains what was selected, why it was selected, and which plan version the binding applies to.
- Produce explicit, auditable failure or degradation outcomes for `no_skill_match`, `ambiguous_skill_match`, and `unsupported_for_execution`.
- Keep `Run`, `Plan`, `RunEvent`, API, CLI, and audit response shapes compatible and additive only.
- Preserve a clean handoff so `003` can directly reuse the bound skill during approve-path execution bridging.

**Out of Scope**:

- Multi-skill automatic composition, skill chains, full skill graph planning, or step-by-step multi-skill orchestration.
- A new public execution mainline, or moving formal business semantics back under historical `workflow` naming.
- Market browse/install/governance expansion, Scheduler, checkpoint/recovery closure, Memory, Recommendation, feedback, self-learning, or full skill lifecycle governance.
- Complete frontend pages for selector visualization; existing frontend consumers may receive only additive compatible fields/events.
- Replacing the current planner, changing planner source semantics, or redesigning the `003` execution bridge into a broader runtime coordinator.
- Multi-agent coordination refactors or role-system rewrites.

**External References** *(required if inspired by another project)*:

- `001-run-plan-event-backend-loop` -> Extend -> Keep the run-plan-event loop authoritative and add selection as a run-owned pre-execution step.
- `002-real-model-backed-planner` -> Extend -> Reuse normalized semantics and planner outputs as selector inputs without changing planner responsibilities.
- `003-approved-plan-execution-bridge` -> Extend -> Supply the missing bound single skill that the approve bridge already needs.
- Roadmap and capability matrices -> Adapt -> Advance the P1 Skill/Asset reuse path while explicitly deferring Market, Scheduler, Memory, Recommendation, self-learning, and broader skill lifecycle work.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Bind One Skill Before Approval Bridge (Priority: P1)

As a user or developer reviewing a generated plan, I need the run to already know which single skill it will use when that is clearly inferable, so approval no longer depends on manual `run.second_level_skill_id` setup.

**Why this priority**: This is the minimum missing dependency that makes the `003` approve bridge operationally trustworthy in normal P1 flows.

**Independent Test**: Create a run, let planning finish, verify that the current run remains in confirmation state but receives one bound skill when there is a clear single executable match, then approve and confirm that the bridge reuses the stored binding without manual mutation.

**Acceptance Scenarios**:

1. **Given** a run with a current plan in `awaiting_confirmation` and selector inputs that point to one clear executable skill, **When** the selector runs, **Then** the system writes that skill into `run.second_level_skill_id` before the approve bridge starts.
2. **Given** a run with a successful bound skill, **When** the current plan is approved, **Then** the `003` execution bridge consumes the bound skill directly and does not require manual run mutation.
3. **Given** a replanned run that produces a new current plan version, **When** single-skill selection is recomputed, **Then** the previous binding is replaced or cleared according to the new plan-owned decision and remains traceable by plan version.

---

### User Story 2 - Explain Why Binding Failed or Degraded (Priority: P1)

As a user or developer inspecting a run before execution, I need explicit selector outcomes for no-match, ambiguous, and unsupported cases, so the system fails or degrades in a way that is understandable and auditable instead of silently falling through.

**Why this priority**: Without clear failure classes, `004` would only move the ambiguity from manual setup to hidden selector behavior.

**Independent Test**: Drive three independent cases where there is no suitable skill, multiple equally plausible skills, or the task is not suitable for single-skill execution, then verify the run stays queryable and the selector outcome is visible through additive events/audit information.

**Acceptance Scenarios**:

1. **Given** no executable manifest matches the run's task and semantics above the minimum selector threshold, **When** selection runs, **Then** the result is recorded as `no_skill_match` and the run remains unbound.
2. **Given** more than one executable skill remains materially tied after bounded ranking, **When** selection runs, **Then** the result is recorded as `ambiguous_skill_match`, the run remains unbound, and the explanation identifies the bounded competing candidates.
3. **Given** the task or plan shape clearly does not fit a single-skill execution path, **When** selection runs, **Then** the result is recorded as `unsupported_for_execution` and the run remains unbound without attempting implicit multi-skill assembly.

---

### User Story 3 - Keep Existing Contract Surfaces Compatible (Priority: P1)

As an existing API or CLI consumer of the run-plan-event path, I need single-skill selection and binding to show up only as additive behavior, so current create/status/plan/events/audit flows continue to work while exposing the new selector outcome.

**Why this priority**: Compatibility is a hard P1 requirement because this slice sits directly between completed planning work and the already-implemented approve bridge.

**Independent Test**: Re-run create/status/plan/events/audit API and CLI flows from `001` to `003`, verify top-level response envelopes remain compatible, and confirm selector state is exposed only through additive run fields, event types, or audit references.

**Acceptance Scenarios**:

1. **Given** an existing `POST /api/runs` consumer, **When** the run and plan are created, **Then** the response shape remains compatible even if an additive selected-skill outcome is now present.
2. **Given** an existing events or audit consumer, **When** selector events are appended, **Then** ordered timeline parsing still works for consumers that ignore unknown additive event types.
3. **Given** a planner result from either `llm` or `rule_fallback` mode, **When** selection runs, **Then** the selector outcome is compatible with the same approve/status/plan/events/audit surfaces already used by `003`.

### Edge Cases

- The run already has a manual `second_level_skill_id` and the selector must decide whether to preserve, replace, or invalidate it for the current plan version.
- Replan produces a new plan version after a previous successful binding.
- The current plan has unresolved `missing_info` or an obviously multi-resource shape that should block single-skill binding.
- A manifest is semantically relevant but inactive or non-executable.
- Two candidates score closely enough that silently picking one would be unstable.
- The local skill registry is available but temporarily empty.
- Selector reasoning contains paths, secrets, or provider-derived text that must not leak into events or audit payloads.
- Approve is requested after a failed selector result and the execution bridge must remain explainable rather than silently retrying unsupported behavior.

## Core Workflow *(mandatory)*

- **Trigger**: The system materializes or refreshes a current plan that is awaiting confirmation for a run, and the run is entering the pre-execution preparation phase before any approve-to-execution bridge attempt.
- **Main path**:
  1. Create or replan the run exactly as in `001` and `002`, producing a current plan in `awaiting_confirmation` while the run remains in `waiting_input/plan_build`.
  2. Invoke one run-owned single-skill selector for that current plan version before execution bridging begins.
  3. Build the minimum selector input from the run goal, normalized semantics, planner output or planner-derived plan hints, current plan summary/steps/risks, and bounded run context already available on the run.
  4. Read the current local skill manifest pool and rank only candidates that remain compatible with the current run-centric single-skill execution boundary.
  5. If exactly one candidate is clearly selected, write it to `run.second_level_skill_id`, persist bounded explanation metadata, and append additive selector success observability.
  6. If selection fails, do not write a bound skill; instead persist one explicit selector outcome: `no_skill_match`, `ambiguous_skill_match`, or `unsupported_for_execution`.
  7. Keep the run in confirmation state after selection so human approval semantics from `001` remain intact.
  8. When approval later occurs, `003` reuses the bound `run.second_level_skill_id` if present; if the latest selector result is unbound, the approve path returns or records the corresponding safe failure/degradation result instead of requiring manual mutation.
- **Affected modules**:
  - `modules/orchestration/run/` owns when selection happens in the run lifecycle and owns the binding handoff to the approve bridge.
  - `modules/business_logic/services/` owns selector scoring, bounded decision logic, and explanation generation.
  - `modules/data_ingest/public_api` and the skill registry remain the manifest source, not the owner of run-binding policy.
  - `modules/audit_trace/store/` persists additive run, event, and audit data only; it must not own selector business policy.
  - `shared/schemas/` may receive additive optional selector outcome fields or event enums only where needed for compatibility-safe observability.
  - API and CLI entrypoints remain thin compatibility surfaces, not selector policy owners.
- **Failure and partial-result behavior**:
  - Selection failure must be explicit and bounded, never silent.
  - `no_skill_match` means no single active executable skill satisfies the minimum selection bar.
  - `ambiguous_skill_match` means multiple active executable skills remain materially tied and the system refuses to pick one implicitly.
  - `unsupported_for_execution` means the task, semantics, or plan shape is not appropriate for the current P1 single-skill execution path, even if skills exist.
  - Payloads must remain privacy-safe and bounded; no prompt text, provider output, secrets, unrestricted paths, or raw runtime context may appear.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST perform single-skill automatic selection during the run lifecycle after a current plan is materialized in `awaiting_confirmation` and before the `003` approve-to-execution bridge attempts execution.
- **FR-002**: System MUST keep the run in the existing confirmation-gated lifecycle after selection; selector success MUST NOT itself start execution or bypass human approval.
- **FR-003**: System MUST place automatic selection and run binding policy under the run-owned orchestration boundary, not in API handlers, CLI wrappers, storage helpers, or skill-registry persistence code.
- **FR-004**: System MUST use the minimum selector input set of: user task or run goal, normalized semantics, planner output or equivalent planner-derived planning hints, current plan summary/steps/status/version, and existing bounded run context already attached to the run.
- **FR-005**: System MUST support both `planner_mode=llm` and `planner_mode=rule_fallback` plans without changing planner semantics or exposing planner internals.
- **FR-006**: System MUST evaluate only the current plan version for binding, and any binding or selector result MUST be traceable to that plan version.
- **FR-007**: System MUST write the selected skill to `run.second_level_skill_id` when there is one clear single executable match.
- **FR-008**: System MUST clear, replace, or preserve an existing run binding deterministically when a newer plan version or selector outcome supersedes the prior result.
- **FR-009**: System MUST record additive run/event/audit data for successful binding, including the selected skill id, the bound plan id/version, a bounded reason summary, and enough provenance to explain which selector inputs were used.
- **FR-010**: System MUST record additive run/event/audit data for failed binding, including one explicit failure class: `no_skill_match`, `ambiguous_skill_match`, or `unsupported_for_execution`.
- **FR-011**: System MUST define `no_skill_match` as the case where no active executable skill satisfies the minimum single-skill selection threshold for the current run and plan.
- **FR-012**: System MUST define `ambiguous_skill_match` as the case where two or more active executable skills remain materially tied after bounded ranking, such that implicit selection would be unstable or unexplained.
- **FR-013**: System MUST define `unsupported_for_execution` as the case where the current task, semantics, or plan shape does not fit the current P1 single-skill execution model, including cases that would require implicit multi-skill assembly or execution semantics outside the `003` bridge range.
- **FR-014**: System MUST keep selector explanations bounded and auditable, and MUST NOT expose prompt text, provider responses, unrestricted paths, secrets, stack traces, or raw runtime transcripts.
- **FR-015**: System MUST make selector success and failure queryable through the existing run-centric status/events/audit surfaces using additive optional fields or additive event types only.
- **FR-016**: System MUST let the `003` execution bridge reuse the bound `run.second_level_skill_id` directly when selection succeeded for the current plan version.
- **FR-017**: System MUST ensure that when no valid current binding exists, the approve path remains explicit and auditable instead of depending on manual run mutation.
- **FR-018**: System MUST remain scoped to one automatically selected skill per run-plan version and MUST NOT expand this slice into multi-skill automatic composition, graph orchestration, or full skill-chain planning.
- **FR-019**: System MUST preserve existing API, CLI, run-plan-event, and audit compatibility; any contract changes MUST be additive and optional for existing consumers.
- **FR-020**: System MUST preserve `Run` as the only formal execution mainline and MUST NOT rewrite new public semantics back into historical `workflow` business terminology.
- **FR-021**: System MUST preserve `003` as the owner of approve-to-execution bridging; `004` only prepares a bindable single skill and an auditable selector outcome before that bridge.
- **FR-022**: System MUST support deterministic tests for successful single-skill binding, `no_skill_match`, `ambiguous_skill_match`, `unsupported_for_execution`, and approve-path reuse of a previously bound skill.

### Key Entities *(include if feature involves data)*

- **Skill Selection Input**: The bounded run-owned input set used by the selector, including run goal, normalized semantics, planner hints, plan summary/steps/version, and existing run context.
- **Bound Skill Decision**: The selector outcome for one run and one current plan version. It is either a selected single skill or an explicit unbound failure class.
- **Run Skill Binding**: The run-owned persisted reference that writes the selected skill into `run.second_level_skill_id` for later execution reuse.
- **Selector Outcome**: The auditable success or failure record for the latest selection attempt, including success metadata or one of the three explicit failure classes.
- **Selector Explanation Summary**: A bounded explanation of why one candidate was selected or why binding failed, safe for events and audit surfaces.

### Governance Requirements *(include if applicable)*

- **GR-001**: This feature MUST remain inside `P1-Core Platform` and MUST NOT expand into Market, Scheduler, checkpoint/recovery closure, Memory, Recommendation, feedback, self-learning, or full frontend scope.
- **GR-002**: `Run` remains the sole formal execution mainline. Skill selection is preparation for a run-owned bridge, not a competing runtime mainline.
- **GR-003**: The slice MUST continue using the existing shared contracts and run-centric design boundary. Any new selector observability must fit additively into current run/event/audit structures.
- **GR-004**: The slice MUST preserve the `003` approve-to-execution bridge boundary instead of merging selection, execution, and broader orchestration into one larger subsystem.
- **GR-005**: The slice MUST stay limited to single-skill automatic selection and run binding. Multi-skill assembly, graph orchestration, and broader skill lifecycle governance remain deferred.
- **GR-006**: The slice MUST improve explainability and auditability without reintroducing public business semantics under historical `workflow` terminology.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In covered successful cases, runs with a clear single-skill match enter confirmation state with a persisted `run.second_level_skill_id` and no manual run mutation.
- **SC-002**: In covered approve-path tests, `003` can reuse the previously bound skill directly for 100% of successful single-skill cases.
- **SC-003**: Covered selector-failure tests always produce one explicit outcome among `no_skill_match`, `ambiguous_skill_match`, and `unsupported_for_execution`, with no silent unbound state.
- **SC-004**: Existing create/status/plan/events/audit API and CLI compatibility tests remain valid with only additive optional selector information present.
- **SC-005**: Covered selector events and audit outputs expose bounded explanations only and do not leak prompts, secrets, provider responses, unrestricted local paths, or raw runtime traces.
- **SC-006**: No acceptance test for this slice requires Market integration, Scheduler, checkpoint/recovery, Memory, Recommendation, self-learning, a full frontend page, or multi-skill orchestration.

## Assumptions

- `001`, `002`, and `003` are the current stable baseline and remain the compatibility target.
- The current repository's `run.second_level_skill_id` is the correct existing run-owned binding point for this slice.
- Local skill manifests are sufficiently available to support bounded ranking, even if some tasks end in explicit no-match or ambiguity results.
- The first acceptable selector uses repository-local semantics and manifest metadata only; it does not need online market search or runtime skill installation in this slice.
- A plan version change invalidates or supersedes earlier selector outcomes unless the implementation can prove the previous binding is still valid for the current plan version.
- Approve remains a human control step. Successful selection prepares execution but does not itself authorize execution.
- The P1 single-skill path is intentionally narrower than eventual platform ambition; tasks requiring implicit multi-skill orchestration should fail or degrade explicitly rather than silently expanding scope.
