# Feature Specification: Skill Creation Framework + Controlled First-level Skill Sample

**Feature Branch**: `008-skill-creation-framework`  
**Created**: 2026-04-24  
**Status**: Draft  
**Input**: User description: "P2-1：通用 Skill Creation Framework + 受控最小一级 Skill 创建样例。先把一级 skill 创建、注册、最小校验、最小执行验证收敛成正式 framework，并用一个受控 Mock DataResult 样例证明创建产物能被 registry 正式识别、通过 eligibility/runnable 检查、并完成一次最小执行验证。严格保持边界，不进入 P2-2 检索/获取闭环、P2-3 二级 skill 组装执行、P2-4 二级检索、P2-5 资产化、P2-6 Market/Scheduler 扩展或 P3 自动编排/记忆/学习。"

## Product Fit & Scope *(mandatory)*

**Uniflo Goal Alignment**: This slice starts P2 by turning skill production from scattered helper behavior into one governed creation workflow. It strengthens Uniflo's skill supply foundation without reopening the shipped P1 run mainline or jumping ahead to retrieval, second-level skill assembly, or assetization.

**Problem / Context**: The repository already contains partial creation-related building blocks:

- `SkillFactory` can generate local skill bundle files
- `LocalSkillLibrary` can scan, import, and register local skill bundles
- local skill source eligibility can determine whether an installed skill is runnable
- `SkillEngineExecuteTool` can parse and execute a registered skill

These pieces are currently distributed across unrelated call sites and do not form one formal, acceptance-ready skill creation framework. Current creation behavior can produce a bundle, but there is no single service contract that guarantees a controlled request can produce a registered, eligible, minimally verified first-level skill with structured success or structured failure semantics.

**Why This Slice Now**: P1 is already complete and accepted as `create -> plan -> auto skill select/bind -> approve -> execute -> checkpoint query -> recover`. P2 now begins with skill supply closure in the correct order. Before any local-first/remote-first retrieval and acquisition fallback can be formalized in `P2-2`, the repository needs one official creation framework that can act as the "create local first-level skill" endpoint for future fallback behavior.

**In Scope**:

- Add one formal service-layer `SkillCreationFramework` flow under `modules/data_ingest/skill_registry`
- Define structured request, success result, and failure result contracts for controlled first-level skill creation
- Reuse the existing local skill bundle generation, registry persistence, eligibility check, and execution runtime through one coordinated creation workflow
- Generate one controlled `Mock DataResult` first-level skill sample using a controlled template and controlled inputs
- Automatically perform registration, eligibility/runnable validation, and one real minimal execution verification after creation
- Return structured success and structured failure data with explicit stage classification
- Add automated regression tests and a real-scene validation runbook for this creation framework
- Update documentation so the repository clearly describes this as a controlled sample and not arbitrary requirement-driven skill generation

**Out of Scope**:

- Local -> remote -> install -> create fallback chains for first-level skill retrieval/acquisition
- Second-level skill assembly, execution contracts, or second-level retrieval
- Asset save flows, personal space lifecycle, Market publishing/install, or Scheduler expansion
- Routing fairness cleanup, legacy manifest migration, checkpoint lifecycle expansion, or P1 mainline redesign
- Open-ended requirement interpretation, automatic capability decomposition, or arbitrary skill synthesis from free-form requests

**External References** *(required if inspired by another project)*:

- `docs/architecture/p1_closeout_and_acceptance.md` -> Extend -> Preserve P1 as completed and keep this work strictly inside P2-1
- `docs/feature_requirements/roadmap/core_function_requirements.md` -> Adapt -> Use the documented P2 ordering where creation framework precedes retrieval/acquisition and second-level assembly
- Existing repository skill registry/runtime modules -> Reuse -> Consolidate already shipped local skill generation, registry, and execution primitives without copying external platform designs

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Create Through One Formal Framework (Priority: P1)

As a maintainer or service caller, I need one official first-level skill creation entrypoint that accepts a controlled request and returns a structured outcome, so skill creation no longer depends on scattered helper calls.

