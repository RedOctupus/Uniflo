# Tasks: P2-4A Skill Lifecycle Module Boundary Refactor

**Input**: Design documents from `/specs/012-skill-lifecycle-boundary/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

**Constitution Gate**: plan.md confirms product positioning, reference boundary, implementation readiness, incremental delivery, and validation gates.

**Tests**: Required by the feature specification for P2-1/P2-2/P2-3 regressions, compatibility, data_ingest regressions, startup imports, and real-environment attempts.

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Establish the new module shell and spec-kit documentation baseline.

- [X] T001 Create `modules/skill_lifecycle/` package shell with `README.md`, `__init__.py`, `public_api.py`, `providers/`, and `skill_registry/`
- [X] T002 [P] Add `specs/012-skill-lifecycle-boundary/` design artifacts and ensure `AGENTS.md` points to `specs/012-skill-lifecycle-boundary/plan.md`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Move ownership without changing behavior; this blocks all user stories.

- [X] T003 Move skill lifecycle implementation from `modules/data_ingest/skill_registry/` into `modules/skill_lifecycle/skill_registry/`
- [X] T004 Move SkillsMP provider client from `modules/data_ingest/providers/skillsmp_client.py` into `modules/skill_lifecycle/providers/skillsmp_client.py`
- [X] T005 Rewrite moved implementation imports from `modules.data_ingest.skill_registry` and `modules.data_ingest.providers` to `modules.skill_lifecycle`
- [X] T006 Update shared skill schemas in `shared/schemas/skill_manifest.py` and `shared/schemas/skill_creation.py` so they do not import `modules.data_ingest.skill_registry`

**Checkpoint**: New implementation module exists and shared contracts no longer reverse-import data_ingest skill internals.

---

## Phase 3: User Story 1 - Maintain Existing Skill Flows (Priority: P1)

**Goal**: Existing P2-1, P2-2, and P2-3 behavior continues after the boundary refactor.

**Independent Test**: Run P2-1/P2-2/P2-3 tests plus old-entry import checks.

### Tests for User Story 1

- [X] T007 [P] [US1] Update P2-1 creation tests in `tests/skill_library/test_creation_framework.py` for new implementation path while preserving behavior assertions
- [X] T008 [P] [US1] Update P2-2 acquisition/source tests in `tests/skill_library/test_skill_acquisition.py` and `tests/skill_library/test_skill_sources.py` for new implementation path while preserving behavior assertions
- [X] T009 [P] [US1] Update P2-3 second-level tests in `tests/skill_library/test_second_level_skill.py` for new implementation path while preserving behavior assertions

### Implementation for User Story 1

- [X] T010 [US1] Implement `modules/skill_lifecycle/public_api.py` entries for registry, creation, acquisition, and second-level lifecycle operations
- [X] T011 [US1] Ensure `modules/skill_lifecycle/skill_registry/__init__.py` exports existing registry/factory/service names
- [X] T012 [US1] Verify P2-1/P2-2/P2-3 services still use existing skill storage paths under `skills/`

**Checkpoint**: Existing skill flows are functional through the new module.

---

## Phase 4: User Story 2 - Use New Skill Lifecycle Boundary (Priority: P2)

**Goal**: New and orchestration callers use `modules.skill_lifecycle.public_api` as the recommended lifecycle boundary.

**Independent Test**: Import and call new public API without relying on data_ingest skill internals.

### Tests for User Story 2

- [X] T013 [P] [US2] Add import coverage for `modules.skill_lifecycle.public_api` in `tests/service/test_api_startup_import.py`
- [X] T014 [P] [US2] Add or update public API boundary tests in `tests/skill_library/` to cover recommended lifecycle entries

### Implementation for User Story 2

- [X] T015 [US2] Update `modules/orchestration/runtime/tools/skill_registry.py` to import skill lifecycle functions from `modules.skill_lifecycle.public_api`
- [X] T016 [US2] Update docs in `docs/architecture/module_ownership.md` and `docs/architecture/module_public_interfaces.md` to describe `skill_lifecycle` ownership
- [X] T017 [US2] Update `modules/skill_lifecycle/README.md` with responsibilities, public entries, non-goals, and validation commands

**Checkpoint**: Runtime tools and docs prefer the new lifecycle boundary.

---

## Phase 5: User Story 3 - Preserve Compatibility During Migration (Priority: P3)

**Goal**: Old data_ingest entrypoints still work as forwarding compatibility surfaces.

**Independent Test**: Old imports succeed and resolve to the migrated implementation without startup cycles.

### Tests for User Story 3

- [X] T018 [P] [US3] Add compatibility import tests for `modules.data_ingest` and `modules.data_ingest.skill_registry` in `tests/service/test_api_startup_import.py`
- [X] T019 [P] [US3] Add compatibility behavior tests for old public API forwarding in `tests/skill_library/`

### Implementation for User Story 3

- [X] T020 [US3] Convert `modules/data_ingest/skill_registry/` modules into thin forwarding shims to `modules.skill_lifecycle.skill_registry`
- [X] T021 [US3] Update `modules/data_ingest/public_api.py` and `modules/data_ingest/__init__.py` so lifecycle helpers forward to `modules.skill_lifecycle.public_api`
- [X] T022 [US3] Update `modules/data_ingest/README.md` to remove lifecycle ownership and document compatibility forwarding

**Checkpoint**: Old entrypoints remain available and documented as compatibility paths.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Validation, real-environment evidence, and staging hygiene.

- [X] T023 Run automated skill lifecycle regressions: `.venv/bin/pytest tests/skill_library/test_creation_framework.py tests/skill_library/test_skill_acquisition.py tests/skill_library/test_skill_sources.py tests/skill_library/test_second_level_skill.py -q`
- [X] T024 Run automated data_ingest and startup regressions: `.venv/bin/pytest tests/data_ingest/test_service.py tests/service/test_data_ingest_fetch_tool.py tests/service/test_api_startup_import.py -q`
- [X] T025 Run import check: `.venv/bin/python -c "import modules.skill_lifecycle.public_api; import modules.data_ingest; import modules.orchestration.runtime.tools.skill_registry; import apps.api.main"`
- [X] T026 Attempt real LLM P2-2 natural-language acquisition validation and record pass/blocker details in final report
- [X] T027 Attempt real SkillsMP remote search/install validation using `.env` credentials and record pass/blocker details in final report
- [X] T028 Verify no generated `__pycache__`, logs, workspace artifacts, validation artifacts, or runtime outputs are staged
- [X] T029 Run `speckit-analyze` and resolve any critical/high artifact inconsistencies before implementation completion
- [X] T030 Commit final changes using `speckit-git-commit` with message `feat(skill-lifecycle): split skill lifecycle module boundary`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies.
- **Foundational (Phase 2)**: Depends on Setup completion and blocks all user stories.
- **User Story 1 (P1)**: Depends on Foundational completion.
- **User Story 2 (P2)**: Depends on Foundational completion and can proceed after the new API exists.
- **User Story 3 (P3)**: Depends on Foundational completion and should follow the new API surface.
- **Polish (Phase 6)**: Depends on all selected user stories.

### Parallel Opportunities

- T002 can run independently from module shell work.
- T007, T008, and T009 can be updated in parallel once imports settle.
- T013 and T014 can be done in parallel.
- T018 and T019 can be done in parallel.

## Implementation Strategy

### MVP First

1. Complete T001-T006 to establish the boundary.
2. Complete US1 tasks T007-T012 to prove existing flows survive.
3. Run targeted P2-1/P2-2/P2-3 tests.

### Incremental Delivery

1. Extract implementation ownership.
2. Point orchestration and docs to the new public API.
3. Add compatibility shims and compatibility tests.
4. Run automated and real-environment validation.

## Notes

- Do not implement personal space, Market, Scheduler, full second-level retrieval, auto orchestration, memory, recommendation, or P1 mainline rewrite.
- Do not stage generated caches or runtime artifacts.
