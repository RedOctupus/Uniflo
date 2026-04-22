# Tasks: Real Model Backed Planner

**Input**: Design documents from `specs/002-real-model-backed-planner/`  
**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/](./contracts/), [quickstart.md](./quickstart.md)

**Constitution Gate**: Passed in [plan.md](./plan.md). This task list stays within P1 backend planning scope: model-backed structured plan generation, current `Plan` / `PlanStep` validation, safe fallback, replan reuse, and compatibility with the completed `001-run-plan-event-backend-loop`.

**Tests**: Required. The feature spec explicitly requires fake LLM success, fake LLM invalid JSON, model error fallback, missing API key fallback, sensitive payload non-disclosure, and compatibility with existing `001` API / CLI / tests.

**Organization**: Tasks are grouped by user story for independent implementation and testing. Each task line also includes `Workstream=`, `Depends=`, `Related=`, `Validation=`, and `Parallelizable=` so the list can be used directly as an execution entrypoint.

## Workstream Index

### 1. Planner Integration

- T006-T010 create the planner-owned model integration boundary and keep provider/prompt logic out of route handlers and `RunEngine`.
- T017 integrates the planner entrypoint into the initial create-run path.
- T028 integrates the same planner entrypoint into replan.

### 2. Structured Output + Validation

- T011-T016 define planner input, expected JSON candidate parsing, Pydantic conversion, text bounds, source markers, and model-backed plan construction.
- T007-T010 and T014-T016 provide the test-first validation for fake LLM success and invalid output.

### 3. Fallback and Safety

- T020-T026 cover missing API key, missing config, model error, timeout, invalid JSON, invalid plan, fallback to current minimal plan, and no sensitive payload disclosure.

### 4. Replan Path

- T027-T031 ensure replan uses the same planner, passes bounded previous-plan summary and user reason, and preserves supersession semantics.

### 5. Testing

- T003, T007-T010, T020-T024, T027, T032-T035, and T037-T040 are test and verification tasks.

### 6. Compatibility

- T001-T005 add safe backward-compatible metadata and test fixtures.
- T032-T036 keep `POST /api/runs`, replan, frontend compatibility, API, and CLI surfaces stable.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Task can run in parallel after dependencies are satisfied because it touches different files or only adds independent tests/docs.
- **[Story]**: User-story task label for story phases only.
- Every task includes exact file paths plus workstream, dependency, validation, and parallelization metadata.

## Phase 1: Setup and Compatibility Foundation

**Purpose**: Establish safe planner metadata, test scaffolding, and current compatibility baselines before model behavior is added.

- [X] T001 Add `PlannerMode` and `PlannerFallbackReason` enum definitions plus optional `planner_mode` and `planner_fallback_reason` fields to `Plan` in `shared/schemas/run.py`; Workstream=Compatibility; Depends=None; Related=`specs/002-real-model-backed-planner/data-model.md`, `specs/002-real-model-backed-planner/contracts/api.md`; Validation=`.venv/bin/pytest tests/service/test_run_plan_event_contracts.py -q`; Parallelizable=No
- [X] T002 [P] Add contract tests for `Plan.planner_mode`, fallback reason values, and backward-compatible serialization in `tests/service/test_run_plan_event_contracts.py`; Workstream=Testing; Depends=None; Related=`shared/schemas/run.py`, `specs/002-real-model-backed-planner/contracts/frontend-compatibility.md`; Validation=`.venv/bin/pytest tests/service/test_run_plan_event_contracts.py -q`; Parallelizable=Yes
- [X] T003 [P] Add fake planner LLM test helpers for success, invalid JSON, model error, timeout, and missing config in `tests/business_logic/test_planner_llm.py`; Workstream=Testing; Depends=None; Related=`specs/002-real-model-backed-planner/contracts/planner.md`; Validation=`.venv/bin/pytest tests/business_logic/test_planner_llm.py -q`; Parallelizable=Yes
- [X] T004 [P] Add API compatibility baseline assertions for current `POST /api/runs` top-level `ok`, `run`, `plan` response shape in `tests/service/test_run_plan_api.py`; Workstream=Compatibility; Depends=None; Related=`modules/orchestration/api/models.py`, `specs/002-real-model-backed-planner/contracts/api.md`; Validation=`.venv/bin/pytest tests/service/test_run_plan_api.py -q`; Parallelizable=Yes
- [X] T005 [P] Add replan compatibility baseline assertions for current action response `ok`, `run`, `plan`, `event` shape in `tests/service/test_run_plan_actions.py`; Workstream=Compatibility; Depends=None; Related=`modules/orchestration/run/engine.py`, `specs/002-real-model-backed-planner/contracts/api.md`; Validation=`.venv/bin/pytest tests/service/test_run_plan_actions.py -q`; Parallelizable=Yes

