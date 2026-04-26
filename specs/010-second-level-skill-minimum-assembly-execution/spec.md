# Feature Specification: Second-level Skill Minimum Assembly / Execution

**Feature Branch**: `codex/010-second-level-skill-minimum-assembly-execution`  
**Created**: 2026-04-24  
**Status**: Draft  
**Input**: User description: "P2-3: 二级 Skill 最小组装 / 执行闭环。将已有一级 skill 或 P2-2 acquisition 结果组装成正式、可引用、可执行、可审计的最小二级 skill 对象；不做完整二级 skill 检索、Market、Scheduler、资产化或 P3 自动编排。"

## Product Fit & Scope *(mandatory)*

**Uniflo Goal Alignment**: This slice gives Uniflo the first formal second-level skill object. It turns first-level skill supply from P2-2 into a reusable executable object boundary without reopening the accepted P1 run mainline or starting P3 orchestration.

**Problem / Context**: P1 can create, plan, bind one skill, execute, query checkpoints, and recover. P2-1 created a governed first-level skill creation framework. P2-2 completed first-level local/remote/acquisition supply. The repository also has older second-level asset/template prototypes, but those save completed runs and do not define a formal executable second-level skill object with explicit assembly, execution, artifact, and audit relations.

**Why This Slice Now**: Complete second-level retrieval cannot be done as a local-only half chain. The platform first needs a minimum second-level object that can be assembled, referenced, executed, and explained. Full second-level retrieval is deferred until local asset pool and Market capabilities can support the complete chain.

**In Scope**:

- Define a minimum second-level skill schema/contract.
- Assemble caller-declared runnable first-level skill refs into one local second-level definition.
- Accept assembly input from explicit first-level skill ids or successful P2-2 `SkillAcquisitionResult` objects.
- Persist the definition under a distinct local second-level root.
- Execute the second-level skill through an explicit service/public API/runtime tool.
- During execution, call the referenced first-level skills in declaration order and return structured output.
- Record source run/acquisition refs, produced artifact refs, and audit relation refs.
- Provide a real weather/forecast example proving the object can be referenced, run, and audited.
- Update docs, roadmap, and spec-kit artifacts with the new P2 order.

**Out of Scope**:

- Complete second-level retrieval/acquisition.
- "Try second-level first, then fallback to first-level acquisition" user interaction.
- Market remote second-level search, publish, install, or governance.
- Scheduler.
- Full personal-space asset lifecycle, except local definition persistence required for execution.
- P3 automatic orchestration: no task splitting, automatic multi-skill selection, dependency graphing, pipeline execution, memory, recommendation, feedback, or learning.
- Rewriting P1 run mainline or changing P2-1/P2-2 semantics.

**External References**:

- `docs/architecture/p1_closeout_and_acceptance.md` -> Preserve -> Keep P1 complete and unchanged.
- `docs/architecture/skill_creation_framework.md` -> Reuse -> P2-1 remains controlled first-level creation only.
- `docs/architecture/first_level_skill_acquisition.md` -> Reuse -> P2-2 acquisition result can feed assembly.
- `docs/feature_requirements/roadmap/core_function_requirements.md` -> Update -> Reorder later P2 slices so complete second-level retrieval waits for asset and Market foundations.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Assemble a Formal Second-level Skill Object (Priority: P1)

As a service caller, I need to assemble a runnable first-level skill into a formal second-level skill definition, so the result is a reusable object rather than a normal run record.

**Independent Test**: Assemble a local runnable weather/forecast first-level skill and verify the result contains a persisted definition with identity, user goal, first-level refs, input/output contracts, execution policy, source refs, creator, status, and timestamps.

**Acceptance Scenarios**:

1. **Given** a runnable first-level skill id, **When** assembly runs, **Then** a local second-level definition is created and can be loaded by id.
2. **Given** a successful P2-2 acquisition result, **When** assembly runs, **Then** the acquired first-level skill is captured as the source first-level ref and acquisition provenance is recorded.
3. **Given** zero refs or a ref count that does not match the declared execution policy, **When** assembly runs, **Then** the request fails with bounded diagnostics.
4. **Given** three explicit runnable refs from local retrieval, remote install, and direct creation, **When** assembly runs with `explicit_sequential_first_level_skills`, **Then** the second-level definition persists all three refs and source metadata without auto-selecting or searching skills.