**Why this priority**: This is the foundation for all later P2 skill supply work. Without a formal framework, future creation fallback remains ad hoc and not acceptance-ready.

**Independent Test**: Call the new creation framework with a valid controlled request and verify it returns a structured success object containing manifest, registered path, eligibility result, execution verification result, and created file references.

**Acceptance Scenarios**:

1. **Given** a valid controlled creation request for a supported platform/category pair, **When** the framework runs, **Then** it generates a bundle from the controlled template, registers it into the local skill library, validates eligibility, performs minimal execution verification, and returns a structured success result.
2. **Given** an invalid request or unsupported controlled input, **When** the framework runs, **Then** it returns a structured failure object with explicit stage, error code, recoverability flag, and bounded details instead of partial silent output.
3. **Given** an already existing skill target, **When** the same controlled request is submitted again, **Then** the framework returns a structured creation failure rather than overwriting the existing skill silently.

---

### User Story 2 - Prove the Framework With a Controlled First-level Sample (Priority: P2)

As a maintainer validating P2-1, I need one controlled Mock DataResult sample that really runs through creation, registration, eligibility, and execution verification, so the framework is proven usable rather than remaining an internal shell.

**Why this priority**: The slice is not complete if it only generates schema, directory structure, or manifest files. The controlled sample is the acceptance proof that the framework is real.

**Independent Test**: Create the controlled sample skill for `weather/forecast` with `adapter_name=mock`, then confirm the registry recognizes it and that `skill_engine_execute` can run it successfully with a minimal query.

**Acceptance Scenarios**:

1. **Given** the controlled sample request, **When** the creation framework completes successfully, **Then** the resulting skill is stored under `skills/user/<skill_id>/` with `SKILL.md`, `skill.json`, `manifest.json`, and `adapter_config.json`.
2. **Given** the registered controlled sample, **When** the local skill registry and local eligibility source inspect it, **Then** the skill is recognized as installed and runnable.
3. **Given** the registered controlled sample, **When** minimal execution verification runs through `SkillEngineExecuteTool`, **Then** it produces a successful execution report and a valid `DataResult@v1` payload.

---

### User Story 3 - Lock the Boundary and Validation Story (Priority: P3)

As a maintainer continuing P2 later, I need documentation, tests, and runbook evidence that make the P2-1 boundary explicit, so this slice does not get confused with retrieval, second-level assembly, assetization, or orchestration work.

**Why this priority**: P2 has a strict order. If this slice's boundary is not explicit, later work will regress into scope confusion.

**Independent Test**: Review the updated docs and quickstart, then verify they describe the controlled sample, enumerate the automated coverage, and clearly defer P2-2 through P3 work.

**Acceptance Scenarios**:

1. **Given** the new docs for the creation framework, **When** a maintainer reads them, **Then** they can distinguish controlled creation from arbitrary automatic skill generation.
2. **Given** the automated regression suite, **When** it is executed, **Then** it covers framework success, structured failure, registry compatibility, eligibility/runnable checks, and execution verification.
3. **Given** the quickstart real-scene validation flow, **When** it is followed, **Then** it documents the exact creation, registration, validation, and execution verification steps for the controlled sample without expanding into retrieval or second-level workflows.

### Edge Cases

- What happens when the creation request uses an unsupported platform/category combination or a target root outside the controlled local skill roots?
- How does the framework behave when the generated skill files are valid enough to register but fail eligibility or execution verification?
- What happens when the request omits capability metadata and the framework must decide whether to backfill minimum required capability fields?
- How does the framework report a duplicate `skill_id` or existing target directory without partially overwriting the previously registered skill?
- What happens when execution verification returns a tool-level failure or a non-`DataResult@v1` output even though bundle generation succeeded?

## Core Workflow *(mandatory)*