**Checkpoint**: Source marker shape and compatibility baselines are explicit; planner implementation can proceed without route or response-shape drift.

---

## Phase 2: User Story 1 - Generate Specific Plan (Priority: P1) MVP

**Goal**: With a fake/model-backed planner available, `POST /api/runs` returns the same response structure but includes a more task-specific contract-valid plan marked as model-backed.

**Independent Test**: Submit an open-ended task through the existing backend create-run path with fake LLM success and verify `RunCreateResponse(ok, run, plan)` remains compatible, the plan has `planner_mode=llm`, and steps are task-specific rather than the fixed minimal fallback template.

### Tests for User Story 1

- [X] T006 [P] [US1] Add unit test for planner-owned LLM adapter using fake success response in `tests/business_logic/test_planner_llm.py`; Workstream=Planner Integration; Depends=T003; Related=`modules/business_logic/services/planner.py`, `modules/orchestration/runtime/llm_impl.py`; Validation=`.venv/bin/pytest tests/business_logic/test_planner_llm.py -q`; Parallelizable=Yes
- [X] T007 [P] [US1] Add unit tests for bounded `PlannerInput` assembly from user task and normalize output in `tests/business_logic/test_planner_llm.py`; Workstream=Structured Output + Validation; Depends=T003; Related=`modules/business_logic/services/normalize.py`, `specs/002-real-model-backed-planner/data-model.md`; Validation=`.venv/bin/pytest tests/business_logic/test_planner_llm.py -q`; Parallelizable=Yes
- [X] T008 [P] [US1] Add unit tests for JSON candidate parsing into `Plan` / `PlanStep` with backend-owned ids, version, status, and timestamps in `tests/business_logic/test_planner_llm.py`; Workstream=Structured Output + Validation; Depends=T001,T003; Related=`shared/schemas/run.py`, `specs/002-real-model-backed-planner/contracts/planner.md`; Validation=`.venv/bin/pytest tests/business_logic/test_planner_llm.py -q`; Parallelizable=Yes
- [X] T009 [P] [US1] Add API test for fake LLM success through `POST /api/runs` returning compatible `ok`, `run`, `plan` and `planner_mode=llm` in `tests/service/test_run_plan_api.py`; Workstream=Compatibility; Depends=T004; Related=`modules/orchestration/api/api.py`, `modules/orchestration/api/models.py`; Validation=`.venv/bin/pytest tests/service/test_run_plan_api.py -q`; Parallelizable=Yes

### Implementation for User Story 1

