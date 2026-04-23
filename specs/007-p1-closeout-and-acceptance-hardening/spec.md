# Feature Specification: P1 Closeout And Acceptance Hardening

**Feature Branch**: `007-p1-closeout-and-acceptance-hardening`  
**Created**: 2026-04-23  
**Status**: Draft  
**Input**: User description: "Treat `007-p1-closeout-and-acceptance-hardening` as the P1 closeout slice for `001`-`006`: do not add a new main feature, formalize what is already complete, harden acceptance and regression entrypoints, update roadmap/status/follow-up docs, run real planner-backed validation, and only make minimal code fixes if final regression or real-scene validation exposes an actual blocker."

## Product Fit & Scope *(mandatory)*

**Uniflo Goal Alignment**: This slice turns the existing `Run -> Plan -> auto bind -> approve -> execute -> checkpoint/recover` mainline from a set of completed feature slices into a formally accepted P1 platform baseline. It improves delivery confidence, repository truthfulness, and repeatable validation without opening a new product track.

**In Scope**:

- Generate the `007` spec-kit artifacts for P1 closeout.
- Produce one canonical P1 closeout / acceptance document in the main docs tree.
- Consolidate the exact automated regression gate for `001`-`006`.
- Consolidate the exact real-scene validation procedure for the current planner-backed mainline.
- Update roadmap, capability matrix, follow-up index, and related status wording so the repo clearly distinguishes shipped P1 scope from deferred follow-up work.
- Run the automated regression gate and real-scene validation.
- Fix only minimal acceptance blockers found during validation and add regression coverage for them.

**Out of Scope**:

- Any new primary execution capability beyond what `001`-`006` already shipped.
- A second execution mainline, alternate orchestration owner, or workflow-semantic rollback.
- Full chat/session/run unification.
- Multi-skill automatic orchestration.
- Scheduler, memory, recommendation, self-learning, or frontend redesign work.
- Broad cleanup of residual architecture issues that are already accepted as follow-up.

**External References** *(required if inspired by another project)*:

- `001-run-plan-event-backend-loop` -> Extend -> Treat its run-plan-event loop as the first accepted P1 baseline component.
- `002-real-model-backed-planner` -> Extend -> Keep the real planner and fallback boundary as part of the accepted mainline.
- `003-approved-plan-execution-bridge` -> Extend -> Keep one run-owned approve-to-execute entry and validate it as shipped.
- `004-skill-selection-and-run-binding` -> Extend -> Keep automatic single-skill binding as the accepted execution precondition.
- `005-skill-capability-driven-routing` -> Extend -> Keep capability-driven routing as the accepted binding path while deferring broader routing governance.
- `006-checkpoint-minimum-and-recovery-boundary` -> Extend -> Keep minimal checkpoint/recover semantics as the accepted P1 recovery boundary.
- Roadmap and capability matrices -> Adapt -> Mark the shipped P1 run-chain truthfully while keeping P2/P3 boundaries deferred.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Declare P1 Complete (Priority: P1)

As a maintainer or reviewer, I need the repository to state clearly what `001`-`006` completed and what P1 guarantees now, so the platform can be closed out without ambiguity.

**Why this priority**: Without an explicit closeout record, the code may be functional but the repository still presents an inconsistent or incomplete picture of platform status.

**Independent Test**: Read the new closeout document plus synchronized roadmap/follow-up docs and verify they consistently distinguish shipped P1 scope from deferred work.

**Acceptance Scenarios**:

1. **Given** the completed `001`-`006` slices, **When** a maintainer reads the new closeout record, **Then** they can identify what each slice delivered and why the combined mainline qualifies as P1 complete.
2. **Given** roadmap and matrix documents that previously contained outdated partial-status wording, **When** they are updated by this slice, **Then** they no longer materially contradict the current shipped run-chain behavior.
3. **Given** known residual issues, **When** the closeout content is reviewed, **Then** those issues are clearly listed as accepted follow-up rather than silently mixed into P1 scope.

---

### User Story 2 - Freeze Acceptance And Validation Entry Points (Priority: P1)

As a maintainer closing the slice, I need one explicit automated regression gate and one explicit real-scene validation flow, so P1 acceptance can be repeated and audited.

**Why this priority**: P1 closeout is not credible unless the acceptance path is concrete, repeatable, and tied to the real mainline rather than ad hoc checks.

**Independent Test**: Execute the documented regression gate and real-scene validation runbook and confirm they cover planner, binding, approval, execution, timeline/audit/privacy, checkpoint, and recovery behavior.

