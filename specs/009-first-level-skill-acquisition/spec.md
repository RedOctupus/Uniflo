# Feature Specification: First-level Skill Retrieval And Acquisition

**Feature Branch**: `009-first-level-skill-acquisition`
**Created**: 2026-04-24
**Status**: Draft
**Input**: User description: "P2-2: establish the first-level skill retrieval/acquisition loop. Search local first-level skills first, then remote first-level skills, install remote hits, fall back to P2-1 controlled local creation when remote also misses, and return structured explanation for hit, miss, install, create, failure, and blocked reasons. Do not enter second-level assembly, second-level retrieval, assetization, market/scheduler expansion, or P3 intelligence work."

## Product Fit & Scope *(mandatory)*

**Uniflo Goal Alignment**: This slice advances P2 skill supply by turning first-level skill availability into a governed, auditable loop. It lets Uniflo reuse an existing local skill when possible, acquire a remote first-level skill when available, and use the completed P2-1 creation framework only as the final fallback. It preserves the accepted P1 run mainline and does not introduce second-level skill orchestration.

**Problem / Context**: The repository already has local skill registry/search, remote source skeletons, remote install helpers, and the P2-1 `SkillCreationService`. These parts are still separate. Callers do not have one formal contract that explains why a first-level skill was found locally, why local search missed, why a remote source was selected or skipped, why installation happened, or why creation fallback was used.

**Why This Slice Now**: P2-1 has provided a stable controlled local creation fallback. The next required P2 step is the first-level supply loop. Without this P2-2 loop, later second-level assembly/retrieval work would depend on an unstable first-level skill source chain.

**In Scope**:

- Define a first-level skill retrieval/acquisition request, result, and explanation contract.
- Add one service-owned acquisition workflow that searches local first-level skills first.
- Search remote first-level sources only after local miss.
- Install a remote hit and verify the installed skill through the local source before returning success.
- Use P2-1 controlled creation framework when local and remote searches do not produce an installed runnable skill.
- Add a runtime tool entry that returns the same structured result as the service.
- Cover local hit, local miss, remote hit/install, remote miss/create fallback, install blocked, and bounded failure explanation branches with automated tests.
- Document real-scene validation using deterministic fake remote sources, with optional live SkillsMP/SkillHub validation when environment permits.

**Out of Scope**:

- Second-level skill minimum assembly or execution.
- "Try second-level skill first, then fall back to first-level skill" interaction.
- Saving results as second-level skills, personal space asset lifecycle, Market publish/browse expansion, Scheduler, memory, feedback, recommendation, learning, or automatic orchestration.
- Reopening P2-1 creation semantics beyond the minimum integration needed to call `SkillCreationService`.
- Adding HTTP API routes or user-facing CLI commands in this slice.

**External References** *(required if inspired by another project)*:

- `docs/feature_requirements/roadmap/core_function_requirements.md` -> Adapt -> Preserve the documented P2 order and implement only P2-2 first-level skill retrieval/acquisition.
- `docs/architecture/skill_creation_framework.md` -> Reuse -> Use P2-1 controlled creation as the fallback endpoint without broadening it into open-ended generation.
- Existing local/remote skill source modules -> Reuse -> Connect repository-native local, SkillsMP, SkillHub, and GitHub source interfaces through one Uniflo-specific acquisition contract.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Reuse Local First-level Skill (Priority: P1)

As a service caller, I need the system to search runnable local first-level skills before any remote or creation work, so existing local capabilities are reused and explained.

**Why this priority**: Local reuse is the first and safest step in the required P2-2 chain. It is the minimum useful acquisition behavior and prevents unnecessary remote calls or duplicate skill creation.

**Independent Test**: Provide a local library containing a matching runnable first-level skill, call the acquisition service, and verify it returns that skill with a `local_hit` explanation and no remote or creation fallback steps.

**Acceptance Scenarios**:

1. **Given** a local runnable first-level skill matching the request, **When** acquisition runs, **Then** it returns that skill and records `local_hit`.
2. **Given** a local hit, **When** acquisition completes, **Then** no remote source is searched and no local creation fallback is invoked.

---

### User Story 2 - Acquire Remote First-level Skill After Local Miss (Priority: P2)

As a service caller, I need local miss to proceed to remote first-level sources in a deterministic order and install a remote hit, so the system can reuse available external skills before creating a new local one.

**Why this priority**: Remote acquisition is the middle of the supply chain. It prevents unnecessary creation when an installable first-level skill already exists remotely.

