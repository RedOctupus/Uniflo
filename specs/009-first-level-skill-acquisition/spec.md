# Feature Specification: First-level Skill Retrieval And Acquisition

**Feature Branch**: `009-first-level-skill-acquisition`
**Created**: 2026-04-24
**Updated**: 2026-04-24
**Status**: Acceptance Gap Completion + Remote Usability Gate
**Input**: User description: "Complete P2-2 acceptance gaps for first-level skill retrieval/acquisition. Accept natural-language needs, support independent local search, remote search, and creation fallback switches, require user confirmation before remote install, validate live LLM and SkillsMP behavior, and ensure confirmed remote installs are directly usable through dependency checks and minimum execution verification without entering P2-3 or later slices."

## Product Fit & Scope *(mandatory)*

**Uniflo Goal Alignment**: This slice completes the P2-2 first-level skill supply closure. It lets Uniflo turn a user's natural-language need into a first-level skill acquisition decision while preserving the accepted P1 run mainline and the P2 ordering: P2-1 creation framework -> P2-2 first-level retrieval/acquisition -> P2-3 second-level assembly/execution.

**Problem / Context**: The initial P2-2 implementation connected local search, remote source search/install, and P2-1 creation fallback. Acceptance gaps remain: callers cannot independently disable local/remote/create paths, remote hits install without explicit user confirmation, natural-language needs are not normalized before search, and live validation requirements are not represented in the contract or docs.

**Why This Slice Now**: P2-1 already provides a controlled creation fallback. P2-2 must now become a governed first-level supply chain before any second-level assembly or retrieval work can safely depend on it.

**In Scope**:

- Accept user natural-language needs for first-level skill acquisition and normalize them only enough to search/acquire a first-level skill.
- Provide independent switches for local search, remote search, and controlled local creation fallback.
- Search local runnable first-level skills first when local search is enabled.
- Search remote first-level sources only when remote search is enabled and local search missed or was disabled.
- Return a pending confirmation result when remote candidates are found; do not download or install until the caller confirms.
- Install a confirmed remote candidate, then verify it through local eligibility/runnable checks, dependency readiness, and minimum execution before returning success.
- When an installed remote skill has missing allowlisted dependencies, return a dependency confirmation result before installing those dependencies; never silently install external CLI/browser dependencies.
- Call P2-1 controlled creation fallback only when enabled and no enabled search/install path produced a runnable first-level skill, or when remote install is rejected/failed and fallback is enabled.
- Return structured explanations for hit, miss, disabled, pending remote confirmation, pending dependency confirmation, dependency install/reject, execution verification, install, create, bounded failure, and blocked reasons.
- Update the runtime tool, tests, docs, quickstart, and live validation notes for the completed P2-2 contract.

**Out of Scope**:

- P2-3 second-level skill minimum assembly or execution.
- P2-4 second-level retrieval/acquisition or "try second-level first" interaction.
- Saving results as second-level skills, personal space asset lifecycle, Market publish/browse, Scheduler, memory, feedback, recommendation, learning, or automatic orchestration.
- Rewriting P1 create/plan/select/bind/approve/execute/checkpoint/recover mainline.
- Broadening P2-1 into open-ended arbitrary skill generation.
- Adding new HTTP routes or user-facing CLI commands in this slice.
- Browser data acquisition via Playwright MCP, CAPTCHA bypass, account pools, or platform risk evasion.

**External References** *(required if inspired by another project)*:

- `docs/feature_requirements/roadmap/core_function_requirements.md` -> Adapt -> Preserve P2 ordering and implement only P2-2 first-level acquisition.
- `docs/architecture/skill_creation_framework.md` -> Reuse -> Use P2-1 controlled creation as fallback without changing its boundary.
- Existing local/remote skill source modules -> Reuse -> Keep source adapters primitive and place ordering/confirmation/explanation policy in the acquisition service.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Acquire From Natural-language Local Search (Priority: P1)

As a service or runtime-tool caller, I need to provide a natural-language need and have Uniflo search local runnable first-level skills first, so existing capabilities are reused before remote or creation work.

**Why this priority**: Local reuse is the safest and first required path. It must also prove that a natural-language need can find a relevant first-level skill without requiring an exact skill id.

