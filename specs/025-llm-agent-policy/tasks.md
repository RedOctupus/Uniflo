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

## Phase 8: P2-11 Closeout Bugfix - Unified First-Level Skill Policy Path

**Goal**: Remove residual `/api/chat` weather-specific first-level shortcut and make first-level execution and missing second-level capability handling fully policy/evidence driven.

**Independent Test**: Weather and non-weather first-level requests both enter P2-2 acquisition and generic Skill execution; complex second-level missing capabilities return recoverable pending options instead of terminal failure.

### Tests for Closeout

- [X] T045 [P] Add first-level weather no-shortcut acquisition/execution test in tests/service/test_chat_natural_language_continuation.py
- [X] T046 [P] Add generic non-weather/default Skill first-level acquisition/execution evidence test in tests/service/test_chat_natural_language_continuation.py
- [X] T047 [P] Add recoverable second-level missing-capability pending test in tests/service/test_chat_natural_language_continuation.py
- [X] T048 [P] Add evidence coverage assertions for chat-only, first-level pending, P2-5 fallback failure, and trigger clarification in tests/service/test_chat_natural_language_continuation.py

### Implementation for Closeout

- [X] T049 Remove or demote weather-specific `/api/chat` first-level shortcut in modules/orchestration/api/chat_service.py
- [X] T050 Add generic first-level post-acquisition execution helper in modules/orchestration/api/chat_service.py
- [X] T051 Apply LLM-agent policy normalization to generic first-level execution inputs in modules/orchestration/api/chat_service.py
- [X] T052 Add structured first-level acquisition/execution/policy evidence metadata in modules/orchestration/api/chat_service.py
- [X] T053 Add recoverable pending handling for P2-5 missing first-level capabilities in modules/orchestration/api/chat_service.py
- [X] T054 Preserve remote/dependency confirmation semantics and ambiguous-reply blocks for unified first-level execution in modules/orchestration/api/chat_service.py
- [X] T055 Update specs/025-llm-agent-policy/quickstart.md and specs/025-llm-agent-policy/validation-report.md for closeout validation evidence
- [X] T056 Update docs/architecture/followups/README.md if closeout status or residual risks change

### Validation for Closeout

- [X] T057 Run required automated pytest commands from specs/025-llm-agent-policy/quickstart.md
- [X] T058 Run real `.env` API/LLM/provider validation through `/api/chat` for chat-only, first-level weather, first-level local-life/travel, complex second-level pending, trigger clarification, and cleanup
- [X] T059 Clean validation-created user Skills, second-level Skills, personal assets, triggers, logs, and runtime artifacts
- [X] T060 Run git diff --check and final staged-scope review

---

## Dependencies & Execution Order

- Phase 1 before all implementation work.
- Phase 2 before user stories.
- US1, US2, and US3 are all P1; implement US1 first because mutation gates protect later mapping work.
- US2 depends on foundational policy contracts.
- US3 depends on US2 mapping surfaces and foundational safety-block contracts.
- US4 depends on US1-US3.
- Phase 8 closeout runs after the original P2-11 implementation and before final commit.
- Phase 9 closeout continuation runs after Phase 8 and fixes clean-env validation blockers before final commit.
- Phase 10 closeout continuation runs after Phase 9 and fixes remote command placeholder mapping, route boundary, and real missing-capability recovery validation before final commit.
- Phase 11 final closeout runs after Phase 10 and fixes the remaining remote SkillsMP command placeholder LLM-agent main-path evidence blocker before final commit.
- Validation and cleanup run after implementation and docs.

## Parallel Opportunities

- T002 through T005 can run in parallel.
- T011 through T013 can be prepared in parallel.
- T018 through T021 can be prepared in parallel.
- T028 through T030 can be prepared in parallel.
- T035 and T036 can be prepared in parallel.
- Documentation tasks T037 through T040 can be drafted after implementation stabilizes.
- Phase 9 tests T061 through T064 can be prepared in parallel before implementation.
- Phase 10 tests T074 through T078 can be prepared in parallel before implementation.
- Phase 11 tests T089 through T092 can be prepared in parallel before implementation.
- Phase 12 tests T103 through T110 can be prepared in parallel before implementation.

## Implementation Strategy