- **Trigger**: A service caller submits a structured `SkillCreationRequest` with `creation_mode=controlled_template` and a supported first-level skill shape.
- **Main path**:
  1. Validate the creation request contract, supported platform/category pair, target root, and controlled-template constraints.
  2. Build a skill bundle from the controlled template using existing skill bundle generation primitives.
  3. Backfill required metadata such as capability declaration, source metadata, installed metadata, and local target path.
  4. Register the bundle into the local skill library under `skills/user/`.
  5. Query local eligibility/runnable state for the new skill through the local skill source.
  6. Execute one minimal verification run through `SkillEngineExecuteTool` using controlled verification inputs.
  7. Return a structured success result with manifest, registration evidence, eligibility evidence, execution verification evidence, and created files.
  8. If any stage fails, return a structured failure result with explicit stage classification and bounded details; stages after the failure do not continue.
- **Affected modules**:
  - `modules/data_ingest/skill_registry/` owns the new creation framework service, controlled-template bundle building, and registry coordination
  - `shared/schemas/` may gain additive contracts for creation request/result/failure payloads
  - `modules/data_ingest/skill_registry/sources/local.py` remains the eligibility/runnable fact source
  - `modules/orchestration/skill_runtime/tools.py` remains the execution verification entrypoint
  - `tests/skill_library/` and related service tests own regression coverage
  - `skills/README.md` and new design/usage docs capture the framework boundary and controlled sample semantics
- **Failure and partial-result behavior**:
  - Contract violations and unsupported inputs fail before any skill files are persisted
  - Template generation failure returns a structured failure without registration
  - Registration, eligibility, and execution verification failures each map to their own stage-specific structured failure
  - The framework must keep details bounded and must not expose secrets, raw provider payloads, or uncontrolled local execution internals
  - This slice does not introduce fallback retrieval, retries across remote sources, second-level skill assembly, or background execution

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST provide one formal creation service entry for controlled first-level skill creation under `modules/data_ingest/skill_registry`.
- **FR-002**: System MUST accept a structured `SkillCreationRequest` that includes `creation_mode`, `platform`, `category`, `name`, `description`, `adapter_name`, capability inputs or equivalent minimum capability declaration, verification inputs, and an optional controlled `target_root`.
- **FR-003**: System MUST support `creation_mode=controlled_template` as the acceptance mode for this slice.
- **FR-004**: System MUST reject unsupported creation modes, unsupported platform/category values, and target roots outside the controlled local skill roots with a structured creation failure.
- **FR-005**: System MUST generate skill artifacts from a controlled template that produces a single-step `data_ingest_fetch` first-level skill.
- **FR-006**: System MUST backfill the minimum required manifest metadata, including source metadata and capability metadata needed for runnable first-level skill recognition.
- **FR-007**: System MUST register newly created skills into the local skill library under `skills/user/` unless a supported controlled override is explicitly provided.
- **FR-008**: System MUST detect duplicate or existing target skills and return a structured creation failure instead of silently overwriting the existing bundle.
- **FR-009**: System MUST perform a post-registration eligibility/runnable check through the local skill source as part of the creation workflow.
- **FR-010**: System MUST perform one minimal execution verification through `SkillEngineExecuteTool` as part of successful creation completion.
- **FR-011**: System MUST require the controlled sample and controlled-template skills in this slice to emit a valid `DataResult@v1` payload during minimal execution verification.
- **FR-012**: System MUST return a structured `SkillCreationResult` containing creation status, manifest, skill path, registration evidence, eligibility evidence, execution verification evidence, and created file references when creation succeeds.
- **FR-013**: System MUST return a structured `SkillCreationFailure` containing `error_code`, `message`, `stage`, bounded `details`, and `recoverable` when creation fails.
- **FR-014**: System MUST classify creation failures into at least `contract_validation_failed`, `template_generation_failed`, `registration_failed`, `eligibility_failed`, and `execution_verification_failed`.
- **FR-015**: System MUST keep the controlled sample limited to a Mock DataResult first-level skill and MUST NOT attempt arbitrary requirement-driven skill synthesis.
- **FR-016**: System MUST provide one accepted controlled sample for `weather/forecast` with `adapter_name=mock` and explicit `single_skill_run` capability coverage.
- **FR-017**: System MUST ensure the controlled sample can be recognized by the existing local skill registry after creation.
- **FR-018**: System MUST ensure the controlled sample can pass local eligibility/runnable checks after registration.
- **FR-019**: System MUST ensure the controlled sample can complete one successful minimal execution verification using controlled inputs.
- **FR-020**: System MUST preserve compatibility for existing default skills, including `skills/default/meituan-travel`, and existing legacy capability coercion behavior.
- **FR-021**: System MUST include automated regression coverage for success paths, duplicate/create failure paths, invalid-input failure paths, eligibility failure paths, execution verification failure paths, and registry compatibility.
- **FR-022**: System MUST document the real-scene validation flow and the boundary between `P2-1` and later `P2-2` through `P3` slices.