**Independent Test**: Enable only local search, submit a natural-language weather need, and verify the service returns a runnable local skill with `local_hit` while remote search and creation fallback are not called.

**Acceptance Scenarios**:

1. **Given** local search is enabled and a local runnable first-level skill matches the natural-language need, **When** acquisition runs, **Then** the result is `local_hit` and no remote or creation path is called.
2. **Given** local search is disabled, **When** acquisition runs, **Then** the explanation records local search as disabled and no local search call is made.
3. **Given** local search is enabled but no runnable local skill matches, **When** acquisition continues, **Then** the explanation records `local_miss`.

---

### User Story 2 - Confirm Remote Acquisition Before Install (Priority: P2)

As a caller, I need remote hits to pause for explicit user confirmation before download or install, so remote acquisition remains governed and auditable.

**Why this priority**: Remote acquisition is the middle of the first-level supply chain. It must not perform side-effectful installs until the user confirms the selected candidate and its risks/boundaries.

**Independent Test**: Enable only remote search with a deterministic remote hit. Verify the first call returns `remote_confirmation_required` with candidate summary and zero install calls; then submit confirmation and verify install plus runnable validation returns `remote_install`.

**Acceptance Scenarios**:

1. **Given** remote search is enabled and a remote installable candidate matches, **When** acquisition runs without confirmation, **Then** the result requires confirmation and contains candidate/source/install-reason/risk summary without installing.
2. **Given** the caller confirms the pending remote candidate, **When** acquisition runs, **Then** the candidate is installed and local eligibility verifies runnable before `remote_install` is returned.
3. **Given** the caller rejects the pending candidate, **When** creation fallback is enabled, **Then** the system records rejection and proceeds to controlled local creation.
4. **Given** remote search is disabled, **When** acquisition runs, **Then** the explanation records remote search as disabled and no remote search or install call is made.

---

### User Story 3 - Controlled Local Creation Fallback (Priority: P3)

As a caller, I need the system to create a local first-level skill only when enabled and only after enabled search/install paths cannot produce a runnable skill, so capability gaps close through the P2-1 controlled framework.

**Why this priority**: Creation completes the first-level supply closure but must remain controlled and must not replace search or confirmation semantics.

**Independent Test**: Enable only creation fallback, disable local and remote search, submit a natural-language weather need, and verify P2-1 controlled creation creates, registers, checks eligibility, minimally verifies execution, and returns `local_create_fallback`.

**Acceptance Scenarios**:

1. **Given** creation fallback is enabled and local/remote paths do not produce a runnable skill, **When** acquisition continues, **Then** P2-1 controlled creation is called and `local_create_fallback` is returned on success.
2. **Given** creation fallback is disabled, **When** all enabled paths miss or fail, **Then** the explanation records creation fallback as disabled and the final result is a bounded failure.
3. **Given** creation fallback fails, **When** acquisition returns, **Then** the failure explains the creation stage safely without stack traces, secrets, raw provider payloads, or unrestricted paths.

---

### User Story 4 - Governed Explanation And Validation Evidence (Priority: P4)

As a maintainer, I need structured explanation and validation evidence for every path combination, so later P2-3/P2-4 work can rely on a stable first-level supply contract without scope confusion.

**Why this priority**: The acquisition contract is a handoff boundary for later P2 work. Disabled paths, confirmation state, live LLM validation, and live SkillsMP attempts must be visible.

**Independent Test**: Run automated branch tests, import/startup checks, live LLM natural-language validation, and a real SkillsMP attempt or provider/environment-blocked record with required diagnostics.

**Acceptance Scenarios**:

1. **Given** any path is disabled, **When** acquisition returns, **Then** the explanation shows which path was disabled and tests prove that path was not called.
2. **Given** all enabled paths cannot produce a runnable first-level skill, **When** acquisition returns, **Then** the result is a bounded failure rather than a silent fallback.
3. **Given** live SkillsMP credentials are present, **When** validation runs, **Then** the implementation attempts real remote search/acquisition before reporting provider/environment block.
4. **Given** docs are updated, **When** a maintainer reads P2-2 docs, **Then** they can distinguish first-level acquisition from P2-3 and later work.