- [X] T010 [US1] Create planner-owned LLM adapter in `modules/business_logic/services/planner_llm.py` that calls `LLM(...).ask(..., stream=False)` through `modules/orchestration/runtime/llm_impl.py`; Workstream=Planner Integration; Depends=T006; Related=`specs/002-real-model-backed-planner/research.md`; Validation=`.venv/bin/pytest tests/business_logic/test_planner_llm.py -q`; Parallelizable=No
- [X] T011 [US1] Implement provider/model configuration usability checks and safe missing-config categories in `modules/business_logic/services/planner_llm.py`; Workstream=Planner Integration; Depends=T010; Related=`shared/config/backend_config.py`, `modules/orchestration/runtime/llm_impl.py`; Validation=`.venv/bin/pytest tests/business_logic/test_planner_llm.py -q`; Parallelizable=No
- [X] T012 [US1] Implement bounded planner input construction from `NormalizeService.normalize_task_semantics` in `modules/business_logic/services/planner_llm.py`; Workstream=Structured Output + Validation; Depends=T007,T010; Related=`modules/business_logic/services/normalize.py`, `specs/002-real-model-backed-planner/data-model.md`; Validation=`.venv/bin/pytest tests/business_logic/test_planner_llm.py -q`; Parallelizable=No
- [X] T013 [US1] Implement strict JSON object extraction and candidate shape validation in `modules/business_logic/services/planner_llm.py`; Workstream=Structured Output + Validation; Depends=T008,T012; Related=`specs/002-real-model-backed-planner/contracts/planner.md`; Validation=`.venv/bin/pytest tests/business_logic/test_planner_llm.py -q`; Parallelizable=No
- [X] T014 [US1] Implement candidate-to-`Plan` conversion with generated `plan_id`, generated step ids, `PlanStatus.awaiting_confirmation`, pending step status, and `planner_mode=llm` in `modules/business_logic/services/planner_llm.py`; Workstream=Structured Output + Validation; Depends=T001,T013; Related=`shared/schemas/run.py`; Validation=`.venv/bin/pytest tests/business_logic/test_planner_llm.py -q`; Parallelizable=No
- [X] T015 [US1] Add public planner entrypoint `PlannerService.build_plan` in `modules/business_logic/services/planner.py` that attempts LLM-backed generation and returns a contract-valid `Plan`; Workstream=Planner Integration; Depends=T010,T014; Related=`modules/business_logic/services/planner_llm.py`, `specs/002-real-model-backed-planner/contracts/planner.md`; Validation=`.venv/bin/pytest tests/business_logic/test_planner_llm.py -q`; Parallelizable=No
- [X] T016 [US1] Preserve and update `PlannerService.build_minimum_plan` in `modules/business_logic/services/planner.py` to set `planner_mode=rule_fallback` without changing existing minimal step behavior; Workstream=Fallback and Safety; Depends=T001; Related=`tests/business_logic/test_normalize_or_planner.py`, `shared/schemas/run.py`; Validation=`.venv/bin/pytest tests/business_logic -q`; Parallelizable=No
- [X] T017 [US1] Update initial planning in `RunEngine.create_run_for_task` to use `PlannerService.build_plan` instead of directly calling `build_minimum_plan` in `modules/orchestration/run/engine.py`; Workstream=Planner Integration; Depends=T015,T016; Related=`modules/orchestration/api/api.py`; Validation=`.venv/bin/pytest tests/service/test_run_plan_api.py tests/service/test_run_plan_service.py -q`; Parallelizable=No
- [X] T018 [US1] Add safe `planner_mode` and optional fallback category to `plan.created` event payload in `modules/orchestration/run/engine.py`; Workstream=Compatibility; Depends=T017; Related=`specs/002-real-model-backed-planner/contracts/api.md`; Validation=`.venv/bin/pytest tests/service/test_run_plan_api.py tests/service/test_run_timeline_audit_api.py -q`; Parallelizable=No
- [X] T019 [US1] Verify no route handler imports or prompt assembly were added in `modules/orchestration/api/api.py`; Workstream=Planner Integration; Depends=T017; Related=`specs/002-real-model-backed-planner/research.md`; Validation=`rg -n "LLM\\(|prompt|PlannerInput|planner_llm" modules/orchestration/api/api.py`; Parallelizable=No

**Checkpoint**: MVP complete. A fake/model-backed planner can produce a specific plan through `POST /api/runs` while preserving the existing response structure and plan-action compatibility.

---

## Phase 3: User Story 2 - Fall Back Safely (Priority: P1)

**Goal**: Missing credentials, provider/model errors, timeouts, invalid JSON, invalid plan structure, and unsafe output all degrade to the current rule fallback plan without breaking run creation or leaking sensitive payload.

**Independent Test**: Simulate each failure case with fake model/config behavior and verify `POST /api/runs` still returns a valid fallback plan marked `rule_fallback`, with no raw prompt, secret, chain-of-thought, provider response, stack trace, or unrestricted local path exposed.

### Tests for User Story 2

