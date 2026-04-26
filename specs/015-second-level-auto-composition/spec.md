# Feature Specification: P2-5 Second-level Skill Automatic Composition And Save

**Feature Branch**: `015-second-level-auto-composition`  
**Created**: 2026-04-24  
**Status**: Draft  
**Input**: User description: "P2-5 二级 Skill 自动编排创建保存：从用户自然语言需求自动创建可复用二级 skill，完成一级 skill 获取、正式二级 skill definition 生成、P2-3 执行验证、P2-4 personal space 保存，并返回结构化解释、验证结果、保存结果和失败结构。"

## Product Fit & Scope *(mandatory)*

**Uniflo Goal Alignment**: This slice upgrades Uniflo's post-P1 skill loop from manually supplied first-level refs to an automatic, governed creation path for reusable second-level skills. It reuses the accepted P2-1 creation framework, P2-2 first-level acquisition, P2-3 second-level assembly/execution, P2-4 personal-space assetization, and 014 remote usability hardening without changing their ownership boundaries.

**In Scope**:

- Accept a natural-language user need and use real LLM/planning logic to produce a bounded second-level composition plan.
- Automatically acquire required first-level skills through the existing P2-2 acquisition service, including local reuse, remote confirmation/pending behavior, and controlled creation fallback.
- Generate a formal P2-3 `SecondLevelSkillDefinition` through the existing assembly path.
- Execute the generated second-level skill through the existing P2-3 execution path as minimum validation.
- Save the validated second-level skill to P2-4 personal space when the request asks for automatic saving and validation succeeds.
- Return structured creation result, explanation chain, validation result, save decision/result, and structured failures.
- Expose a thin runtime tool and, if compatible with current API structure, a thin HTTP endpoint for the same contract.
- Update spec-kit artifacts, architecture/roadmap docs, and validation runbook for P2-5.

**Out of Scope**:

- P2-6 scheduled or conditional trigger execution.
- P2-7 local second-level skill retrieval and reuse before creation.
- Memory baseline, memory routing, recommendation, feedback, learning, or self-improving orchestration.
- Market publishing, remote second-level skill search, user login, identity, authorization, permission isolation, or marketplace governance.
- Full Scheduler platform or long-running trigger history.
- Reassigning skill lifecycle ownership back to `modules/data_ingest`.

**External References** *(required if inspired by another project)*:

- `docs/feature_requirements/roadmap/core_function_requirements.md` -> Adapt -> Implements only the documented P2-5 next slice and preserves P2-6/P2-7/P3/P4 ordering.
- `specs/009-first-level-skill-acquisition` -> Reuse -> First-level skill supply must be obtained through the existing acquisition contract.
- `specs/010-second-level-skill-minimum-assembly-execution` -> Reuse -> The generated object must be a formal executable second-level skill definition.
- `specs/013-personal-space-minimum-assetization` -> Reuse -> Saving must create a personal-space asset that references the second-level skill id.
- `specs/014-remote-skill-usability-hardening` -> Preserve -> Remote first-level skill success must not bypass usability verification or confirmation gates.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Automatically Create And Save A Reusable Skill (Priority: P1)

As a service caller, I need to provide a natural-language need and receive a validated saved second-level skill asset, so the capability can be reused later without manually assembling first-level refs.

**Why this priority**: This is the minimum P2-5 closed loop and the first point where Uniflo can transform a user need into a reusable second-level skill object.

**Independent Test**: Submit a natural-language need that can use an existing local first-level skill, request `auto_save=true`, and verify the result includes an assembled definition, completed execution validation, saved personal asset, and explanation chain.

**Acceptance Scenarios**:

1. **Given** a configured LLM and a local runnable first-level skill, **When** auto composition runs with `auto_save=true`, **Then** the system assembles a formal second-level skill, validates it through execution, saves it to personal space, and returns `saved`.
2. **Given** validation succeeds and `auto_save=false`, **When** auto composition completes, **Then** the system returns a save decision explaining that the skill was not saved by request and includes the reusable second-level skill id.
3. **Given** the saved asset is listed and executed, **When** personal space delegates execution, **Then** it runs the referenced P2-3 second-level skill rather than a one-time run result.