1. Establish policy schemas and service.
2. Migrate dialog gates before argument mapping.
3. Migrate tool/provider/trigger/acquisition/remote command mapping.
4. Add provider and command safety blocks.
5. Run automated validation.
6. Run real validation with `.env`, clean artifacts, and commit using `speckit-git-commit`.
7. Closeout: remove residual weather shortcut, unify first-level acquisition/execution, add recoverable second-level missing-capability pending, rerun required validations, clean artifacts, and commit using `speckit-git-commit`.
8. Closeout continuation: add stable default Open-Meteo Skill, preserve auto-compose failure payload through routing, rerun required validations and real clean-env checks, clean artifacts, and commit using `speckit-git-commit`.
9. Closeout continuation: add remote command placeholder policy mapping, generic first-level sufficiency route correction, real missing-capability recovery validation, cleanup, and commit using `speckit-git-commit`.
10. Final closeout: remove prompt-specific command placeholder examples, harden LLM-agent policy payload parsing, prove non-San Diego real SkillsMP placeholder mapping returns `llm_agent` evidence, cleanup, and commit using `speckit-git-commit`.
11. Mainline blocker closeout: add contract-driven resolver/provider config mapping, capability-coverage route guard, continuation hygiene, timeout recovery pending, readable failure policy, full A-F real validation, cleanup, and commit using `speckit-git-commit`.

---

## Phase 9: P2-11 Closeout Continuation - Clean-Env Weather + Recoverable Auto-Compose Failure

**Goal**: Fix clean-env weather acquisition and ensure P2-5 first-level acquisition failures become recoverable chat pending states.

**Independent Test**: With no validation-created user Skill, weather acquisition returns a stable local/default Open-Meteo runnable Skill; P2-5 `FIRST_LEVEL_ACQUISITION_FAILED` returned through routing becomes `auto_compose_capability_choice` instead of terminal route failure.

### Tests for Continuation

- [X] T061 [P] Add clean-env default Open-Meteo acquisition test in tests/skill_library/test_skill_acquisition.py
- [X] T062 [P] Add chat first-level weather clean-env execution evidence test in tests/service/test_chat_natural_language_continuation.py
- [X] T063 [P] Add natural-language routing P2-5 failure fallback_result preservation test in tests/skill_library/test_natural_language_routing.py
- [X] T064 [P] Add chat recoverable pending test for route-level auto-compose fallback failure in tests/service/test_chat_natural_language_continuation.py

### Implementation for Continuation

- [X] T065 Add provider-backed Open-Meteo default Skill bundle in skills/default/open-meteo-weather/
- [X] T066 Preserve SecondLevelAutoCompositionFailure payload as route fallback_result in modules/skill_lifecycle/skill_registry/natural_language_routing_service.py
- [X] T067 Route failed fallback_result to _handle_auto_compose_chat_result in modules/orchestration/api/chat_service.py
- [X] T068 Harden missing capability metadata construction for partial failure payloads in modules/orchestration/api/chat_service.py
- [X] T069 Update specs/025-llm-agent-policy/quickstart.md and specs/025-llm-agent-policy/validation-report.md with blocker reproduction/fix/real validation

### Validation for Continuation

- [X] T070 Run required automated pytest commands from specs/025-llm-agent-policy/quickstart.md
- [X] T071 Run real clean-env `.env` API validation for weather, complex second-level, local-life/travel, trigger clarification, and cleanup
- [X] T072 Clean validation-created Skills, second-level Skills, personal assets, triggers, and runtime artifacts
- [X] T073 Run git diff --check and final staged-scope review

---

## Phase 10: P2-11 Closeout Continuation - Remote Placeholder Mapping + Route Boundary + Real Recovery Validation

**Goal**: Fix remote SkillsMP command placeholder mapping, prevent simple first-level tasks from being upgraded to second-level auto-compose, and prove missing-capability recovery in real validation.

**Independent Test**: Remote command verification maps placeholders from natural language without manual `verification_inputs`; one-shot local-life retrieval routes to first-level; a real missing-capability complex request returns `auto_compose_capability_choice` and can continue.

### Tests for Continuation