- [X] T020 [P] [US2] Add missing API key and missing provider/config fallback tests in `tests/business_logic/test_planner_llm.py`; Workstream=Fallback and Safety; Depends=T003; Related=`modules/business_logic/services/planner_llm.py`; Validation=`.venv/bin/pytest tests/business_logic/test_planner_llm.py -q`; Parallelizable=Yes
- [X] T021 [P] [US2] Add fake LLM invalid JSON and invalid plan structure fallback tests in `tests/business_logic/test_planner_llm.py`; Workstream=Structured Output + Validation; Depends=T003; Related=`specs/002-real-model-backed-planner/contracts/planner.md`; Validation=`.venv/bin/pytest tests/business_logic/test_planner_llm.py -q`; Parallelizable=Yes
- [X] T022 [P] [US2] Add model error and timeout fallback tests in `tests/business_logic/test_planner_llm.py`; Workstream=Fallback and Safety; Depends=T003; Related=`modules/orchestration/runtime/llm_impl.py`; Validation=`.venv/bin/pytest tests/business_logic/test_planner_llm.py -q`; Parallelizable=Yes
- [X] T023 [P] [US2] Add sensitive payload non-disclosure tests for plan and event payloads in `tests/service/test_run_plan_privacy.py`; Workstream=Fallback and Safety; Depends=T001,T004; Related=`modules/orchestration/run/engine.py`, `specs/002-real-model-backed-planner/contracts/api.md`; Validation=`.venv/bin/pytest tests/service/test_run_plan_privacy.py -q`; Parallelizable=Yes
- [X] T024 [P] [US2] Add API fallback test for `POST /api/runs` returning a valid `rule_fallback` plan when fake model fails in `tests/service/test_run_plan_api.py`; Workstream=Compatibility; Depends=T004; Related=`modules/orchestration/api/api.py`; Validation=`.venv/bin/pytest tests/service/test_run_plan_api.py -q`; Parallelizable=Yes

### Implementation for User Story 2

- [X] T025 [US2] Implement fallback exception mapping for `missing_config`, `missing_api_key`, `model_error`, `timeout`, `invalid_json`, and `invalid_plan` in `modules/business_logic/services/planner_llm.py`; Workstream=Fallback and Safety; Depends=T020,T021,T022,T013; Related=`specs/002-real-model-backed-planner/data-model.md`; Validation=`.venv/bin/pytest tests/business_logic/test_planner_llm.py -q`; Parallelizable=No
- [X] T026 [US2] Implement text bounding and unsafe content rejection for prompt echoes, chain-of-thought markers, API-key-like tokens, local paths, provider stack traces, and oversized text in `modules/business_logic/services/planner_llm.py`; Workstream=Fallback and Safety; Depends=T021,T023,T013; Related=`specs/002-real-model-backed-planner/contracts/api.md`; Validation=`.venv/bin/pytest tests/business_logic/test_planner_llm.py tests/service/test_run_plan_privacy.py -q`; Parallelizable=No
- [X] T027 [US2] Ensure fallback never stores raw model output or raw exception details and only emits safe planner metadata from `modules/business_logic/services/planner.py` and `modules/orchestration/run/engine.py`; Workstream=Fallback and Safety; Depends=T025,T026; Related=`modules/audit_trace/store/run_store.py`; Validation=`.venv/bin/pytest tests/service/test_run_plan_privacy.py tests/service/test_run_plan_api.py -q`; Parallelizable=No

**Checkpoint**: All model failure modes are safe degraded behavior; local no-key testing remains deterministic.

---

## Phase 4: User Story 3 - Replan With Same Planner Guarantees (Priority: P2)

**Goal**: Replan uses the same planner entrypoint as initial planning, includes only bounded prior-plan context and user reason, and preserves `001` supersession behavior.

**Independent Test**: Create a run, request replan with fake LLM success and fake LLM failure, then verify the replacement plan has version `previous + 1`, safe planner source metadata, bounded prompt inputs, and unchanged supersession/event semantics.

### Tests for User Story 3

