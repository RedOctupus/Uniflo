# Tasks: Skill Capability-Driven Routing

**Input**: Design documents from `/specs/005-skill-capability-driven-routing/`  
**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/

**Constitution Gate**: `plan.md` confirms this slice stays inside the current P1 run-owned single-skill execution boundary. Tasks below must not expand into multi-skill assembly, scheduler/retry orchestration, checkpoint/recovery, memory/recommendation, frontend redesign, or a second execution mainline.

**Tests**: Tests are required by the accepted spec and plan. Each story includes concrete regression tasks plus real-scene verification.

**Organization**: Tasks are grouped by user story so each story remains independently understandable and verifiable.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (`US1`, `US2`, `US3`)
- Every task includes an exact file path

## Phase 1: Setup (Documentation And Feature Alignment)

**Purpose**: Lock the feature workspace onto `005` and keep the spec-kit/documentation context aligned before code changes begin.

- [X] T001 Verify `specs/005-skill-capability-driven-routing/spec.md`, `specs/005-skill-capability-driven-routing/plan.md`, `specs/005-skill-capability-driven-routing/research.md`, `specs/005-skill-capability-driven-routing/data-model.md`, `specs/005-skill-capability-driven-routing/contracts/api.md`, `specs/005-skill-capability-driven-routing/contracts/cli.md`, and `specs/005-skill-capability-driven-routing/quickstart.md` stay aligned with the current repository boundaries
- [X] T002 Confirm `AGENTS.md` points at `specs/005-skill-capability-driven-routing/plan.md` and keep `.specify/feature.json` aligned with `specs/005-skill-capability-driven-routing`

---

## Phase 2: Foundational (Blocking Schema And Routing Prerequisites)

**Purpose**: Introduce additive capability schema and routing primitives that block all later user-story work.

**⚠️ CRITICAL**: No user story work should begin until this phase is complete.

- [X] T003 Update `modules/data_ingest/skill_registry/models.py` to add the optional structured capability manifest model and extend `SkillManifest` additively without breaking legacy manifest loading
- [X] T004 [P] Update `shared/schemas/skill_manifest.py` and any manifest-export touchpoints under `modules/data_ingest/skill_registry/` to expose the additive capability schema through the existing shared contract surface
- [X] T005 [P] Backfill `skills/default/meituan-travel/manifest.json` with explicit declared capabilities for the current real local-life/travel execution path
- [X] T006 [P] Add manifest schema and loading regression coverage in `tests/skill_library/test_factory.py` and any directly affected skill-registry tests for explicit capability parsing plus legacy-manifest compatibility

**Checkpoint**: Capability schema exists, `meituan-travel` declares explicit capabilities, and legacy manifests still load.

---

## Phase 3: User Story 1 - Capability-Driven Binding For A Real Run (Priority: P1) 🎯 MVP

**Goal**: Ensure the create -> bind -> approve -> execute happy path works through manifest-declared capability metadata instead of platform-name heuristics.

**Independent Test**: Create a run for a covered real local-life query, verify the run auto-binds one skill at create time, approve the plan, and confirm the `003` bridge reuses the binding without manual mutation.

### Tests for User Story 1

- [X] T007 [P] [US1] Extend `tests/business_logic/test_run_skill_selector.py` to cover explicit capability matching, requested-resource coverage, executable-mode compatibility, and successful selection of `skills/default/meituan-travel`
- [X] T008 [P] [US1] Extend `tests/service/test_run_plan_actions.py` to verify create-path binding and approve-path reuse still work with capability-driven routing
- [X] T009 [P] [US1] Extend `tests/service/test_run_plan_api.py`, `tests/service/test_run_plan_cli.py`, and `tests/service/test_run_timeline_audit_api.py` to lock the capability-driven happy path and `003` execution reuse through existing transport surfaces

### Implementation for User Story 1

- [X] T010 [US1] Refactor `modules/business_logic/services/skill_router.py` to extract candidate coverage from explicit manifest capabilities first, derive bounded fallback capabilities only when needed, and remove platform-name branches from the main scoring path
- [X] T011 [US1] Update `modules/business_logic/models/skill_route.py` to carry the capability-derived coverage and deterministic rank metadata needed by the selector
- [X] T012 [US1] Update `modules/business_logic/services/run_skill_selector.py` so scope coverage and final selection rely on capability-derived supported resources instead of platform-derived scope

**Checkpoint**: The main real path binds through explicit capability metadata and still executes through `003` without manual skill assignment.

---

## Phase 4: User Story 2 - Fair Capability Competition Between Candidate Skills (Priority: P1)

**Goal**: Make routing fairer and more explainable when more than one candidate can cover the request.

**Independent Test**: Compare explicit-capability and fallback-derived candidates, plus same-coverage competitors, and verify ranking comes from capability coverage, explicit-vs-fallback precedence, and deterministic tie-break rules rather than platform-name favoritism.

### Tests for User Story 2

- [X] T013 [P] [US2] Extend `tests/business_logic/test_run_skill_selector.py` with controlled comparison manifests proving explicit capability metadata beats fallback-derived capability coverage
- [X] T014 [P] [US2] Extend `tests/business_logic/test_run_skill_selector.py` or add a focused router regression file under `tests/business_logic/` to prove non-`meituan` candidates with equivalent explicit capabilities can compete without platform-name penalties
- [X] T015 [P] [US2] Extend `tests/service/test_run_plan_actions.py` and `tests/service/test_run_plan_api.py` to verify deterministic source-class tie-break behavior and bounded selector outcomes remain stable across service/API layers

### Implementation for User Story 2