- [X] T074 [P] Add remote command placeholder policy mapping tests without manual verification_inputs in tests/skill_library/test_skill_acquisition.py
- [X] T075 [P] Add remote command placeholder blocking tests for low-confidence, unresolved, and whole-query location mapping in tests/skill_library/test_skill_acquisition.py
- [X] T076 [P] Add generic first-level sufficiency route correction tests in tests/skill_library/test_natural_language_routing.py
- [X] T077 [P] Add Beijing local-life first-level route boundary regression in tests/service/test_chat_natural_language_continuation.py
- [X] T078 [P] Add or strengthen recoverable missing-capability pending tests in tests/service/test_chat_natural_language_continuation.py

### Implementation for Continuation

- [X] T079 Add command placeholder detection and policy mapping before remote command verification in modules/skill_lifecycle/skill_registry/usability.py
- [X] T080 Add placeholder mapping evidence fields to remote usability and acquisition evidence in modules/skill_lifecycle/skill_registry/usability.py and modules/skill_lifecycle/skill_registry/acquisition_service.py
- [X] T081 Add whole-query location misuse guardrail and unresolved placeholder blockers in modules/skill_lifecycle/skill_registry/usability.py
- [X] T082 Strengthen LLM route classifier prompt and add generic first-level sufficiency correction in modules/skill_lifecycle/skill_registry/natural_language_routing_service.py
- [X] T083 Preserve route correction evidence through `/api/chat` metadata in modules/orchestration/api/chat_service.py
- [X] T084 Update specs/025-llm-agent-policy/quickstart.md and specs/025-llm-agent-policy/validation-report.md with remote mapping, route boundary, real recovery, and cleanup evidence

### Validation for Continuation

- [X] T085 Run required automated pytest commands from specs/025-llm-agent-policy/quickstart.md
- [X] T086 Run real `.env` validation for remote-only SkillsMP placeholder mapping, route boundary, missing-capability recovery continuation, weather, trigger, chat-only, and cleanup
- [X] T087 Clean validation-created remote/user Skills, second-level Skills, personal assets, triggers, and runtime artifacts
- [X] T088 Run git diff --check and final staged-scope review

---

## Phase 11: P2-11 Final Closeout - Remote SkillsMP LLM-Agent Placeholder Mapping

**Goal**: Ensure remote SkillsMP command placeholder mapping succeeds through the LLM-agent policy main path, not deterministic fallback, for real non-San Diego validation without manual `verification_inputs`.

**Independent Test**: A remote-only command Skill acquisition maps a non-San Diego natural-language location through `PolicyTask.COMMAND_PLACEHOLDERS` with `placeholder_policy_evidence.policy_source=llm_agent`, replaces the command placeholder with a short location value, and still runs normal execution verification.

### Tests for Final Closeout

- [X] T089 [P] Add non-San Diego remote command placeholder policy mapping tests without manual verification_inputs in tests/skill_library/test_skill_acquisition.py
- [X] T090 [P] Add multi-syntax placeholder tests for LOCATION, City State, angle, square, and mustache placeholders in tests/skill_library/test_skill_acquisition.py
- [X] T091 [P] Add query placeholder concise-query and whole-query location blocking tests in tests/skill_library/test_skill_acquisition.py
- [X] T092 [P] Add policy payload parser compatibility tests for normalized_inputs, args, source, field_sources, and safety_blocks in tests/skill_library/test_skill_acquisition.py

### Implementation for Final Closeout

- [X] T093 Remove concrete San Diego command-placeholder example and replace it with abstract JSON contract instructions in modules/orchestration/skill_runtime/llm_agent_policy.py
- [X] T094 Harden command-placeholder policy payload sanitization and legacy args conversion while preserving llm_agent source evidence in modules/orchestration/skill_runtime/llm_agent_policy.py
- [X] T095 Ensure remote command placeholder context includes original user text, normalized acquisition need, remote candidate identity, parsed Skill markdown, manifest schema, selected command template, detected placeholders, allowed fields, and known inputs in modules/skill_lifecycle/skill_registry/usability.py
- [X] T096 Ensure remote install evidence records selected command template, detected placeholders, placeholder mapping, policy evidence, placeholder failure reason, and final selected command in modules/skill_lifecycle/skill_registry/usability.py
- [X] T097 Update specs/025-llm-agent-policy/quickstart.md and specs/025-llm-agent-policy/validation-report.md with final blocker reproduction, non-San Diego LLM-agent evidence, real candidate outcome, and cleanup evidence