- [X] T028 [P] [US3] Add unit tests for bounded replan input containing user reason, previous plan id/version, summary, and compact step titles only in `tests/business_logic/test_planner_llm.py`; Workstream=Replan Path; Depends=T003; Related=`specs/002-real-model-backed-planner/data-model.md`; Validation=`.venv/bin/pytest tests/business_logic/test_planner_llm.py -q`; Parallelizable=Yes
- [X] T029 [P] [US3] Add service/API replan fake LLM success test preserving version and supersession fields in `tests/service/test_run_plan_actions.py`; Workstream=Replan Path; Depends=T005; Related=`modules/orchestration/run/engine.py`; Validation=`.venv/bin/pytest tests/service/test_run_plan_actions.py -q`; Parallelizable=Yes
- [X] T030 [P] [US3] Add service/API replan fallback test for model failure preserving supersession and `planner_mode=rule_fallback` in `tests/service/test_run_plan_actions.py`; Workstream=Replan Path; Depends=T005; Related=`modules/orchestration/run/engine.py`; Validation=`.venv/bin/pytest tests/service/test_run_plan_actions.py -q`; Parallelizable=Yes

### Implementation for User Story 3

- [X] T031 [US3] Implement bounded previous-plan summary helper for replan in `modules/business_logic/services/planner_llm.py`; Workstream=Replan Path; Depends=T028,T026; Related=`shared/schemas/run.py`, `specs/002-real-model-backed-planner/contracts/planner.md`; Validation=`.venv/bin/pytest tests/business_logic/test_planner_llm.py -q`; Parallelizable=No
- [X] T032 [US3] Update `RunEngine.apply_plan_action` replan branch to call `PlannerService.build_plan` with bounded replan context in `modules/orchestration/run/engine.py`; Workstream=Replan Path; Depends=T031,T029,T030; Related=`specs/002-real-model-backed-planner/contracts/api.md`; Validation=`.venv/bin/pytest tests/service/test_run_plan_actions.py -q`; Parallelizable=No
- [X] T033 [US3] Preserve `version + 1`, `supersedes_plan_id`, `superseded_by_plan_id`, audit relation, and `plan.replanned` event semantics after model-backed replan in `modules/orchestration/run/engine.py`; Workstream=Replan Path; Depends=T032; Related=`modules/audit_trace/store/run_store.py`; Validation=`.venv/bin/pytest tests/service/test_run_plan_actions.py tests/audit_trace/test_run_plan_event_store.py -q`; Parallelizable=No
- [X] T034 [US3] Add safe `planner_mode` and optional fallback category to `plan.replanned` event payload in `modules/orchestration/run/engine.py`; Workstream=Compatibility; Depends=T032; Related=`specs/002-real-model-backed-planner/contracts/api.md`; Validation=`.venv/bin/pytest tests/service/test_run_plan_actions.py tests/service/test_run_timeline_audit_api.py -q`; Parallelizable=No

**Checkpoint**: Initial plan and replan use one planner path, one fallback policy, and one source-marking policy.

---

## Phase 5: Compatibility and Regression

**Purpose**: Prove existing API, CLI, frontend compatibility contracts, and `001` backend loop tests still hold after model planner integration.