**Acceptance Scenarios**:

1. **Given** the `007` quickstart runbook, **When** the automated regression gate is executed, **Then** it covers the critical `001`-`006` mainline tests with one documented command set.
2. **Given** a real planner-capable environment, **When** the real-scene runbook is executed, **Then** it verifies create -> plan -> auto bind -> approve -> execute plus checkpoint and recover behavior on the same mainline.
3. **Given** acceptance documentation for P1, **When** a reviewer reads it, **Then** they can identify the exact evidence required to declare P1 complete.

---

### User Story 3 - Fix Only Acceptance Blockers (Priority: P2)

As a maintainer running final validation, I need any newly discovered regressions to be fixed minimally and covered by regression tests, so closeout hardens the current P1 chain without expanding scope.

**Why this priority**: The closeout slice should raise confidence in the shipped path, but only by correcting real blockers rather than reopening broader design work.

**Independent Test**: If automated or real-scene validation finds a blocker, apply the smallest viable fix, add or tighten a regression test, rerun the affected tests, and rerun the full closeout gate.

**Acceptance Scenarios**:

1. **Given** the regression gate passes without failures, **When** the slice is reviewed, **Then** no code changes are required beyond documentation and spec-kit artifacts.
2. **Given** a final validation failure on the existing mainline, **When** the issue is fixed in this slice, **Then** the change is limited to the current chain owners and is protected by regression coverage.
3. **Given** a newly discovered issue that is broader than minimal acceptance hardening, **When** it is triaged during `007`, **Then** it is documented under `docs/architecture/followups/` instead of being expanded in-place.

### Edge Cases

- What happens when historical roadmap or status documents still describe `Run`, `RunEvent`, or checkpoint capabilities as incomplete even though the current shipped P1 path exists?
- How does the slice behave when automated regression passes but real-scene validation is blocked by missing runtime secrets or unavailable local environment dependencies?
- What happens when real-scene validation reveals a bug whose proper fix would require a broader routing, scheduler, or architecture redesign?
- How does the closeout record distinguish accepted residual follow-up from truly missing P1 functionality?

## Core Workflow *(mandatory)*

Describe the primary workflow, state transitions, and affected modules in
Uniflo terms. Include data sources, Skill / Agent orchestration, sharing,
provenance, privacy, desensitization, permission, and audit behavior when
applicable.

- **Trigger**: A maintainer starts `007` to close out P1 after `001`-`006` have already delivered the main run chain.
- **Main path**:
  1. Create `007` spec-kit artifacts in sequence: spec, plan, tasks, implement.
  2. Review each artifact for scope control, acceptance completeness, and explicit follow-up boundaries before moving to the next artifact.
  3. Add or update repository documents so P1 completion, acceptance, and deferred scope are stated consistently.
  4. Run the fixed regression gate covering planner, binding, approve/execute, audit/privacy, checkpoint, and recovery.
  5. Run real-scene validation on the planner-backed path and capture evidence for planner mode, auto-binding, execution, checkpoints, and recovery.
  6. If validation reveals a real blocker in the current mainline, apply the smallest viable fix in the existing chain owner modules, add regression coverage, and rerun validation.
  7. Update follow-up docs for anything discovered that is real but still outside `007` scope.
- **Affected modules**:
  - `specs/007-p1-closeout-and-acceptance-hardening/`
  - `docs/architecture/`
  - `docs/architecture/followups/`
  - `docs/feature_requirements/roadmap/`
  - `AGENTS.md`
  - Existing run-chain modules only if a minimal acceptance blocker is found in `modules/orchestration/run/`, `modules/business_logic/services/`, `modules/audit_trace/store/`, or `shared/schemas/`
- **Failure and partial-result behavior**:
  - If automated regression fails, the failure must be triaged into either a minimal fix or a documented blocker.
  - If real-scene validation cannot run because required secrets or runtime dependencies are unavailable, the limitation must be stated explicitly and P1 must not be declared fully closed.
  - If a discovered issue exceeds minimal hardening scope, it must be recorded as follow-up instead of triggering a broad redesign.
  - Closeout records, events, audit references, and acceptance notes must remain privacy-safe and must not include secrets, prompts, or raw provider payloads.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST create `specs/007-p1-closeout-and-acceptance-hardening/` with `spec.md`, `plan.md`, `tasks.md`, and supporting spec-kit artifacts.