---

### User Story 2 - Reuse P2-2 Acquisition Paths (Priority: P1)

As a maintainer, I need P2-5 to acquire first-level skills only through the accepted P2-2 contract, so local reuse, remote confirmation, remote usability verification, and creation fallback remain governed.

**Why this priority**: P2-5 cannot safely compose second-level skills if it invents another first-level search or installation path.

**Independent Test**: Inject deterministic acquisition outcomes for local hit, controlled creation fallback, pending remote confirmation, and failure, then verify the auto-composition result records the acquisition source and obeys stop/save behavior.

**Acceptance Scenarios**:

1. **Given** acquisition returns `local_hit`, **When** composition continues, **Then** the definition references that local first-level skill and the explanation records local reuse.
2. **Given** acquisition returns `local_create_fallback`, **When** composition continues, **Then** the definition references the created runnable first-level skill and the explanation records fallback provenance.
3. **Given** acquisition returns remote confirmation required, dependency confirmation required, or failed, **When** composition evaluates acquisition, **Then** it returns a structured acquisition failure or pending decision and does not assemble, execute, or save.

---

### User Story 3 - Explain And Bound Failures (Priority: P2)

As an operator, I need a bounded explanation and stable failure stage for every unsuccessful auto-composition attempt, so validation and troubleshooting are possible without exposing secrets or raw provider payloads.

**Why this priority**: This slice introduces LLM planning and multi-service choreography, so failures must be traceable and safe.

**Independent Test**: Force LLM unavailable, invalid plan, acquisition failure, assembly failure, execution validation failure, and personal-space save failure, then verify stable stages, codes, details, and explanation steps.

**Acceptance Scenarios**:

1. **Given** the LLM is not configured or returns invalid JSON, **When** composition starts, **Then** the result fails at `llm_unavailable` or `planning_failed` with bounded details.
2. **Given** assembly or definition validation fails, **When** composition receives the failure, **Then** it returns `definition_invalid` and does not execute or save.
3. **Given** execution validation fails, **When** composition receives the P2-3 failure, **Then** it returns `execution_validation_failed` and does not save.
4. **Given** personal-space save fails after validation, **When** composition handles the save result, **Then** it returns `save_failed` while preserving the created second-level skill id and validation evidence.

---

### User Story 4 - Keep Runtime And Documentation Boundaries Clear (Priority: P3)

As a maintainer, I need runtime/API adapters, docs, and validation runbooks to show P2-5 is only automatic creation/save, so later P2-6/P2-7/P3 work stays correctly ordered.

**Why this priority**: P2-5 is close to future retrieval, scheduling, and memory work; explicit docs prevent scope drift.

**Independent Test**: Review docs and import/runtime tool tests to verify adapters are thin, module ownership is unchanged, and P2-6/P2-7/P3/P4 are deferred.

**Acceptance Scenarios**:

1. **Given** runtime tools import, **When** `second_level_skill_auto_compose_create` is invoked, **Then** it delegates to `modules.skill_lifecycle.public_api` and returns the same contract.
2. **Given** roadmap docs are updated, **When** a maintainer reads them, **Then** P2-5 is marked complete only for automatic creation/save and P2-6/P2-7 remain future work.

### Edge Cases

- LLM configuration is missing, credentials are invalid, the provider times out, or the response is non-JSON.
- LLM proposes zero first-level skill needs, too many needs, missing metadata, or an unsupported execution policy.
- P2-2 returns pending remote confirmation or dependency confirmation.
- P2-2 returns a first-level skill that later fails P2-3 assembly validation.
- P2-3 execution fails or returns bounded failure.
- Personal-space save fails after validation has already created a formal second-level definition.
- Real remote provider/network validation is blocked by sandbox, credential, proxy, dependency, or provider issues.