- [X] T035 [P] Add frontend compatibility assertions for optional `plan.planner_mode` or event-only planner source metadata in `tests/service/test_run_plan_frontend_compat.py`; Workstream=Compatibility; Depends=T018,T034; Related=`specs/002-real-model-backed-planner/contracts/frontend-compatibility.md`; Validation=`.venv/bin/pytest tests/service/test_run_plan_frontend_compat.py -q`; Parallelizable=Yes
- [X] T036 [P] Add CLI regression assertion that run-plan CLI output shape remains stable with planner source metadata ignored or safely included in `tests/service/test_run_plan_cli.py`; Workstream=Compatibility; Depends=T017,T032; Related=`modules/orchestration/api/run_service.py`, `apps/workflow_cli/main.py`; Validation=`.venv/bin/pytest tests/service/test_run_plan_cli.py -q`; Parallelizable=Yes
- [X] T037 [P] Add end-to-end API regression for create -> approve -> status -> plan -> events -> audit with fake LLM success in `tests/service/test_run_plan_e2e_api.py`; Workstream=Testing; Depends=T017,T018; Related=`modules/orchestration/api/api.py`; Validation=`.venv/bin/pytest tests/service/test_run_plan_e2e_api.py -q`; Parallelizable=Yes
- [X] T038 [P] Add end-to-end API regression for create -> replan -> status -> plan -> events with fallback path in `tests/service/test_run_plan_e2e_api.py`; Workstream=Testing; Depends=T027,T032,T034; Related=`modules/orchestration/api/api.py`; Validation=`.venv/bin/pytest tests/service/test_run_plan_e2e_api.py -q`; Parallelizable=Yes
- [X] T039 [P] Update feature quickstart notes for implemented planner source behavior and validation commands in `specs/002-real-model-backed-planner/quickstart.md`; Workstream=Compatibility; Depends=T035,T036; Related=`specs/002-real-model-backed-planner/contracts/api.md`; Validation=manual review plus command list matches implemented tests; Parallelizable=Yes
- [X] T040 Run focused regression suites and record results in `specs/002-real-model-backed-planner/quickstart.md`; Workstream=Testing; Depends=T035,T036,T037,T038,T039; Related=`tests/business_logic`, `tests/service`, `tests/audit_trace`; Validation=`.venv/bin/pytest tests/business_logic -q` and `.venv/bin/pytest tests/service tests/audit_trace tests/business_logic -q`; Parallelizable=No
- [X] T041 Run full test suite and document any unrelated pre-existing failures in `specs/002-real-model-backed-planner/quickstart.md`; Workstream=Testing; Depends=T040; Related=`tests`; Validation=`.venv/bin/pytest tests -q`; Parallelizable=No

---

## Phase 6: Deferred-Scope Review and Cleanup

**Purpose**: Confirm the implementation stays inside the current feature and does not pull deferred domains or UI work into the slice.

- [X] T042 [P] Review `modules/business_logic/services/planner.py`, `modules/business_logic/services/planner_llm.py`, `modules/orchestration/run/engine.py`, and `modules/orchestration/api/api.py` for absence of execution, market, scheduler, memory, feedback, recommendation, self-learning, skill lifecycle, UI, and legacy planning-module migration scope; Workstream=Compatibility; Depends=T034; Related=`specs/002-real-model-backed-planner/plan.md`; Validation=`rg -n "market|scheduler|memory|feedback|recommendation|self-learning|planning.py|execute" modules/business_logic/services modules/orchestration/run modules/orchestration/api`; Parallelizable=Yes
- [X] T043 [P] Review planner integration imports to ensure no route handler or run engine owns prompt construction or direct `LLM` usage in `modules/orchestration/api/api.py` and `modules/orchestration/run/engine.py`; Workstream=Planner Integration; Depends=T017,T032; Related=`specs/002-real-model-backed-planner/research.md`; Validation=`rg -n "LLM\\(|PlannerInput|generate_plan_json|system_msgs|prompt" modules/orchestration/api/api.py modules/orchestration/run/engine.py`; Parallelizable=Yes
- [X] T044 Finalize task completion notes in `specs/002-real-model-backed-planner/tasks.md` after validation results are available; Workstream=Testing; Depends=T041,T042,T043; Related=`specs/002-real-model-backed-planner/tasks.md`; Validation=manual review confirms completion gate evidence is recorded; Parallelizable=No

## Dependencies and Execution Order

### Phase Dependencies

- **Phase 1 Setup and Compatibility Foundation**: starts immediately.
- **Phase 2 US1 Generate Specific Plan**: depends on Phase 1 source marker and fake test scaffolding.
- **Phase 3 US2 Fall Back Safely**: can start test work after Phase 1, but implementation depends on the parser and planner entrypoint from US1.
- **Phase 4 US3 Replan With Same Planner Guarantees**: depends on US1 planner entrypoint and US2 safety helpers.
- **Phase 5 Compatibility and Regression**: depends on US1-US3 implementation.
- **Phase 6 Deferred-Scope Review and Cleanup**: depends on integration work and final regression results.

### User Story Dependencies

- **US1 Generate Specific Plan (P1)**: MVP. Requires setup/foundation only.
- **US2 Fall Back Safely (P1)**: Builds on the US1 parser/entrypoint but can prepare tests in parallel.
- **US3 Replan With Same Planner Guarantees (P2)**: Depends on US1 planner entrypoint and US2 safe bounded helpers.

