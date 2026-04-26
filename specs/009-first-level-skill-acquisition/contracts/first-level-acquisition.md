# Contract: First-level Skill Retrieval And Acquisition

## Purpose

Define the P2-2 internal contract for first-level skill retrieval/acquisition.

This contract is intentionally narrow:

- it accepts natural-language needs for first-level skill supply
- it can independently enable or disable local search, remote search, and controlled creation fallback
- it searches local before remote when local search is enabled
- it returns pending confirmation for remote hits before download/install
- it installs only confirmed remote candidates
- it returns pending dependency confirmation for installed remote skills that are missing allowlisted external dependencies
- it returns remote install success only after dependency readiness and minimum execution verification
- it uses P2-1 controlled creation only after enabled search/install paths cannot supply a runnable skill
- it does not define second-level assembly, execution, asset save, market publish, scheduler, memory, recommendation, feedback, or learning behavior

## Request

### `SkillAcquisitionRequest`

Required fields:

- `query`

Optional fields:

- `platform`
- `category`
- `limit`
- `allow_local_search`
- `allow_remote_search`
- `allow_create_fallback`
- `remote_sources`
- `remote_source_ref`
- `remote_confirmation`
- `confirmed_source_type`
- `confirmed_source_ref`
- `dependency_confirmation`
- `confirmed_dependency_plan_id`
- `confirmed_skill_id`
- `allow_dependency_install`
- `verification_inputs`
- `creation_request`

### Request constraints

- `query` is natural-language need text and must be non-empty.
- `allow_local_search`, `allow_remote_search`, and `allow_create_fallback` are independent.
- Default remote order is `skillsmp`, then `skillhub`.
- `github` requires `remote_source_ref`.
- `remote_confirmation=confirm` installs only the selected `confirmed_source_type`/`confirmed_source_ref`.
- `remote_confirmation=reject` records rejection and may proceed to creation fallback if enabled.
- `dependency_confirmation=confirm` installs only allowlisted dependencies for `confirmed_skill_id`.
- `dependency_confirmation=reject` records rejection and may proceed to creation fallback if enabled.
- `creation_request`, when present, must satisfy the existing P2-1 controlled creation contract.

## Pending Confirmation Result

Status:

- `remote_confirmation_required`

Required evidence:

- pending remote candidate summary
- source type and source ref
- install reason
- risk/boundary summary
- ordered explanation including `remote_hit` and `remote_confirmation_required`

Forbidden behavior:

- no download/install call before confirmation
- no creation fallback while a remote confirmation is pending

## Pending Dependency Confirmation Result

Status:

- `dependency_confirmation_required`

Required evidence:

- installed `skill_id`
- pending dependency plan id
- missing allowlisted dependencies
- bounded install commands or command labels
- risk/boundary summary
- ordered explanation including `dependency_confirmation_required`

Forbidden behavior:

- no external dependency install before confirmation
- no `remote_install` success while dependencies are missing

## Success Result

Success statuses:

- `local_hit`
- `remote_install`
- `local_create_fallback`

Required success evidence:

- `skill_id`
- `source_type`
- `source_ref`
- ordered `explanation`
- local `manifest` when available
- `installed_path` for installed or created results
- `usability_verification` for `remote_install`

## Failure Result

Failure status:

- `failed`

Failure behavior:

- return bounded failure details
- include at least one `failure` explanation step
- include disabled-path steps when relevant
- do not expose raw provider payloads, secrets, stack traces, or unrestricted local paths
- do not continue into second-level skill behavior

## Explanation Stages

Accepted stage values:

- `local_hit`
- `local_miss`
- `local_disabled`
- `remote_hit`
- `remote_confirmation_required`
- `remote_install`
- `remote_install_rejected`
- `dependency_confirmation_required`
- `dependency_install`
- `dependency_install_rejected`
- `execution_verification`
- `execution_verification_failed`
- `remote_miss`
- `remote_disabled`
- `local_create_fallback`
- `create_disabled`
- `failure`

Every acquisition result must include explanation steps sufficient to reconstruct the branch sequence and disabled-path decisions.

## Runtime Tool

`skill_first_level_acquire` accepts the same logical request fields and returns the same serialized result contract. The tool is not a run mainline and does not assemble or execute second-level skills.

Dependency confirmation uses the same tool: the first confirmed remote install may
return `dependency_confirmation_required`; the caller then invokes the same tool
with `dependency_confirmation`, `confirmed_dependency_plan_id`, and
`confirmed_skill_id`.