### Validation for Final Closeout

- [X] T098 Run required automated pytest commands from specs/025-llm-agent-policy/quickstart.md
- [X] T099 Run real `.env` remote-only SkillsMP validation for at least two locations, including one non-San Diego, with no manual verification_inputs
- [X] T100 Run real regressions for Open-Meteo weather, Meituan first-level route boundary, missing-capability recoverable pending, chat-only, and trigger clarification
- [X] T101 Clean validation-created remote/user Skills, second-level Skills, personal assets, triggers, logs, skill_runs, and runtime artifacts
- [X] T102 Run git diff --check and final staged-scope review

---

## Phase 12: P2-11 Closeout Mainline Blockers - Contract-Driven Runtime

**Goal**: Make the real `/api/chat` natural-language mainline work for P2-11 by using schema contracts, resolver declarations, provider execution contracts, capability coverage, pending state, and failure evidence rather than concrete Skill/provider/city/business-field branches.

**Independent Test**: Real and automated chat flows cover first-level weather, complex travel, confirmation continuation, timeout recovery, non-tourism complex fallback, save/trigger, remote SkillsMP honesty, and cleanup.

### Tests for Mainline Blockers

- [ ] T103 [P] Add Tianjin weather contract/resolver evidence tests in tests/service/test_chat_natural_language_continuation.py and tests/service/test_data_ingest_fetch_tool.py
- [ ] T104 [P] Add complex Tianjin travel route coverage tests in tests/skill_library/test_natural_language_routing.py and tests/service/test_chat_natural_language_continuation.py
- [ ] T105 [P] Add pending continuation no-query-pollution tests in tests/service/test_chat_natural_language_continuation.py
- [ ] T106 [P] Add generic execution timeout recovery pending tests in tests/service/test_chat_natural_language_continuation.py
- [ ] T107 [P] Add readable failure response policy tests in tests/service/test_chat_natural_language_continuation.py
- [ ] T108 [P] Add non-tourism complex recoverable pending tests in tests/skill_library/test_natural_language_routing.py
- [X] T109 [P] Add schema-driven mapper tests for arbitrary fields, nested objects, arrays, required groups, and resolver normalization in tests/service/test_skill_runtime_input_normalization.py
- [ ] T110 [P] Add remote SkillsMP failure honesty regression in tests/skill_library/test_skill_acquisition.py

### Implementation for Mainline Blockers

- [X] T111 Add schema contract helper support for arbitrary fields, nested paths, required groups, provider mappings, and verifier requirements in shared/schemas/llm_agent_policy.py and modules/orchestration/skill_runtime/
- [ ] T112 Add generic resolver and resolver evidence helpers in modules/orchestration/skill_runtime/
- [X] T113 Apply schema-driven resolver/provider config mapping before first-level Skill execution in modules/orchestration/api/chat_service.py and modules/orchestration/skill_runtime/input_normalization.py
- [X] T114 Declare resolver, provider mapping, provider execution, and output verification contracts in skills/default/open-meteo-weather/manifest.json and skill.json
- [X] T115 Allow connector runtime to execute contract-declared HTTP provider mappings and consume resolved provider config in modules/data_ingest/core/connectors.py
- [ ] T116 Tighten capability-coverage route guard in modules/skill_lifecycle/skill_registry/natural_language_routing_service.py
- [ ] T117 Keep dialog intent separate from business supplements in modules/orchestration/api/chat_service.py
- [ ] T118 Add generic execution timeout and recoverable pending handling in modules/orchestration/api/chat_service.py
- [ ] T119 Add user-facing failure response rendering from structured evidence in modules/orchestration/api/chat_service.py
- [X] T120 Update specs/025-llm-agent-policy/quickstart.md and validation-report.md with automated and real A-F validation evidence, including schema-driven mapper and provider output verifier evidence

### Validation for Mainline Blockers

- [ ] T121 Run all requested automated acceptance commands and git diff --check
- [ ] T122 Run real `.env` `/api/chat` validation for scenarios A-F using real LLM/provider/network
- [ ] T123 Clean validation-created user Skills, second-level Skills, personal assets, triggers, logs, skill_runs, and runtime artifacts
- [ ] T124 Run final staged-scope review and commit through speckit-git-commit