### Key Entities *(include if feature involves data)*

- **SkillCreationRequest**: Structured input for the controlled creation workflow, including mode, skill identity fields, metadata, and verification inputs.
- **SkillCreationResult**: Structured success object describing the created skill, file outputs, registration state, eligibility outcome, and execution verification evidence.
- **SkillCreationFailure**: Structured failure object containing bounded diagnostics, stage classification, and recoverability.
- **Controlled Template Bundle**: The internally generated first-level skill bundle produced from the accepted controlled template for this slice.
- **Controlled First-level Sample**: The acceptance sample skill created through the framework for `weather/forecast` with mock-backed `DataResult` verification.

### Governance Requirements *(include if applicable)*

- **GR-001**: This slice MUST remain inside `P2-1` and MUST NOT absorb `P2-2` retrieval/acquisition closure, `P2-3` second-level assembly/execution, `P2-4` second-level retrieval, `P2-5` assetization, `P2-6` Market/Scheduler expansion, or `P3` orchestration/memory/learning work.
- **GR-002**: The framework MUST be a real usable creation path and MUST NOT stop at schema, manifest, or directory generation without registration and execution proof.
- **GR-003**: Documentation and runtime behavior MUST describe the sample as a controlled creation sample, not as arbitrary requirement-driven automatic skill generation.
- **GR-004**: Existing P1 run mainline behavior and accepted post-P1 follow-up boundaries MUST remain unchanged by this slice.
- **GR-005**: Creation results and failures MUST remain privacy-safe and MUST NOT expose secrets, raw provider payloads, or unrestricted local execution internals.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A controlled first-level skill creation request completes end-to-end through one formal framework and returns a structured success result instead of requiring direct helper orchestration.
- **SC-002**: The controlled sample successfully produces a registered local skill bundle that is recognized by the local registry and passes local eligibility/runnable verification in 100% of covered acceptance tests.
- **SC-003**: Covered successful creation runs complete one minimal execution verification and produce valid `DataResult@v1` output plus execution evidence for every tested controlled sample run.
- **SC-004**: Covered invalid-input, duplicate-target, eligibility-failure, and execution-verification-failure tests each return structured failure objects with explicit stage classification rather than silent partial outcomes.
- **SC-005**: Existing compatibility coverage for repository default skills and legacy capability coercion continues to pass after the framework is added.
- **SC-006**: Updated docs and quickstart clearly state the boundary that `P2-1` provides controlled creation only and does not yet provide retrieval/acquisition, second-level assembly, assetization, or orchestration.

## Assumptions

- The next sequential spec directory is `specs/008-skill-creation-framework`.
- `skills/user/` remains the default controlled local target root for created first-level skills in this slice.
- The accepted controlled sample uses `platform=weather`, `category=forecast`, and `adapter_name=mock`.
- Existing local skill registry and skill runtime components are stable enough to be reused as the creation framework's registration and execution-verification dependencies.
- This slice may minimally refactor current creation-related helpers to support the framework, but it does not formalize retrieval/acquisition fallback behavior yet.
