# Feature Specification: P2-2 Remote Skill Usability Verification Hardening

**Feature Branch**: `014-remote-skill-usability-hardening`  
**Created**: 2026-04-24  
**Status**: Draft  
**Input**: User description: "P2-2 Remote Skill Usability Verification Hardening"

## Product Fit & Scope *(mandatory)*

**Uniflo Goal Alignment**: This bugfix preserves the governed path from user intent to usable skills by ensuring a confirmed remote first-level skill is only accepted when the installed skill actually matches the user need and passes meaningful minimum execution verification. It protects traceability by making remote provider and execution failures explicit instead of converting them into false `remote_install` success.

**In Scope**:

- Harden confirmed remote first-level skill installation and usability verification for SkillsMP-origin skills.
- Reject installed skills whose actual manifest or parsed skill identity does not match the acquisition need and confirmed candidate.
- Reject successful commands whose output is semantically invalid for the need, including unresolved placeholders and obvious miss/help/banner text.
- Preserve existing local hit, remote confirmation, dependency confirmation, creation fallback, P2-3, and P2-4 behavior.
- Record real LLM, real SkillsMP, and P2-4 local personal-space validation results.

**Out of Scope**:

- P2-5 Market or Scheduler work.
- Full second-level skill search, automatic second-level orchestration, memory, recommendation, or learning.
- New personal-space capabilities beyond regression validation.
- SkillsMP provider protocol rewrite or silent fallback from real remote failure to local mock success.

**External References** *(required if inspired by another project)*:

- SkillsMP remote package behavior -> Adapt -> Treat provider candidates and installed package contents as untrusted until the installed skill identity and execution output match the acquisition need.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Reject Wrong Installed Remote Skill (Priority: P1)

An operator confirms a SkillsMP weather forecast candidate and expects the installed first-level skill to be a weather forecast skill, not a generic skill discovery helper.

**Why this priority**: This is the production bug. Returning `remote_install` for `find-skills` makes later P2 flows believe a reusable weather capability exists when it does not.

**Independent Test**: Use a deterministic multi-skill remote package where the first importable skill is `find-skills` and a different package entry is the intended weather skill. Confirm install must select the matching skill or fail with `installed_skill_mismatch`.

**Acceptance Scenarios**:

1. **Given** a confirmed remote weather forecast candidate whose package includes multiple skills, **When** installation chooses a child skill, **Then** the chosen child skill must match source reference, candidate identity, or acquisition need.
2. **Given** installation produces `find-skills` for a weather forecast need, **When** post-install verification runs, **Then** the result is not `remote_install` and explanation includes `EXECUTION_VERIFICATION_FAILED` with `installed_skill_mismatch`.

---

### User Story 2 - Reject Semantically Invalid Execution Output (Priority: P1)

An operator needs remote usability verification to prove more than command exit success.

**Why this priority**: The observed bug marked `npx skills find [query]` as verified even though it was unrelated and produced no weather result.

**Independent Test**: Run the verifier with successful command outputs containing `No skills found for "[query]"`, unresolved `[query]`, help/usage text, and command-not-found text. Each must fail with a stable blocked reason.

**Acceptance Scenarios**:

1. **Given** a command exits successfully but outputs `No skills found for "[query]"`, **When** verification runs, **Then** `execution_verified` is false with `semantic_output_mismatch` or `unresolved_placeholder`.
2. **Given** a command returns `Command not found or missing dependency`, **When** verification runs, **Then** acquisition fails structurally with `command_not_found` and does not create a fake remote success.

---

### User Story 3 - Preserve Gates and Existing Local Flows (Priority: P2)

An existing local or confirmed remote acquisition path should continue to behave as before when it is valid.

**Why this priority**: The hardening must not regress P2-1 creation, P2-2 local/remote gates, P2-3 second-level execution, or P2-4 personal-space assetization.

**Independent Test**: Run focused skill acquisition tests, data ingest/startup regressions, and personal-space regression tests after the hardening.

**Acceptance Scenarios**:

