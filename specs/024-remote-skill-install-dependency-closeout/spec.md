# Feature Specification: P2-10 Remote Skill Install And Dependency Execution Closeout

**Feature Branch**: `024-remote-skill-install-dependency-closeout`  
**Created**: 2026-04-25  
**Status**: Draft  
**Input**: User description: "P2-10 Remote Skill Install And Dependency Execution Closeout"

## Product Fit & Scope *(mandatory)*

**Uniflo Goal Alignment**: This feature closes the remote first-level Skill supply path so a natural-language need can safely move from local miss to remote candidate, explicit user confirmation, real installation, dependency confirmation, execution verification, and continuation back into the P2 mainline without false success.

**In Scope**:

- Confirmed remote first-level Skill installation for P2-2, `/api/chat` first-level route, P2-5 auto-compose, and P2-8 complex fallback.
- Remote candidate, package, installed Skill, manifest, command, capability, and source identity matching.
- Dependency confirmation, dependency installation, rejection, failure, and continuation after dependency resolution.
- Mandatory post-install usability verification before returning `remote_install`.
- Structured failure evidence for install, identity, dependency, command, semantic, mock/demo, provider, and verification failures.
- Automated tests, real SkillsMP/LLM validation, cleanup, quickstart, validation report, and P2 status docs.

**Out of Scope**:

- P2-11 second-level step-to-step dataflow execution.
- P2-12 complete LLM dialog policy.
- P2-13 formal first-level renderer Skill.
- P3 memory, recommendation, learning, broad recovery, or proactive automation.
- P4 login, identity, permission, Market publishing, remote distribution, review, ratings, and provider governance.
- Remote second-level Skill market, hardcoded fixed remote Skill IDs, fixed SkillsMP packages, fixed prompts, or fixed validation outputs.

**External References** *(required if inspired by another project)*:

- SkillsMP package installation -> Adapt -> Treat remote provider search results, package contents, child Skills, and CLI commands as untrusted until local identity matching and execution verification prove the installed Skill satisfies the user need.
- Spec Kit workflow -> Borrow -> Use repository governance artifacts and task execution order only; implementation remains Uniflo-specific.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Confirmed Remote Install Is Identity-Safe (Priority: P1)

A user asks for a first-level capability that is unavailable locally. The system finds a remote candidate, asks for confirmation, installs it only after confirmation, and accepts it only if the installed Skill identity matches the confirmed candidate and acquisition need.

**Why this priority**: This is the production blocker: previous real validation found remote candidates whose confirmed install produced a different Skill and still risked being treated as success.

**Independent Test**: Use deterministic remote package fixtures and real SkillsMP validation to prove matching installs return `remote_install` only with identity evidence, while mismatches return `installed_skill_mismatch`.

**Acceptance Scenarios**:

1. **Given** a confirmed remote candidate whose package installs a semantically matching child Skill, **When** installation and verification pass, **Then** the result is `remote_install` with `execution_verified=true` and identity evidence.
2. **Given** a confirmed remote candidate whose package installs an unrelated child Skill, **When** post-install identity matching runs, **Then** the result is failed with `installed_skill_mismatch` and no usable capability is registered as success.
3. **Given** `skills add` or the provider install command fails, **When** confirmation continues, **Then** the result is failed with `remote_install_failed` or `skills_add_failed`.

---

### User Story 2 - Remote Skills Must Be Actually Executable (Priority: P1)

An installed remote Skill is accepted only after a real usability verification proves it can execute for the user need and does not return placeholder, help, mock, demo, empty, or unrelated output.

**Why this priority**: File download or registry visibility is not enough for Uniflo; later P2 flows depend on a runnable first-level Skill.

**Independent Test**: Run verifier fixtures for command not found, help/usage, placeholder, empty, mock/demo, no-result, semantic mismatch, and location mismatch outputs; all must fail.

**Acceptance Scenarios**:

1. **Given** a remote install completes, **When** command execution returns help, usage, empty, placeholder, mock/demo, no-result, or unrelated output, **Then** `execution_verified=false` and no `remote_install` success is returned.
2. **Given** verification input contains a location or key semantic constraint, **When** output clearly refers to an unrelated location or topic, **Then** the result fails with `semantic_mismatch` or `execution_verification_failed`.
3. **Given** the command is unavailable, **When** verification runs, **Then** the result fails with `command_not_found`.

---

### User Story 3 - Dependency Confirmation And Resume (Priority: P1)

A remote Skill requiring dependencies enters a pending dependency confirmation state. The system installs dependencies only after explicit user confirmation, resumes verification after install, and handles rejection or install failure honestly.