**Independent Test**: Use an injected deterministic remote source that returns one installable match and installs it into a temporary local library; verify the result contains `local_miss`, `remote_hit`, and `remote_install`.

**Acceptance Scenarios**:

1. **Given** no local runnable match and a remote installable match, **When** acquisition runs, **Then** it installs the remote skill, verifies local eligibility, and returns the installed skill.
2. **Given** an install attempt is blocked, **When** acquisition continues, **Then** the result records bounded blocked/failure details and proceeds to creation fallback only when the request permits fallback.

---

### User Story 3 - Create Local First-level Skill After Local And Remote Miss (Priority: P3)

As a service caller, I need the system to call the P2-1 creation framework when neither local nor remote sources provide a runnable first-level skill, so first-level capability gaps can still be closed in a controlled way.

**Why this priority**: This completes the required P2-2 loop, but it depends on local and remote search semantics being stable first.

**Independent Test**: Use local and remote sources that return no matches, call acquisition with controlled creation inputs, and verify it returns a newly created skill with `local_create_fallback`.

**Acceptance Scenarios**:

1. **Given** local miss and remote miss, **When** acquisition runs with creation fallback enabled, **Then** it calls P2-1 creation and returns the created skill if creation succeeds.
2. **Given** creation fallback fails, **When** acquisition returns, **Then** it returns a bounded failure result with a `failure` explanation step and the creation failure stage summarized safely.

---

### User Story 4 - Explain Every Branch And Keep Boundary Visible (Priority: P4)

As a maintainer, I need structured explanations and documentation for the first-level acquisition chain, so future P2-3 and P2-4 work can depend on a clear first-level supply contract without scope confusion.

**Why this priority**: Explanation and documentation make the supply chain reviewable and prevent this slice from being mistaken for second-level skill work.

**Independent Test**: Inspect service/tool outputs and docs to confirm every accepted branch has a structured explanation step and the docs explicitly defer P2-3 and later work.

**Acceptance Scenarios**:

1. **Given** any acquisition outcome, **When** the result is serialized, **Then** each branch is represented by a known explanation stage with bounded reason and candidate/error summary.
2. **Given** repository documentation, **When** a maintainer reads the P2-2 page, **Then** they can distinguish first-level retrieval/acquisition from second-level assembly/retrieval and assetization.

### Edge Cases

- What happens when a remote source raises an exception or cannot be reached?
- What happens when a remote source returns candidates but installation does not produce a runnable local skill?
- What happens when GitHub is configured as a remote source without an explicit URL/source reference?
- What happens when creation fallback is requested without enough controlled creation inputs?
- What happens when local and remote candidates exist but do not match optional platform/category constraints?

## Core Workflow *(mandatory)*

- **Trigger**: A service or runtime tool caller submits a `SkillAcquisitionRequest` containing a user query and optional platform/category/creation fallback settings.
- **Main path**:
  1. Validate the acquisition request.
  2. Search local first-level skills through `LocalSkillSource`.
  3. If a local runnable candidate matches, return it with `local_hit`.
  4. If local search misses, record `local_miss` and search configured remote sources in deterministic order.
  5. Record `remote_hit` when a remote source returns installable candidates.
  6. Install the selected remote candidate through that source.
  7. Verify the installed skill through the local source and return it with `remote_install` if runnable.
  8. If remote sources miss or installation is blocked, record the relevant explanation and call P2-1 `SkillCreationService` when fallback is enabled.
  9. Return the created skill with `local_create_fallback`, or return bounded failure when all branches fail.
- **Affected modules**:
  - `shared/schemas/skill_acquisition.py` owns request/result/explanation contracts.
  - `modules/data_ingest/skill_registry/acquisition_service.py` owns first-level acquisition workflow policy.
  - `modules/data_ingest/public_api.py` exposes the service entry.
  - `modules/orchestration/runtime/tools/skill_registry.py` exposes the runtime tool entry.
  - Existing local/remote skill sources and `SkillCreationService` are reused.
  - `tests/skill_library/` owns regression coverage.
  - `docs/architecture/`, `skills/README.md`, and this spec's quickstart document boundary and validation.
- **Failure and partial-result behavior**:
  - Remote source exceptions become bounded explanation steps and do not expose raw provider payloads, secrets, stack traces, or uncontrolled paths.
  - GitHub keyword search is skipped unless an explicit GitHub URL/source reference is provided.
  - Installation blocked can continue to creation fallback when fallback is enabled; otherwise acquisition fails with bounded `failure`.
  - This slice does not retry remote sources indefinitely and does not assemble or execute second-level skills.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST provide a structured first-level `SkillAcquisitionRequest`, `SkillAcquisitionResult`, and `SkillAcquisitionExplanationStep` contract.
