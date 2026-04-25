# Tasks: P2-11 LLM-Agent Dialog + Tool Argument Policy

**Input**: Design documents from `/specs/025-llm-agent-policy/`  
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/  
**Tests**: Required by feature specification.

## Phase 1: Setup

- [X] T001 Verify current branch, dirty working tree scope, existing validation artifacts, and P2-10 baseline status in repository root
- [X] T002 [P] Inspect current dialog and parameter helpers in modules/orchestration/api/chat_service.py
- [X] T003 [P] Inspect current tool argument normalization and data-ingest behavior in modules/orchestration/skill_runtime/input_normalization.py and modules/orchestration/runtime/tools/data_ingest_fetch.py
- [X] T004 [P] Inspect acquisition, auto-compose, and remote command verification mapping in modules/skill_lifecycle/skill_registry/acquisition_service.py, modules/skill_lifecycle/skill_registry/auto_composition_service.py, and modules/skill_lifecycle/skill_registry/usability.py
- [X] T005 [P] Inspect trigger parsing and inherited input handling in modules/orchestration/api/chat_service.py and modules/task_triggers/service.py

---

## Phase 2: Foundational

- [X] T006 Add shared LLM-agent policy schemas in shared/schemas/llm_agent_policy.py
- [X] T007 Export policy schemas from shared/schemas/__init__.py
- [X] T008 Add policy service and LLM/fallback validation helpers in modules/orchestration/skill_runtime/llm_agent_policy.py
- [X] T009 Add policy evidence metadata adapters in modules/orchestration/skill_runtime/llm_agent_policy.py
- [X] T010 Add deterministic test fake hooks for policy service in modules/orchestration/skill_runtime/llm_agent_policy.py

---

## Phase 3: User Story 1 - Safe Dialog Policy For Pending States (Priority: P1)

**Goal**: Pending-state replies are interpreted by policy and allowed-action guardrails; ambiguous replies never advance mutation.

**Independent Test**: Pending candidate, parameter, remote, dependency, post-execution, and trigger states accept only state-appropriate explicit decisions.

### Tests for User Story 1

- [X] T011 [P] [US1] Add dialog policy schema and invalid-output tests in tests/service/test_chat_natural_language_continuation.py
- [X] T012 [P] [US1] Add ambiguous remote/dependency/trigger non-advance tests in tests/service/test_chat_natural_language_continuation.py
- [X] T013 [P] [US1] Add natural-language save/end/adjust/modify tests in tests/service/test_chat_natural_language_continuation.py

### Implementation for User Story 1

- [X] T014 [US1] Migrate _classify_dialog_intent to the policy service in modules/orchestration/api/chat_service.py
- [X] T015 [US1] Apply allowed-action and safety-block evidence to candidate/input/parameter pending handling in modules/orchestration/api/chat_service.py
- [X] T016 [US1] Apply allowed-action and safety-block evidence to remote/dependency pending handling in modules/orchestration/api/chat_service.py
- [X] T017 [US1] Apply policy decisions to post-execution review and trigger confirmation in modules/orchestration/api/chat_service.py

---

## Phase 4: User Story 2 - LLM-Agent Tool Arguments And Skill Inputs (Priority: P1)

**Goal**: Natural-language parameters map to Skill/tool/provider inputs without requiring internal parameter names or fixed phrases.

**Independent Test**: First-level, second-level, data-ingest, acquisition, auto-compose, and trigger inputs map with field-source evidence or ask for missing fields.

### Tests for User Story 2

- [X] T018 [P] [US2] Add no-query-format and mixed-language parameter mapping tests in tests/service/test_chat_natural_language_continuation.py
- [X] T019 [P] [US2] Add data_ingest_fetch policy mapping tests in tests/service/test_data_ingest_fetch_tool.py
- [X] T020 [P] [US2] Add acquisition and auto-compose verification input mapping tests in tests/skill_library/test_skill_acquisition.py and tests/skill_library/test_auto_composition.py
- [X] T021 [P] [US2] Add trigger input mapping and confirmation tests in tests/service/test_chat_natural_language_continuation.py

### Implementation for User Story 2

- [X] T022 [US2] Migrate _extract_parameters and input collection to tool argument policy in modules/orchestration/api/chat_service.py
- [X] T023 [US2] Replace skill_runtime normalize_tool_args_with_llm with policy service calls in modules/orchestration/skill_runtime/input_normalization.py
- [X] T024 [US2] Apply policy mapping to data_ingest_fetch arguments and metadata in modules/orchestration/runtime/tools/data_ingest_fetch.py
- [X] T025 [US2] Apply policy mapping to acquisition verification inputs in modules/skill_lifecycle/skill_registry/acquisition_service.py
- [X] T026 [US2] Apply policy mapping to auto-compose validation inputs in modules/skill_lifecycle/skill_registry/auto_composition_service.py
- [X] T027 [US2] Apply policy mapping to trigger create/control and inherited input overrides in modules/orchestration/api/chat_service.py