- [X] T016 [US2] Add a bounded compatibility inference helper in `modules/business_logic/services/skill_router.py` that maps legacy manifest fields into fallback capability profiles only when explicit capabilities are absent
- [X] T017 [US2] Update the candidate sort/tie-break path in `modules/business_logic/services/skill_router.py` to prefer explicit declarations, then broader requested coverage, then repository-default source class, then stable `skill_id`
- [X] T018 [US2] Update selector explanations in `modules/business_logic/services/run_skill_selector.py` and any related event payload builders under `modules/orchestration/run/skill_selector.py` so reasons remain bounded but capability-oriented

**Checkpoint**: Candidate competition is capability-driven, deterministic, and no longer depends on platform-name favoritism in the main routing path.

---

## Phase 5: User Story 3 - Safe Compatibility For Legacy Manifests (Priority: P2)

**Goal**: Preserve compatibility for manifests and existing run/audit/event behavior while routing moves to explicit capability metadata.

**Independent Test**: Run legacy-manifest selector and service cases plus audit/event regressions to verify existing contracts remain intact and undeclared manifests still participate through bounded fallback.

### Tests for User Story 3

- [X] T019 [P] [US3] Extend `tests/business_logic/test_run_skill_selector.py` to cover legacy manifests without `capabilities`, partial capability declarations, and continued `unsupported_for_execution` protection
- [X] T020 [P] [US3] Extend `tests/service/test_run_timeline_audit_api.py` and any touched privacy/audit tests to verify capability-driven explanations stay bounded and compatible
- [X] T021 [P] [US3] Extend `tests/skill_library/test_factory.py` and any touched manifest/registry tests so older manifests without capability declarations remain loadable and serializable

### Implementation for User Story 3

- [X] T022 [US3] Update `modules/business_logic/services/skill_router.py`, `modules/business_logic/services/run_skill_selector.py`, and any touched manifest-loading code to handle partial or missing capabilities without breaking selection or serialization
- [X] T023 [US3] Update `modules/orchestration/run/skill_selector.py` and any touched audit/event surfaces to keep selection success/failure visibility additive and privacy-safe while reflecting capability-driven reasons

**Checkpoint**: Legacy manifests still work through bounded fallback, and events/audit/API/CLI behavior remains compatible.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Finish validation, record follow-ups if needed, and close the slice with documentation and commit hygiene.

- [X] T024 [P] Update `specs/005-skill-capability-driven-routing/quickstart.md` if implementation or validation details drift from the planned verification flow
- [X] T025 Run the minimum regression gate from `specs/005-skill-capability-driven-routing/quickstart.md` and record the exact passing command set for `tests/business_logic/test_run_skill_selector.py`, `tests/service/test_run_plan_actions.py`, `tests/service/test_run_plan_api.py`, `tests/service/test_run_plan_cli.py`, `tests/service/test_run_timeline_audit_api.py`, and `tests/skill_library/test_factory.py`
- [X] T026 Perform real-scene validation through the actual planner-backed create -> bind -> approve -> execute path and record results in `specs/005-skill-capability-driven-routing/quickstart.md` or the final close-out summary
- [X] T027 If implementation leaves new architecture debt, add a follow-up doc under `docs/architecture/followups/` and update `docs/architecture/followups/README.md`
- [X] T028 Do final cleanup across touched files, mark completed tasks in `specs/005-skill-capability-driven-routing/tasks.md`, and prepare the slice for commit

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies
- **Foundational (Phase 2)**: Depends on Setup and blocks all user stories
- **US1 (Phase 3)**: Depends on Foundational and establishes the MVP happy path
- **US2 (Phase 4)**: Depends on US1 capability-driven routing being in place
- **US3 (Phase 5)**: Depends on US1 and US2 so compatibility behavior can be verified against the final routing model
- **Polish (Phase 6)**: Depends on all user stories being complete

### User Story Dependencies

- **US1**: Can start after Phase 2
- **US2**: Depends on US1
- **US3**: Depends on US1 and US2

### Parallel Opportunities

- T004, T005, and T006 can run in parallel after T003
- T007, T008, and T009 can run in parallel at the start of US1
- T013, T014, and T015 can run in parallel at the start of US2
- T019, T020, and T021 can run in parallel at the start of US3
- T024 and T027 can run in parallel late in the slice once implementation is stable

---

## Parallel Example: User Story 1

```bash
Task: "T007 [US1] Extend tests/business_logic/test_run_skill_selector.py"
Task: "T008 [US1] Extend tests/service/test_run_plan_actions.py"
Task: "T009 [US1] Extend tests/service/test_run_plan_api.py, tests/service/test_run_plan_cli.py, and tests/service/test_run_timeline_audit_api.py"
```

## Parallel Example: User Story 2

```bash
Task: "T013 [US2] Extend explicit-vs-fallback selector comparisons"
Task: "T014 [US2] Add focused fairness regression coverage"
Task: "T015 [US2] Verify deterministic tie-break behavior through service/API tests"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1
2. Complete Phase 2
3. Complete Phase 3
4. Validate the real happy path through create -> bind -> approve -> execute

### Incremental Delivery

1. Additive schema and manifest backfill
2. Capability-driven router and selector happy path
3. Fairness and tie-break hardening
4. Legacy-manifest compatibility hardening
5. Regression, real-scene validation, cleanup, and follow-up docs

### Minimal Completion Gate

- All foundational schema tasks complete
- Capability-driven happy path passes through `003`
- Fairness regressions prove routing is not platform-name-driven
- Legacy manifests still load and participate through bounded fallback
- Automated and real-scene validation complete

## Notes

- No task should introduce a second execution path or new public business object
- `platform` and `category` remain compatibility metadata, not the primary routing authority
- Compatibility-first tie-break rules are allowed only after capability equivalence is established