---

### User Story 2 - Execute Through the Second-level Entry (Priority: P1)

As a service or runtime-tool caller, I need to execute the second-level skill through its own entrypoint, so execution proves the object is runnable and not only persisted metadata.

**Independent Test**: Execute the assembled weather second-level skill and verify it calls the underlying first-level skill through the skill engine, returns structured output, and records the execution run id.

**Acceptance Scenarios**:

1. **Given** a valid second-level skill definition, **When** execution runs with a valid input query, **Then** it invokes the referenced first-level skills in definition order and returns success with output summary.
2. **Given** a missing or inactive definition, **When** execution runs, **Then** it returns bounded failure without raw traceback.
3. **Given** input that violates the declared input contract, **When** execution runs, **Then** it returns bounded failure before invoking the first-level skill.
4. **Given** underlying first-level execution fails, **When** execution returns, **Then** the failure is bounded and does not expose secrets, raw provider payload, or unrestricted paths.

---

### User Story 3 - Prove Artifact and Audit Relations (Priority: P2)

As a maintainer, I need source and execution relations to be queryable, so later asset, Market, and retrieval work can trust the second-level object lineage.

**Independent Test**: After successful execution, query the run store for artifact refs and audit relation refs and verify relations for used first-level skill, used second-level skill, source acquisition/run refs, and produced artifact.

**Acceptance Scenarios**:

1. **Given** an assembled second-level skill with source refs, **When** it is executed, **Then** the execution run stores `second_level_skill_id` and source metadata.
2. **Given** execution succeeds, **When** audit refs are queried, **Then** they include used first-level skill relations for each ref, used second-level skill, and produced artifact relations.
3. **Given** assembly came from a P2-2 acquisition result, **When** audit refs are queried, **Then** acquisition provenance is represented as bounded relation metadata.

---

### User Story 4 - Lock Boundary and Roadmap Order (Priority: P3)

As a maintainer, I need docs and tests to prove P2-3 does not become second-level retrieval or P3 orchestration, so future work remains correctly ordered.

**Independent Test**: Automated tests prove the service does not call second-level search, Market, remote retrieval, task splitting, or automatic multi-skill composition.

**Acceptance Scenarios**:

1. **Given** assembly is requested, **When** the service runs, **Then** it only validates supplied refs and does not search second-level skills.
2. **Given** multiple first-level refs are supplied without an explicit sequential policy and expected count, **When** assembly runs, **Then** it fails instead of inferring a multi-skill pipeline.
3. **Given** roadmap docs are read, **When** the P2 order is inspected, **Then** complete second-level retrieval is explicitly deferred until after local assetization and Market/Scheduler minimum expansion.

### Edge Cases

- Missing first-level skill id.
- Existing first-level skill bundle cannot be loaded.
- Local source reports the first-level skill is not runnable.
- P2-2 acquisition result has no successful runnable skill.
- Assembly request includes a ref count that does not match the explicit policy.
- Definition file is missing, malformed, or inactive.
- Required input key is missing.
- Underlying first-level skill execution fails.
- Artifact or audit writes fail after execution completes.

## Core Workflow *(mandatory)*

- **Trigger**: A service/public API/runtime tool caller submits a structured assembly request with a user goal and explicit first-level skill refs or successful acquisition results.
- **Assembly path**:
  1. Validate contract, user goal, creator, execution policy, and explicit ref count.
  2. Load each first-level skill bundle from the local skill library.
  3. Check local eligibility/runnable state for each ref.
  4. Build a second-level definition with identity, contracts, policy, refs, status, and timestamps.
  5. Persist it under the local second-level root.
  6. Return structured success or bounded failure.
- **Execution path**:
  1. Load the second-level definition by id.
  2. Validate status and input contract.
  3. Create a run with `entry_type=second_level_skill_execution` and `second_level_skill_id`.
  4. Execute referenced first-level skills through `SkillEngineExecuteTool` in declaration order.
  5. Persist result artifact metadata and audit relation refs.
  6. Complete or fail the run with bounded result data.