---

### User Story 5 - Verify Remote Installs Are Directly Usable (Priority: P2)

As a caller, I need a confirmed remote install to prove it can actually run before the system returns success, so OpenUniflo does not pretend a merely imported SKILL.md is executable.

**Why this priority**: Remote acquisition is only useful if the installed skill can be executed with its declared dependencies. This closes the gap found during live validation where a remote skill could be imported and marked runnable without proving practical usability.

**Independent Test**: Confirm a deterministic remote skill that requires an external CLI. Verify the first post-install result is `dependency_confirmation_required`; after confirming dependency install, verify the service installs only allowlisted dependencies, runs minimum execution verification, and returns `remote_install` only when verification passes.

**Acceptance Scenarios**:

1. **Given** a confirmed remote install has all dependencies available, **When** minimum execution verification passes, **Then** the result is `remote_install` and explanation includes execution verification evidence.
2. **Given** a confirmed remote install is missing an allowlisted dependency such as `agent-browser`, **When** dependency installation has not been confirmed, **Then** the result is `dependency_confirmation_required` and `remote_install` is not returned.
3. **Given** the caller rejects dependency installation, **When** creation fallback is enabled, **Then** the system records `dependency_install_rejected` and proceeds to controlled creation fallback.
4. **Given** dependency installation or minimum execution verification fails and creation fallback is disabled, **When** acquisition returns, **Then** the result is bounded `failed` with safe blocked reason.
5. **Given** a document-style bash skill contains multiple examples, **When** verification runs, **Then** it executes a selected safe minimum command rather than treating every example as mandatory.

### Edge Cases

- Natural-language understanding fails or returns incomplete constraints.
- All three paths are disabled.
- Local search raises an exception.
- Remote search raises, times out, returns no installable candidates, or returns a candidate that fails install/runnable validation.
- Remote install imports successfully but dependency checks find missing external commands.
- Remote install imports successfully but minimum execution verification fails.
- A bash-document skill contains useful examples plus unrelated examples with unavailable dependencies.
- A dependency is missing but is not in the allowlist for user-confirmed installation.
- Remote candidate is rejected by the user.
- GitHub is included without an explicit URL/source reference.
- Creation fallback is enabled but controlled creation inputs cannot be derived or P2-1 returns a failure.
- Live SkillsMP fails due to sandbox/network/DNS/TLS, authentication, permission, protocol mismatch, no candidates, or unavailable install package.

## Core Workflow *(mandatory)*

- **Trigger**: A service/public API/runtime tool caller submits `SkillAcquisitionRequest` with a natural-language `query`, optional platform/category/creation inputs, three path switches, and optional remote confirmation decision.
- **Main path**:
  1. Validate the acquisition request.
  2. Normalize the natural-language need into bounded first-level acquisition hints; do not produce a multi-skill plan.
  3. If local search is enabled, search local runnable first-level skills; return `local_hit` on a runnable match. If disabled, record `local_disabled`; if enabled but missed, record `local_miss`.
  4. If remote search is enabled and local did not hit, search configured remote first-level sources. If disabled, record `remote_disabled`.
  5. When remote candidates are found without confirmation, return `remote_confirmation_required` with candidate summary, source, install reason, and risk/boundary notes. Do not install.
  6. When the caller confirms a selected remote candidate, install it through the owning remote source and verify local eligibility/runnable state.
  7. Before returning `remote_install`, run the remote usability gate: dependency detection, dependency confirmation/install when required and allowlisted, and minimum execution verification.
  8. When remote search misses, remote install is rejected, dependency install is rejected, dependency install fails, or execution verification fails, call P2-1 controlled creation only if creation fallback is enabled. If disabled, record `create_disabled`.
  9. Return `local_create_fallback` on controlled creation success; otherwise return bounded `failed`.