**Why this priority**: Dependency installation changes the local environment and must be explicit, resumable, and auditable.

**Independent Test**: Exercise dependency pending, ambiguous reply, reject, install failure, and successful install-then-verification through acquisition and chat continuation tests.

**Acceptance Scenarios**:

1. **Given** a remote Skill has missing allowlisted dependencies, **When** install confirmation completes, **Then** the system returns `dependency_confirmation_required` and persists pending state.
2. **Given** dependency pending, **When** the user replies ambiguously, **Then** dependency installation does not start and the pending state remains.
3. **Given** dependency pending, **When** the user rejects installation, **Then** the flow returns structured cancellation or failure and does not continue execution.
4. **Given** dependency pending, **When** the user confirms and installation succeeds, **Then** verification resumes and success requires `execution_verified=true`.
5. **Given** dependency installation fails, **When** the flow resumes, **Then** the result fails with `dependency_install_failed` and bounded evidence.

---

### User Story 4 - Mainline Continuation Stays Honest (Priority: P2)

Remote and dependency pending states resume correctly from `/api/chat`, streaming `/api/chat`, P2-5 auto-compose, and P2-8 complex fallback without bypassing confirmation or losing remaining work.

**Why this priority**: P2-10 must connect back to the already completed P2-2/P2-5/P2-6/P2-8 mainline, not remain a standalone acquisition API fix.

**Independent Test**: Use chat and auto-compose tests to prove remote/dependency confirmation resumes remaining acquisition, assembly, validation, candidate confirmation, parameter confirmation, and execution or returns structured failure.

**Acceptance Scenarios**:

1. **Given** `/api/chat` first-level route finds a remote candidate, **When** the user confirms, **Then** install/dependency/verification continues and returns success only after verification.
2. **Given** streaming `/api/chat` has remote or dependency pending, **When** the user replies ambiguously, **Then** streaming returns `requires_input` and does not execute.
3. **Given** P2-5 auto-compose pauses for remote or dependency confirmation, **When** confirmation succeeds, **Then** remaining first-level acquisition and candidate confirmation continue.
4. **Given** remote install fails during complex fallback, **When** the flow resumes, **Then** the response preserves structured failure evidence and does not fall back to generic chat or mock success.

### Edge Cases

- Remote search candidate metadata lacks platform/category but package contents include multiple child Skills.
- Candidate source_ref, package name, child directory, parsed Skill name, manifest name, and selected command point to different identities.
- Verification succeeds at process level but emits only help, usage, examples, placeholders, or fixed demo text.
- Output is syntactically DataResult-like but semantically unrelated to the query or location.
- Dependency confirmation is rejected after the Skill has been installed but before verification can pass.
- Network, credential, or provider outages occur during real SkillsMP validation.
- Validation-created Skills, assets, triggers, or runtime artifacts must be cleaned without deleting repository presets or user-owned tracked files.

## Core Workflow *(mandatory)*

- **Trigger**: First-level acquisition receives a natural-language need with local miss and remote search enabled; `/api/chat` or auto-compose may be the caller.
- **Main path**:
  1. Interpret the first-level need and search local first.
  2. Search remote sources and return `remote_confirmation_required` with candidate/source/risk evidence.
  3. On explicit confirmation, install the candidate package and collect installed child Skill evidence.
  4. Match candidate, package, installed manifest, parsed Skill identity, selected command, capability, and need.
  5. If dependencies are missing, return `dependency_confirmation_required` and wait for explicit confirmation.
  6. On dependency confirmation, install allowlisted dependencies and resume verification.
  7. Execute usability verification with need-specific inputs and semantic output checks.
  8. Return `remote_install` only when identity, dependency readiness, and execution verification all pass.
  9. Resume caller continuation for first-level route or auto-compose; otherwise return structured failure with evidence.