## Core Workflow *(mandatory)*

- **Trigger**: A caller submits a natural-language need with user id, validation inputs, save preference, and allowed acquisition settings.
- **Main path**:
  1. Validate the request and initialize an explanation trace.
  2. Ask the configured real LLM/planning logic to produce a bounded composition plan with second-level metadata, first-level acquisition needs, execution policy, and input/output contract.
  3. For each first-level need, call P2-2 `acquire_first_level_skill`; stop on pending confirmation or failed acquisition.
  4. Call P2-3 `assemble_second_level_skill` with acquisition results to persist a formal second-level definition.
  5. Call P2-3 `execute_second_level_skill` with validation inputs to prove the definition runs.
  6. If validation succeeds and `auto_save=true`, call P2-4 personal-space save with the generated second-level skill id.
  7. Return result with definition, acquisition summaries, validation evidence, save decision/result, and explanation chain.
- **Affected modules**: `shared/schemas`, `modules/skill_lifecycle`, `modules/personal_space` through public API only, `modules/orchestration/runtime/tools`, optional thin `modules/orchestration/api` route, `tests/skill_library`, `tests/personal_space`, docs/specs.
- **Failure and partial-result behavior**: Failures are structured, bounded, non-secret, and stop before unsafe later stages. A successfully created definition may be returned when save fails, but a failed validation must never be saved. Remote/network blockers must be recorded as blockers rather than mocked as success.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST define shared P2-5 request, result, failure, explanation, validation, and save decision contracts.
- **FR-002**: Request MUST accept natural-language `user_need`, `user_id`, validation inputs, `auto_save`, optional display metadata, allowed first-level acquisition switches, and bounded planning limits.
- **FR-003**: System MUST provide an auto-composition service under `modules/skill_lifecycle`.
- **FR-004**: The service MUST use real LLM/planning logic for the natural-language decomposition path and MUST return structured LLM/planning failure when unavailable.
- **FR-005**: The LLM plan MUST be validated into bounded second-level metadata, first-level acquisition needs, input contract, output contract, and execution policy before acquisition starts.
- **FR-006**: The service MUST call existing P2-2 `acquire_first_level_skill` for every required first-level skill need.
- **FR-007**: The service MUST NOT implement independent local first-level search, remote install, dependency installation, or local first-level creation fallback.
- **FR-008**: Pending remote confirmation or dependency confirmation MUST stop composition and return structured pending/acquisition failure without assembly, execution, or save.
- **FR-009**: Successful `local_hit`, `remote_install`, or `local_create_fallback` acquisition results MUST be eligible inputs to assembly.
- **FR-010**: The service MUST generate a formal P2-3 `SecondLevelSkillDefinition` only by calling existing `assemble_second_level_skill`.
- **FR-011**: The generated second-level definition MUST be loadable, executable, and distinct from personal-space assets or one-time run results.
- **FR-012**: The service MUST validate execution only by calling existing `execute_second_level_skill`.
- **FR-013**: Execution validation failure MUST prevent saving and return `execution_validation_failed`.
- **FR-014**: When validation succeeds and `auto_save=true`, the service MUST save through `modules.personal_space.public_api.save_second_level_skill_asset`.
- **FR-015**: Saved personal-space assets MUST reference the generated `source_second_level_skill_id`; they MUST NOT store a one-time run result as a reusable skill.
- **FR-016**: When validation succeeds and `auto_save=false`, the service MUST return a clear save decision and the generated second-level skill id.
- **FR-017**: Save failures MUST return structured `save_failed` while preserving bounded definition and validation evidence.
- **FR-018**: Explanation MUST include decomposition rationale, first-level skill need summaries, acquisition source/status for each first-level skill, definition creation, validation status, and save decision.
- **FR-019**: Failures MUST cover at least contract validation, LLM unavailable/planning failure, first-level acquisition failure, definition invalid/assembly failure, execution validation failure, and save failure.
- **FR-020**: Runtime tool `second_level_skill_auto_compose_create` MUST expose the P2-5 contract and delegate to `modules.skill_lifecycle.public_api`.
- **FR-021**: If an HTTP endpoint is added, it MUST be a thin adapter over the same public API contract.
- **FR-022**: Automated tests MUST cover success save, no-save decision, local first-level reuse, creation fallback, pending acquisition, acquisition failure, LLM failure, invalid definition, execution validation failure, save failure, explanation chain, runtime tool, API adapter if present, and import/startup checks.
- **FR-023**: Real-scene validation MUST use a configured real LLM and must not use mocks to claim LLM or remote provider success.
- **FR-024**: Real remote SkillsMP validation MUST be attempted with configured environment when the scenario requires remote first-level skill acquisition, with escalation retry for sandbox/network failures.
- **FR-025**: Documentation MUST update P2 roadmap/current facts and module boundary docs to mark P2-5 complete while deferring P2-6 and P2-7.