- **Affected modules**:
  - `shared/schemas/skill_acquisition.py` owns request/result/status/stage/confirmation contracts.
  - `modules/data_ingest/skill_registry/acquisition_service.py` owns P2-2 workflow policy.
  - `modules/data_ingest/public_api.py` exposes `acquire_first_level_skill`.
  - `modules/orchestration/runtime/tools/skill_registry.py` exposes `skill_first_level_acquire`.
  - `modules/data_ingest/skill_registry/usability.py` owns dependency readiness and minimum execution verification for confirmed remote installs.
  - Existing local/remote skill sources and P2-1 `SkillCreationService` are reused.
  - `tests/skill_library/` owns automated coverage.
  - `docs/architecture/first_level_skill_acquisition.md`, `skills/README.md`, and this spec's quickstart document boundary and validation.
- **Failure and partial-result behavior**:
  - Disabled paths are explicit explanation steps and are not called.
  - Pending remote confirmation is a bounded result, not a failure.
  - Pending dependency confirmation is a bounded result, not a successful install.
  - Remote exceptions and install failures are summarized safely.
  - Dependency and execution verification failures are summarized safely.
  - GitHub keyword search is skipped unless an explicit GitHub URL/source reference is provided.
  - No branch exposes secrets, raw provider payloads, stack traces, or unrestricted local paths.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST provide structured request/result/explanation contracts for first-level skill acquisition.
- **FR-002**: Request MUST accept a natural-language `query` and support deriving bounded first-level search hints from it.
- **FR-003**: Request MUST include independent `allow_local_search`, `allow_remote_search`, and `allow_create_fallback` switches.
- **FR-004**: Disabled paths MUST NOT call their corresponding local source, remote source/install, or P2-1 creation service.
- **FR-005**: Explanation MUST record disabled paths with known stages.
- **FR-006**: When local search is enabled, system MUST search local runnable first-level skills before remote search or creation fallback.
- **FR-007**: Local runnable hit MUST return `local_hit` and MUST NOT call remote search or creation fallback.
- **FR-008**: Local enabled miss MUST record `local_miss`.
- **FR-009**: Remote search MUST run only when enabled and local did not hit.
- **FR-010**: Default remote source order MUST be `skillsmp`, then `skillhub`; GitHub MUST require an explicit URL/source reference.
- **FR-011**: Remote hit without confirmation MUST return `remote_confirmation_required` and MUST NOT install.
- **FR-012**: Pending remote confirmation result MUST include candidate summary, source, install reason, and risk/boundary notes.
- **FR-013**: Remote install MUST run only after caller confirmation of a selected remote candidate.
- **FR-014**: Remote install success MUST be verified through local eligibility/runnable checks before the remote usability gate runs.
- **FR-015**: Confirmed remote installs MUST pass dependency readiness checks and minimum execution verification before returning `remote_install`.
- **FR-016**: Missing allowlisted external dependencies MUST return `dependency_confirmation_required` unless dependency confirmation is already supplied.
- **FR-017**: Dependency installation MUST run only after explicit caller confirmation and only for allowlisted dependencies.
- **FR-018**: Missing non-allowlisted dependencies, dependency installation failures, and execution verification failures MUST NOT return `remote_install`.
- **FR-019**: Remote rejection, remote miss, dependency rejection, remote install failure, or remote usability verification failure MUST proceed to controlled creation only when creation fallback is enabled.
- **FR-020**: Controlled creation fallback MUST reuse P2-1 `SkillCreationService` and MUST NOT broaden into open-ended automatic generation.
- **FR-021**: Creation success MUST register, check eligibility, minimally verify execution through P2-1 behavior, and return `local_create_fallback`.
- **FR-022**: If all enabled paths cannot produce a directly usable first-level skill, system MUST return bounded `failed`.
- **FR-023**: Runtime tool `skill_first_level_acquire` MUST expose path switches, remote confirmation decision fields, dependency confirmation fields, verification inputs, and return the same result contract.
- **FR-024**: Automated tests MUST cover local-only, remote-only, create-only, pair combinations, all-enabled flow/short-circuiting, disabled paths not called, dependency confirmation, execution verification, bounded failure, runtime tool contract, and import/startup checks.
- **FR-025**: Real-scene validation MUST use a real LLM and a natural-language need to prove first-level acquisition.
- **FR-026**: Live SkillsMP validation MUST be attempted with configured environment before declaring remote provider/environment blocked, with escalation retry on sandbox/network failures.
- **FR-027**: Documentation MUST update P2-2 boundary and must explicitly defer P2-3 and later work.