1. **Given** a valid local skill matches the request, **When** local search is enabled, **Then** the result remains `local_hit` without remote install.
2. **Given** a remote hit is found without user confirmation, **When** acquisition returns, **Then** it remains `remote_confirmation_required` and performs no install.
3. **Given** P2-4 personal-space local asset flow, **When** save/list/detail/execute/disable are exercised, **Then** existing behavior is unchanged.

### Edge Cases

- Remote install package contains multiple importable skills and none match the candidate or need.
- Remote source returns a weather-named candidate whose package installs a generic search/discovery skill.
- Command exits successfully but outputs only help, usage, banner, no-result, or unresolved placeholder text.
- DataResult-oriented weather forecast verification returns a non-DataResult payload with no query-related result fields.
- `skills add` returns rc=1 or dependency/command-not-found text.

## Core Workflow *(mandatory)*

- **Trigger**: First-level acquisition receives a remote-only or remote-enabled request and the user confirms an installable remote candidate.
- **Main path**: Search remote source, return confirmation before install, install confirmed package, choose a matching child skill, verify local eligibility, verify installed manifest identity against the candidate and need, execute a minimum verification input, semantically validate output, and return `remote_install` only after all gates pass.
- **Affected modules**: `modules/skill_lifecycle/skill_registry`, `shared/schemas`, `tests/skill_library`, `tests/service`, `tests/personal_space`, `docs/architecture`, and `specs/014-remote-skill-usability-hardening`.
- **Failure and partial-result behavior**: Remote install and verification failures return structured failed or fallback results depending on `allow_create_fallback`. They include stable blocked reasons and do not hide real remote failure behind local mock success.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST keep requiring explicit user confirmation before downloading or installing a remote skill candidate.
- **FR-002**: System MUST select a child skill from a multi-skill remote package using source reference, candidate name/description, parsed skill name/description, and acquisition need terms.
- **FR-003**: System MUST reject an installed remote skill when its actual parsed identity is not explainably related to the confirmed candidate or acquisition need.
- **FR-004**: System MUST reject successful command execution when output contains unresolved placeholders, no-result text, help/usage text, command-not-found text, or no meaningful content.
- **FR-005**: System MUST verify DataResult-oriented weather forecast skills by requiring a valid DataResult or result fields related to the query or need.
- **FR-006**: System MUST map installed-skill mismatch, semantic output mismatch, unresolved placeholder, command not found, and skills-add failures to stable structured blocked reasons.
- **FR-007**: System MUST NOT return `remote_install` unless dependency readiness, installed identity, and semantic execution verification all pass.
- **FR-008**: System MUST preserve dependency installation confirmation and avoid installing dependencies without explicit user confirmation.
- **FR-009**: System MUST preserve existing P2-1, P2-2 local hit and confirmation, P2-3, and P2-4 local personal-space behaviors.

### Key Entities *(include if feature involves data)*

- **Remote Candidate**: A remote search result with source, source reference, name, description, metadata, and confirmation risk context.
- **Installed Remote Skill**: The local manifest and parsed skill content imported from a remote package.
- **Usability Verification**: The dependency, execution, selected-command, report, summary, and blocked-reason evidence attached to acquisition results.

### Governance Requirements *(include if applicable)*

- **GR-001**: Remote provider content remains untrusted until confirmed by the user and validated locally.
- **GR-002**: Real remote validation results must distinguish implementation bugs from provider quality, network, authentication, or dependency blockers.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The reproduced SkillsMP weather candidate that installs `find-skills` no longer returns `remote_install`.
- **SC-002**: Automated tests cover multi-skill package selection, installed-skill mismatch, no-result output, unresolved placeholder output, command-not-found output, and skills-add failure.
- **SC-003**: Existing P2-2 local hit, remote confirmation, dependency gate, and creation fallback tests pass.
- **SC-004**: P2-3/P2-4 regression commands pass or record explicit environmental blockers without using mocks as remote success.
- **SC-005**: Real LLM and real SkillsMP validation are attempted with `.env` credentials and documented in quickstart.

## Assumptions

- Real SkillsMP provider results may change, so acceptance focuses on rejecting false positives and recording structured outcomes.
- It is acceptable for no real weather remote skill to succeed if the prior false success is proven fixed.
- Existing Pydantic acquisition schemas are sufficient unless a small blocked-reason field is needed.