- **FR-002**: System MUST keep `007` explicitly scoped to P1 closeout, acceptance hardening, documentation synchronization, and minimal blocker correction only.
- **FR-003**: System MUST produce one canonical P1 closeout record in the main docs tree that summarizes what `001`-`006` delivered.
- **FR-004**: The closeout record MUST explicitly separate `P1 complete now`, `accepted residual follow-ups`, and `explicitly not part of P1`.
- **FR-005**: System MUST define one documented automated regression gate for the `001`-`006` mainline and record the exact command set used during closeout.
- **FR-006**: System MUST define one documented real-scene validation flow for the current planner-backed mainline and record the exact success criteria.
- **FR-007**: The automated regression gate MUST include planner, skill selection/binding, approve/execute, audit/timeline/privacy, checkpoint, and recovery coverage.
- **FR-008**: The real-scene validation record MUST capture planner-backed create, auto-binding of `skills/default/meituan-travel`, approve-to-execute success, checkpoint visibility, and recovery success.
- **FR-009**: System MUST update roadmap and capability/status documentation so the current shipped P1 run chain is described consistently with repository truth.
- **FR-010**: System MUST update the follow-up index when new deferred items are discovered during closeout.
- **FR-011**: System MUST NOT introduce a second execution mainline, scheduler semantics, multi-skill orchestration, chat/session/run full unification, memory, recommendation, or frontend redesign in this slice.
- **FR-012**: If final validation exposes a mainline blocker, system MUST limit any code changes to the existing run-chain owner modules and keep the fix minimal.
- **FR-013**: Any blocker fix introduced by `007` MUST be covered by a new or tightened automated regression test.
- **FR-014**: Issues discovered during closeout that require broader scope than minimal hardening MUST be recorded as follow-up rather than implemented in `007`.
- **FR-015**: `AGENTS.md` MUST point to the active `007` plan after the planning step.
- **FR-016**: System MUST end the slice with a repository state that can support an explicit claim that P1 is complete, unless real-scene validation is blocked by unavailable environment prerequisites.

### Key Entities *(include if feature involves data)*

- **P1 Closeout Record**: The canonical document that states what `001`-`006` shipped, what P1 guarantees now, and what remains deferred.
- **Acceptance Runbook**: The executable documentation that defines the automated regression gate and the real-scene validation sequence for the P1 mainline.
- **Residual Follow-up Item**: A known issue or deferred improvement that has been accepted as post-P1 scope and documented accordingly.
- **Acceptance Blocker Fix**: A minimal code/test correction applied only when final validation exposes a real regression in the current mainline.

### Governance Requirements *(include if applicable)*

- **GR-001**: This slice MUST remain inside `P1-Core Platform` closeout scope and MUST NOT absorb P2 or P3 roadmap work.
- **GR-002**: `Run` remains the only public execution mainline; no alternative execution semantics may be introduced during closeout.
- **GR-003**: Validation evidence, documentation, and any additive code changes MUST preserve existing privacy boundaries and MUST NOT expose secrets, prompts, raw provider responses, or unrestricted local paths.
- **GR-004**: Follow-up documentation MUST remain the mechanism for broader deferred work instead of informal TODOs or undocumented omissions.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The repository contains complete `007` spec-kit artifacts and a canonical P1 closeout document that clearly summarizes `001`-`006`.
- **SC-002**: Roadmap, capability matrix, and follow-up index wording no longer materially contradict the current shipped P1 run chain.
- **SC-003**: The documented automated regression gate for `001`-`006` passes in the closeout branch after any required minimal fixes.
- **SC-004**: Real-scene validation confirms a planner-backed run uses `planner_mode=llm`, auto-binds `skills/default/meituan-travel`, approves and executes successfully, exposes checkpoints, and completes controlled recovery on the same mainline.
- **SC-005**: Any validation failure discovered during `007` is either fixed with regression coverage or recorded as an explicit follow-up item with no silent scope drift.
- **SC-006**: The final closeout summary can state, with direct supporting evidence, why P1 is complete and what is intentionally deferred.

## Assumptions

- `specs/007-p1-closeout-and-acceptance-hardening/` is the correct next sequential feature directory.
- `001`-`006` already provide the functional mainline and `007` is primarily a closeout, validation, and documentation slice.
- The canonical closeout record should live in the main docs tree, while `specs/007.../quickstart.md` remains the operational validation runbook.
- Existing tests already cover most of the current mainline, so `007` should usually need documentation work and only occasional minimal bug fixes.
- Real-scene validation depends on a local environment that can run the real planner and the `meituan-travel` path; if those prerequisites are unavailable, the limitation must be reported explicitly.