- **Affected modules**: `modules/skill_lifecycle/skill_registry`, `modules/skill_lifecycle/providers`, `modules/orchestration/api`, `shared/schemas`, `tests/skill_library`, `tests/service`, `docs/feature_requirements`, `docs/architecture/followups`, and `specs/024-remote-skill-install-dependency-closeout`.
- **Failure and partial-result behavior**: Failures are structured and bounded. They include remote candidate/source_ref/package/command, installed skill id and manifest when available, verification output summary, error code, recoverability, and no success status unless verification passes.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST require explicit user confirmation before downloading or installing a remote Skill candidate.
- **FR-002**: System MUST preserve remote candidate evidence through confirmation, install, dependency, verification, and continuation.
- **FR-003**: System MUST match installed Skill identity against confirmed candidate source_ref, package/source metadata, installed manifest, parsed Skill identity, selected command, capability, and acquisition need.
- **FR-004**: System MUST return `installed_skill_mismatch` when installed identity does not match and MUST NOT return `remote_install`.
- **FR-005**: System MUST map provider install or `skills add` failure to `remote_install_failed` or `skills_add_failed`.
- **FR-006**: System MUST require successful usability verification before returning `remote_install`.
- **FR-007**: System MUST reject command-not-found, help/usage-only, placeholder, empty, no-result, mock/demo, unrelated semantic output, and unrelated location output during verification.
- **FR-008**: System MUST return `execution_verified=true` only after dependency readiness and semantic execution verification pass.
- **FR-009**: System MUST enter `dependency_confirmation_required` when an installed remote Skill requires allowlisted dependency installation.
- **FR-010**: System MUST install dependencies only after explicit user confirmation.
- **FR-011**: Ambiguous replies to remote or dependency pending states MUST NOT advance, install, verify, or clear pending state.
- **FR-012**: Dependency rejection MUST return structured cancellation or failure and MUST NOT continue execution.
- **FR-013**: Dependency install failure MUST return `dependency_install_failed` with bounded evidence.
- **FR-014**: `/api/chat` streaming and non-streaming paths MUST share remote and dependency pending gates.
- **FR-015**: P2-5 and P2-8 auto-compose continuation MUST resume remaining acquisition, assembly, validation, and candidate confirmation after successful remote/dependency continuation.
- **FR-016**: Remote/dependency failure during auto-compose MUST return structured failure and preserve continuation evidence.
- **FR-017**: Existing P2-9 reliability behavior for provider/mock policy, clarification pending, trigger result propagation, and trigger input inheritance MUST remain compatible.
- **FR-018**: Runtime validation MUST use real `.env` SkillsMP and LLM configuration where available and MUST NOT substitute mock remote source as final acceptance.
- **FR-019**: Validation-created temporary remote Skills, second-level Skills, personal-space assets, triggers, logs, and runtime artifacts MUST be cleaned or explicitly documented.

### Key Entities *(include if feature involves data)*

- **Remote Candidate Evidence**: Source type, source_ref, package/source metadata, name, description, platform, category, capabilities, risk summary, and install reason.
- **Installed Skill Identity Evidence**: Installed skill id, manifest identity, parsed Skill identity, command identity, capability summary, source_ref, and match/mismatch reason.
- **Dependency Plan Evidence**: Plan id, skill id, dependencies, install commands, confirmation state, install result, and risk summary.
- **Execution Verification Evidence**: Selected command, status, report path, output summary, semantic status, provider/source, mock/demo flags, and error code.
- **Continuation Evidence**: Pending state, original request, acquisition request, pending result, auto-compose plan index, and resumed outcome.

### Governance Requirements *(include if applicable)*

- **GR-001**: Remote provider content remains untrusted until explicit confirmation, identity matching, dependency readiness, and verification pass.
- **GR-002**: Remote failures must preserve provenance and recoverability without exposing secrets, full logs, or unbounded command output.
- **GR-003**: `.env`, logs, runtime artifacts, temporary remote Skills, and mock Skills must not be committed.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: All required automated pytest commands and `git diff --check` pass.
- **SC-002**: At least one real SkillsMP remote Skill completes search, confirm, install, identity match, execution verification, and one subsequent usable invocation.
- **SC-003**: Real or deterministic mismatch validation returns `installed_skill_mismatch` and never reports `remote_install`.
- **SC-004**: Dependency flow is real-validated when a real candidate is available; if none is found, the report documents search strategy and candidates while automated dependency coverage passes.
- **SC-005**: Streaming and non-streaming `/api/chat` cannot bypass remote/dependency confirmation.
- **SC-006**: P2-5/P2-8 continuation resumes or fails structurally with evidence after remote/dependency pending.
- **SC-007**: P2-9 regression scenarios pass without mock success or pending loss.
- **SC-008**: Validation report records route, pending, classifier/LLM, source_ref, package/command, dependency, installed identity, verification, error, cleanup, and follow-up evidence.

## Assumptions

- Work starts from the clean `023-p2-mainline-reliability-closeout` branch and proceeds on `024-remote-skill-install-dependency-closeout`.
- Real SkillsMP candidates may change; implementation must be conservative and report provider-quality failures honestly.
- A fixed remote Skill id, package, prompt, or output must not be hardcoded to pass validation.
- Dependency installation remains restricted to allowlisted dependencies unless a future governance slice expands the policy.