### Key Entities *(include if feature involves data)*

- **SecondLevelAutoCompositionRequest**: Caller intent, user id, validation inputs, save preference, acquisition policy, and planning bounds.
- **SecondLevelCompositionPlan**: LLM-generated bounded plan containing second-level metadata, first-level skill needs, contracts, policy, and rationale.
- **SecondLevelCompositionExplanationStep**: Safe trace step describing planning, acquisition, assembly, validation, and save decisions.
- **SecondLevelAutoCompositionResult**: Successful or partially successful output containing definition, acquisition summaries, validation evidence, save decision/result, and explanation.
- **SecondLevelAutoCompositionFailure**: Structured bounded failure with stage, code, message, details, recoverability, and explanation.

### Governance Requirements *(include if applicable)*

- **GR-001**: Skill lifecycle ownership MUST remain in `modules/skill_lifecycle`; personal asset ownership MUST remain in `modules/personal_space`.
- **GR-002**: API/runtime adapters MUST remain thin and MUST NOT own composition business logic.
- **GR-003**: `modules/data_ingest` MUST remain limited to data source connectors/adapters and MUST NOT regain skill lifecycle ownership.
- **GR-004**: Explanation and failure details MUST NOT expose secrets, raw provider payloads, raw stack traces, or unrestricted local paths.
- **GR-005**: P2-5 MUST NOT implement P2-6 triggers, P2-7 local second-level retrieval, P3 memory/recommendation/learning, or P4 identity/Market.
- **GR-006**: Real validation blockers MUST identify missing env presence, request target, failure stage, error type, and whether escalation retry occurred.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A natural-language need using a local reusable first-level skill creates a formal second-level skill, validates execution, saves to personal space, and can be listed, detailed, and executed from personal space.
- **SC-002**: Acquisition fallback tests prove P2-5 reuses P2-2 `local_create_fallback` and does not directly create first-level skills.
- **SC-003**: Execution validation failure tests prove no personal-space asset is saved.
- **SC-004**: Save failure tests return `save_failed` with the generated second-level skill id and validation evidence.
- **SC-005**: Explanation tests prove the result includes planning rationale, acquisition sources, validation status, and save decision.
- **SC-006**: P2-1/P2-2/P2-3/P2-4/014 regression tests and import/startup checks pass.
- **SC-007**: Real validation records a real LLM attempt and either a successful closed loop or explicit non-mock blocker details.
- **SC-008**: Docs and quickstart clearly describe completed P2-5 scope and defer P2-6/P2-7/P3/P4.

## Assumptions

- The minimum P2-5 MVP may validate a single first-level skill composition when the LLM plan identifies one required capability; multi-step sequential composition remains bounded to existing P2-3 explicit sequential policy.
- Unit tests may inject deterministic fake planner/acquisition/execution/save callables, but live validation must use real configured services.
- `user_id` remains explicit because authentication and identity are out of scope.
- Existing P2-2 remote confirmation gates remain authoritative; P2-5 will not auto-confirm remote installs.