### Suggested Execution Order

1. T001-T005: establish schema/source marker compatibility and test fixtures.
2. T006-T009: write failing tests for planner integration, structured parsing, and `POST /api/runs` fake success.
3. T010-T019: implement planner LLM seam, structured parsing, plan conversion, and initial create path.
4. T020-T024: write failing fallback and safety tests.
5. T025-T027: implement fallback categories, unsafe output rejection, and safe event metadata.
6. T028-T030: write replan tests.
7. T031-T034: implement replan bounded context and same planner integration.
8. T035-T039: add frontend/CLI/API compatibility checks and update quickstart.
9. T040-T041: run focused and full regression suites.
10. T042-T044: deferred-scope review and final notes.

## Parallel Execution Suggestions

### Setup

```text
Parallel after repository context is loaded:
- T002 contract tests in tests/service/test_run_plan_event_contracts.py
- T003 fake LLM helpers in tests/business_logic/test_planner_llm.py
- T004 API compatibility baseline in tests/service/test_run_plan_api.py
- T005 replan compatibility baseline in tests/service/test_run_plan_actions.py
```

### US1 Test Preparation

```text
Parallel after T003:
- T006 fake LLM success adapter test
- T007 PlannerInput assembly tests
- T008 JSON candidate parsing tests
```

### US2 Test Preparation

```text
Parallel after T003:
- T020 missing key/config fallback tests
- T021 invalid JSON/invalid plan tests
- T022 model error/timeout tests
- T023 privacy non-disclosure tests
- T024 API fallback test
```

### US3 Test Preparation

```text
Parallel after T003 and T005:
- T028 bounded replan input tests
- T029 replan fake LLM success API test
- T030 replan fallback API test
```

### Final Regression

```text
Parallel after T034:
- T035 frontend compatibility assertions
- T036 CLI regression assertions
- T037 model-backed e2e API regression
- T038 fallback replan e2e API regression
- T039 quickstart update
```

## Minimal Completion Gate

This feature is complete when all of the following are true:

- `PlannerService.build_plan` exists and is the single planner entrypoint used by initial create and replan.
- Planner-owned code reuses `modules/orchestration/runtime/llm_impl.py`; route handlers and `RunEngine` do not assemble prompts or call providers directly.
- Fake LLM success returns a contract-valid task-specific `Plan` with safe model-backed source metadata.
- Invalid JSON, invalid plan shape, missing API key/config, model error, and timeout all return the existing minimal rule fallback plan.
- Fallback plans are marked with safe `rule_fallback` source metadata and do not fail valid run creation or replan.
- No user-facing plan, event, run, audit, API, or CLI payload exposes prompt text, API keys, chain-of-thought, raw provider responses, stack traces, unrestricted local paths, or unbounded previous-plan content.
- `POST /api/runs` still returns the compatible top-level `{ ok, run, plan }` structure.
- Replan still returns the compatible `{ ok, run, plan, event }` structure and preserves version/supersession semantics.
- Existing `001-run-plan-event-backend-loop` API, CLI, lifecycle, event, audit, and privacy tests pass.
- No task introduces execution, market, scheduler, memory, feedback, recommendation, self-learning, skill lifecycle, frontend UI, legacy planning-module migration, or provider-comparison platform scope.

## Implementation Strategy

### MVP First

Complete Phase 1 and Phase 2 through T019, then stop and validate:

- `POST /api/runs` with fake LLM success returns compatible run/plan response.
- Returned plan is more specific than the minimal fallback template.
- Plan source marker is safe and visible through plan or event metadata.
- Existing approve/reject/status/plan/events/audit flows still work.

### Incremental Delivery

1. Deliver US1 model-backed create-plan MVP.
2. Add US2 fallback and safety coverage.
3. Add US3 replan reuse of the same planner path.
4. Add compatibility and regression checks.
5. Run completion gate and deferred-scope review.

### Deferred Explicitly

Do not add tasks for plan execution, skill reuse/creation lifecycle, market, scheduler, memory, feedback, recommendation, self-learning, frontend pages, full prompt visualization, provider comparison, multi-model orchestration, or legacy planner migration.
