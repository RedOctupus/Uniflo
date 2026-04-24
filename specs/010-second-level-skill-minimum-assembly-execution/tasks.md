# Tasks: Second-level Skill Minimum Assembly / Execution

**Input**: Design documents from `/specs/010-second-level-skill-minimum-assembly-execution/`  
**Prerequisites**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/second-level-skill.md`, `quickstart.md`

## Phase 1: Setup

- [X] T001 Verify spec-kit feature pointer in `.specify/feature.json` and AGENTS plan pointer in `AGENTS.md`
- [X] T002 Create local second-level definition root documentation in `skills/README.md`

## Phase 2: Foundational

- [X] T003 [P] Add second-level skill schemas in `shared/schemas/second_level_skill.py`
- [X] T004 [P] Add second-level skill service skeleton in `modules/data_ingest/skill_registry/second_level_service.py`
- [X] T005 [P] Add focused schema and service tests in `tests/skill_library/test_second_level_skill.py`

## Phase 3: User Story 1 - Assemble a Formal Object (P1)

**Goal**: Assemble caller-declared runnable first-level skill refs into a persisted second-level definition.

**Independent Test**: `tests/skill_library/test_second_level_skill.py` validates schema, explicit single-ref assembly, explicit sequential three-ref assembly, P2-2 acquisition-result assembly, missing skill, non-runnable skill, and ref-count rejection.

- [X] T006 [US1] Implement definition id generation, persistence, and load helpers in `modules/data_ingest/skill_registry/second_level_service.py`
- [X] T007 [US1] Implement assembly validation for explicit first-level skill ids in `modules/data_ingest/skill_registry/second_level_service.py`
- [X] T008 [US1] Implement assembly from successful `SkillAcquisitionResult` in `modules/data_ingest/skill_registry/second_level_service.py`
- [X] T009 [US1] Add public API exports for assembly/load in `modules/data_ingest/public_api.py`
- [X] T009a [US1] Implement `explicit_sequential_first_level_skills` for the three-source validation path in `modules/data_ingest/skill_registry/second_level_service.py`

## Phase 4: User Story 2 - Execute Through Second-level Entry (P1)

**Goal**: Execute a second-level skill through a dedicated entrypoint that calls referenced first-level skills in declaration order.

**Independent Test**: `tests/skill_library/test_second_level_skill.py` executes the weather second-level skill and verifies first-level invocation plus bounded failure paths.

- [X] T010 [US2] Implement input contract validation and execution run creation in `modules/data_ingest/skill_registry/second_level_service.py`
- [X] T011 [US2] Implement first-level execution delegation through `SkillEngineExecuteTool` in `modules/data_ingest/skill_registry/second_level_service.py`
- [X] T012 [US2] Implement bounded execution failures in `modules/data_ingest/skill_registry/second_level_service.py`
- [X] T013 [US2] Add public API export for execution in `modules/data_ingest/public_api.py`

## Phase 5: User Story 3 - Artifact and Audit Relations (P2)

**Goal**: Persist queryable artifact and audit relation evidence for second-level execution.

**Independent Test**: `tests/skill_library/test_second_level_skill.py` queries artifact and relation refs after execution.

- [X] T014 [US3] Save result `ArtifactRef` records during execution in `modules/data_ingest/skill_registry/second_level_service.py`
- [X] T015 [US3] Save used first-level, used second-level, source, and produced-artifact `AuditRelationRef` records in `modules/data_ingest/skill_registry/second_level_service.py`
- [X] T016 [US3] Update execution result schema population in `modules/data_ingest/skill_registry/second_level_service.py`

## Phase 6: User Story 4 - Boundary, Runtime Tools, and Docs (P3)

**Goal**: Expose thin runtime tools and document that P2-3 does not implement retrieval, Market, Scheduler, asset lifecycle, or orchestration.

**Independent Test**: Runtime tool/import tests prove stable imports and no retrieval/orchestration behavior.

- [X] T017 [US4] Add `second_level_skill_assemble` and `second_level_skill_execute` tools in `modules/orchestration/runtime/tools/skill_registry.py`
- [X] T018 [US4] Register tool exports in `modules/orchestration/runtime/tools/__init__.py`
- [X] T019 [US4] Update `modules/data_ingest/skill_registry/__init__.py` lazy exports for the second-level service
- [X] T020 [US4] Add architecture doc `docs/architecture/second_level_skill_minimum_assembly_execution.md`
- [X] T021 [US4] Update roadmap docs and capability matrices under `docs/feature_requirements/roadmap/`
- [X] T022 [US4] Update `skills/README.md` with first-level vs second-level vs asset boundaries
- [X] T023 [US4] Update `specs/010-second-level-skill-minimum-assembly-execution/quickstart.md` with validation observations
- [X] T023a [US4] Update spec-kit docs for from-zero three-source real validation and explicit sequential policy

## Phase 7: Validation and Commit

- [X] T024 Run `.venv/bin/pytest tests/skill_library/test_second_level_skill.py -q`
- [X] T025 Run `.venv/bin/pytest tests/skill_library/test_skill_acquisition.py tests/skill_library/test_creation_framework.py -q`
- [X] T026 Run `.venv/bin/python -c "import modules.orchestration.runtime.tools.skill_registry; import apps.api.main; import modules.data_ingest.skill_registry.second_level_service"`
- [X] T027 Run `git status --short` and verify only P2-3 scoped changes remain
- [X] T028 Commit with message `feat(second-level-skill): add minimum assembly execution loop`
- [X] T029 Run from-zero real validation with preserved `skills/default`, cleared non-default skill pools, real LLM normalization, P2-2 local-only acquisition, P2-2 remote-only confirmed install, P2-1 direct creation, three-ref assembly, and second-level execution
- [X] T030 Commit three-source validation extension with message `feat(second-level-skill): support explicit sequential refs`

## Dependencies

- T003-T005 can run in parallel after setup.
- US1 blocks US2 and US3.
- US2 blocks US3.
- Runtime tools and docs can proceed after US1 service interfaces are stable.

## MVP

Complete through US2 for a runnable second-level object. US3 is required for final P2-3 acceptance because artifact/audit relations are explicit scope.