- **Affected modules**:
  - `shared/schemas/second_level_skill.py`
  - `modules/data_ingest/skill_registry/second_level_service.py`
  - `modules/data_ingest/public_api.py`
  - `modules/orchestration/runtime/tools/skill_registry.py`
  - `modules/audit_trace/store/run_store.py` through existing run/artifact/relation APIs
  - `tests/skill_library/test_second_level_skill.py`
  - architecture, skills, roadmap, and spec-kit docs

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST define a formal minimum second-level skill contract including `second_level_skill_id`, name, description, user goal/intent, first-level refs, input contract, output contract, execution policy, source refs, created_at, created_by, and status.
- **FR-002**: System MUST distinguish second-level skill definitions from first-level skills, normal runs, workflow records, and asset records in docs and schemas.
- **FR-003**: Assembly MUST accept explicit runnable first-level skill ids and successful P2-2 `SkillAcquisitionResult` objects.
- **FR-004**: Assembly MUST reject zero refs or any ref count that does not match the declared execution policy.
- **FR-005**: Assembly MUST verify every first-level skill exists and is runnable through local registry/eligibility checks.
- **FR-006**: Assembly MUST persist second-level definitions under a distinct local root separate from `skills/default` and `skills/user`.
- **FR-007**: Execution MUST load second-level definitions by id and execute through a dedicated service/public API/runtime tool entrypoint.
- **FR-008**: Execution MUST call referenced first-level skills through the existing skill engine in declaration order.
- **FR-009**: Successful execution MUST write an execution run, result artifact ref, and audit relation refs.
- **FR-010**: Failure paths MUST return bounded failure without raw traceback, secrets, raw provider payload, or unrestricted paths.
- **FR-011**: P2-3 MUST NOT search second-level skills, call Market, call remote second-level retrieval, split tasks, auto-select skills, infer dependencies, or build an automatic pipeline.
- **FR-012**: Runtime imports for `modules.orchestration.runtime.tools.skill_registry`, `apps.api.main`, and the new second-level service/tool MUST pass.
- **FR-013**: Docs and roadmap MUST defer complete second-level retrieval until after local assetization and Market/Scheduler foundations.

### Key Entities

- **SecondLevelSkillDefinition**: Local executable object composed from caller-declared runnable first-level skills.
- **SecondLevelFirstLevelRef**: Reference to the underlying first-level skill and source/acquisition metadata.
- **SecondLevelSkillAssemblyRequest/Result/Failure**: Assembly contract and bounded outcomes.
- **SecondLevelSkillExecutionRequest/Result/Failure**: Execution contract and bounded outcomes.
- **SecondLevelExecutionPolicy**: Explicit policy proving this slice is caller-declared and non-orchestrating.

### Governance Requirements

- **GR-001**: This slice MUST stay inside P2-3 and MUST NOT implement P2-4/P2-5/P2-6/P3 behavior.
- **GR-002**: The second-level skill MUST be a formal executable object and MUST NOT be modeled as only a completed run, workflow record, or asset record.
- **GR-003**: All source, artifact, and audit data MUST remain bounded and privacy-safe.

## Success Criteria *(mandatory)*

- **SC-001**: A runnable local weather first-level skill assembles into a persisted second-level definition that can be loaded by id.
- **SC-002**: A successful P2-2 acquisition result assembles into a persisted second-level definition with acquisition provenance.
- **SC-003**: Executing the second-level skill calls the underlying first-level skills in order and returns structured success.
- **SC-004**: Artifact and audit relation refs are queryable after successful execution.
- **SC-005**: Missing skill, non-runnable skill, input mismatch, ref count mismatch, and first-level execution failure return bounded failures.
- **SC-006**: Tests prove no second-level retrieval, Market call, remote retrieval, task splitting, or multi-skill auto composition occurs.
- **SC-007**: Spec-kit artifacts, docs, quickstart, and roadmap reflect the P2-3 boundary and revised later P2 ordering.

## Assumptions

- `specs/010-second-level-skill-minimum-assembly-execution` is the feature directory.
- The accepted minimum execution policy supports single-ref compatibility and explicit sequential refs; the real acceptance scenario uses exactly three refs.
- Existing first-level weather/forecast skills generated during P2-1/P2-2 are acceptable real examples.
- Existing second-level asset/template APIs remain compatibility prototypes and are not the executable P2-3 object.