---

## Phase 5: User Story 3 - Guarded Provider And Command Mapping (Priority: P1)

**Goal**: Provider/tool execution fails honestly when mapped args or outputs violate schema, safety, provider, or command contracts.

**Independent Test**: Invalid policy output and unsafe provider/command output return structured failure, waiting input, or guardrail fallback.

### Tests for User Story 3

- [X] T028 [P] [US3] Add invalid JSON, low confidence, schema mismatch, and timeout tests in tests/service/test_chat_natural_language_continuation.py
- [X] T029 [P] [US3] Add provider empty/wrong-location/mock/demo/placeholder output tests in tests/service/test_data_ingest_fetch_tool.py and tests/data_ingest/test_service.py
- [X] T030 [P] [US3] Add remote command placeholder mapping and unresolved-placeholder tests in tests/skill_library/test_skill_acquisition.py

### Implementation for User Story 3

- [X] T031 [US3] Add provider/tool contract safety blocks to policy service in modules/orchestration/skill_runtime/llm_agent_policy.py
- [X] T032 [US3] Preserve provider output honesty and policy evidence in modules/orchestration/api/chat_service.py
- [X] T033 [US3] Apply policy placeholder mapping and unresolved-placeholder blockers in modules/skill_lifecycle/skill_registry/usability.py
- [X] T034 [US3] Ensure data_ingest_fetch does not report unsafe provider output as success in modules/orchestration/runtime/tools/data_ingest_fetch.py

---

## Phase 6: User Story 4 - Mainline Regression And Evidence Closeout (Priority: P2)

**Goal**: P2-1 through P2-10 remain compatible and validation reports distinguish LLM-agent decisions from guardrail fallback.

**Independent Test**: Regression and real validation cover chat-only, first-level, second-level/P2-5 fallback, save/adjust, triggers, remote/dependency safety, and cleanup.

### Tests for User Story 4

- [X] T035 [P] [US4] Add policy evidence regression assertions in tests/service/test_chat_natural_language_continuation.py
- [X] T036 [P] [US4] Add P2-10 remote/dependency regression assertions in tests/skill_library/test_skill_acquisition.py and tests/service/test_chat_natural_language_continuation.py

### Implementation for User Story 4

- [X] T037 [US4] Update specs/025-llm-agent-policy/quickstart.md with final automated and real validation commands
- [X] T038 [US4] Update docs/feature_requirements P2 status and task lists for P2-11 completion boundaries
- [X] T039 [US4] Update docs/architecture/followups dialog and hardcoding follow-up status for P2-11 outcome
- [X] T040 [US4] Add validation report in specs/025-llm-agent-policy/validation-report.md

---

## Phase 7: Validation And Cleanup

- [X] T041 Run required automated pytest commands from specs/025-llm-agent-policy/quickstart.md
- [X] T042 Run real `.env` API/LLM/provider validation through `/api/chat`
- [X] T043 Clean validation-created user Skills, second-level Skills, personal assets, triggers, logs, and runtime artifacts
- [X] T044 Run git diff --check and final staged-scope review

---

## Dependencies & Execution Order

- Phase 1 before all implementation work.
- Phase 2 before user stories.
- US1, US2, and US3 are all P1; implement US1 first because mutation gates protect later mapping work.
- US2 depends on foundational policy contracts.
- US3 depends on US2 mapping surfaces and foundational safety-block contracts.
- US4 depends on US1-US3.
- Validation and cleanup run after implementation and docs.

## Parallel Opportunities

- T002 through T005 can run in parallel.
- T011 through T013 can be prepared in parallel.
- T018 through T021 can be prepared in parallel.
- T028 through T030 can be prepared in parallel.
- T035 and T036 can be prepared in parallel.
- Documentation tasks T037 through T040 can be drafted after implementation stabilizes.

## Implementation Strategy

1. Establish policy schemas and service.
2. Migrate dialog gates before argument mapping.
3. Migrate tool/provider/trigger/acquisition/remote command mapping.
4. Add provider and command safety blocks.
5. Run automated validation.
6. Run real validation with `.env`, clean artifacts, and commit using `speckit-git-commit`.