### Key Entities *(include if feature involves data)*

- **SkillAcquisitionRequest**: Captures natural-language need, optional first-level constraints, path switches, remote sources, remote source reference, remote confirmation decision, and controlled creation inputs.
- **SkillAcquisitionResult**: Captures final status, selected/created skill, pending remote candidate when applicable, install path, source, explanation, and bounded failure text.
- **SkillAcquisitionExplanationStep**: Captures each branch decision with stage, reason, source, bounded candidate summary, blocked reason, and metadata.
- **SkillAcquisitionNeed**: Internal bounded interpretation of the natural-language query for first-level search/acquisition only.
- **SkillUsabilityVerification**: Captures dependency readiness, missing dependency names, dependency install confirmation state, minimum execution verification state, report path, and bounded error summary.
- **PendingDependencyPlan**: Captures allowlisted missing dependencies and the explicit confirmation required before dependency installation.
- **First-level Acquisition Service**: Coordinates local source, remote sources, confirmation gate, local install eligibility, and P2-1 creation fallback.

### Governance Requirements *(include if applicable)*

- **GR-001**: This slice MUST stay inside P2-2 and MUST NOT implement P2-3, P2-4, P2-5, P2-6, or P3 capabilities.
- **GR-002**: Natural-language understanding MUST NOT become multi-skill planning, automatic orchestration, memory, recommendation, feedback, or learning.
- **GR-003**: Explanation and validation logs MUST NOT expose secrets, raw provider payloads, stack traces, or unrestricted paths.
- **GR-004**: Live remote validation blockers MUST identify source type, whether base URL and auth scheme were read, failure stage, error category, whether escalation retry occurred, and why the blocker is not a P2-2 implementation failure.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Local-only natural-language tests return `local_hit` and prove zero remote/create calls.
- **SC-002**: Remote-only tests return `remote_confirmation_required` before install, prove zero install calls before confirmation, and return `remote_install` after confirmation.
- **SC-003**: Create-only tests return `local_create_fallback` while proving local and remote search were not called.
- **SC-004**: Pair and all-enabled tests prove correct ordering, short-circuiting, disabled-path explanations, and fallback behavior.
- **SC-005**: Bounded failure tests return structured `failed` without raw provider payloads, secrets, or stack traces.
- **SC-006**: Runtime tool output validates against the same contract as the service.
- **SC-007**: Import/startup checks for `modules.orchestration.runtime.tools.skill_registry` and `apps.api.main` pass.
- **SC-008**: Real LLM natural-language validation records run/tool result, status, explanation stages, skill_id, runnable state, and minimum execution result.
- **SC-009**: Live SkillsMP validation is attempted and either succeeds or records the required provider/environment blocker after escalation retry when needed.
- **SC-010**: Docs and quickstart describe completed P2-2 scope and do not claim P2-3 or later behavior.
- **SC-011**: Remote install tests prove `remote_install` is returned only after dependency checks and minimum execution verification pass.
- **SC-012**: Dependency-missing tests prove allowlisted dependencies return `dependency_confirmation_required` and non-allowlisted/missing or failed dependencies do not silently succeed.
- **SC-013**: Agent-browser style skill tests prove missing `agent-browser` is surfaced as a dependency gate rather than a fake runnable result.

## Assumptions

- The active feature directory remains `specs/009-first-level-skill-acquisition`.
- `query` remains the natural-language need field; no new HTTP API or CLI command is introduced.
- Remote confirmation is represented in the same service/runtime-tool contract unless implementation proves a separate P2-2 confirmation helper is necessary.
- Dependency confirmation is represented in the same service/runtime-tool contract; external dependency installation is limited to explicit user confirmation and allowlisted dependencies.
- `agent-browser` is the initial allowlisted browser CLI dependency; Playwright MCP browser data acquisition remains a documented follow-up outside this slice.
- Deterministic fake remote tests validate confirmation/install contracts, but they do not replace the required live SkillsMP attempt.
- `.env` is never committed and `SKILLSMP_API_KEY` is never logged or documented.