- **FR-002**: System MUST search local first-level skills before searching any remote source.
- **FR-003**: System MUST return a local runnable match without invoking remote search or creation fallback.
- **FR-004**: System MUST record `local_hit` when local search returns a selected runnable match.
- **FR-005**: System MUST record `local_miss` when local search returns no selected runnable match.
- **FR-006**: System MUST search remote sources only after local miss.
- **FR-007**: System MUST use default remote source order `skillsmp`, then `skillhub`; GitHub MUST require an explicit URL/source reference.
- **FR-008**: System MUST record `remote_hit` when a remote source returns an installable selected candidate.
- **FR-009**: System MUST install a selected remote candidate through the owning remote source and verify the installed skill through local eligibility.
- **FR-010**: System MUST record `remote_install` when remote installation produces a runnable local first-level skill.
- **FR-011**: System MUST record `remote_miss` when remote search produces no selected installable candidate.
- **FR-012**: System MUST call P2-1 controlled creation fallback when local search misses, remote acquisition does not produce a runnable skill, and fallback is enabled.
- **FR-013**: System MUST record `local_create_fallback` when creation fallback returns a created skill.
- **FR-014**: System MUST record `failure` with bounded blocked reason when validation, remote install, local eligibility, or creation fallback cannot produce a runnable skill.
- **FR-015**: System MUST expose one service/public API entry named `acquire_first_level_skill`.
- **FR-016**: System MUST expose one runtime tool entry that returns the same structured acquisition result as the service.
- **FR-017**: System MUST include automated coverage for local hit, local miss plus remote install, remote miss plus creation fallback, remote install blocked, and runtime tool serialization.
- **FR-018**: System MUST include deterministic fake-remote validation that does not require external network or credentials.
- **FR-019**: System MUST document optional live SkillsMP/SkillHub validation as environment-dependent evidence only.
- **FR-020**: System MUST preserve P2-1 creation framework behavior, existing local source behavior, and P1 run mainline behavior.

### Key Entities *(include if feature involves data)*

- **SkillAcquisitionRequest**: Structured request that captures query, optional first-level constraints, source ordering, explicit remote source reference, and controlled creation fallback inputs.
- **SkillAcquisitionResult**: Structured outcome that identifies whether acquisition succeeded locally, through remote install, through creation fallback, or failed.
- **SkillAcquisitionExplanationStep**: Bounded explanation item for each branch decision and blocked reason.
- **First-level Acquisition Service**: Service-owned workflow coordinator connecting local source, remote sources, install, local eligibility, and P2-1 creation fallback.

### Governance Requirements *(include if applicable)*

- **GR-001**: This slice MUST remain inside P2-2 and MUST NOT implement P2-3 second-level assembly/execution, P2-4 second-level retrieval, P2-5 assetization, P2-6 Market/Scheduler, or P3 intelligence work.
- **GR-002**: Explanation details MUST be bounded and MUST NOT expose secrets, raw provider payloads, stack traces, or unrestricted local paths.
- **GR-003**: The runtime tool MUST not become a second execution mainline; it only invokes first-level retrieval/acquisition and returns structured supply-chain evidence.
- **GR-004**: Live remote validation, when unavailable due to credentials or network, MUST be recorded as environment-blocked and MUST NOT replace deterministic validation.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Local-hit tests return an existing runnable local skill and include `local_hit` in 100% of covered runs without remote or creation calls.
- **SC-002**: Remote-hit tests install and verify a deterministic fake remote skill and include `local_miss`, `remote_hit`, and `remote_install` in 100% of covered runs.
- **SC-003**: Remote-miss tests call P2-1 creation fallback and include `local_miss`, `remote_miss`, and `local_create_fallback` in 100% of covered runs.
- **SC-004**: Blocked install and failed fallback tests return bounded `failure` explanation without raw provider payloads, secrets, or stack traces.
- **SC-005**: Runtime tool output validates against the same acquisition result contract used by the service.
- **SC-006**: Updated docs and quickstart clearly state P2-2 scope and defer P2-3 through P3 work.

## Assumptions

- The feature directory is `specs/009-first-level-skill-acquisition`.
- The default remote order is `skillsmp`, then `skillhub`.
- GitHub is only considered when callers provide an explicit GitHub URL/source reference.
- Deterministic fake remote sources are the required real-scene validation path; live remote validation is optional and environment-dependent.
- Creation fallback reuses P2-1 `SkillCreationService` and stays controlled-template only.
