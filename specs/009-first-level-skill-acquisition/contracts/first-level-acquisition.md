# Contract: First-level Skill Retrieval And Acquisition

## Purpose

Define the P2-2 internal contract for first-level skill retrieval/acquisition.

This contract is intentionally narrow:

- it covers first-level skill supply only
- it searches local before remote
- it installs remote hits before creation fallback
- it uses P2-1 controlled creation only after local/remote acquisition cannot supply a runnable skill
- it does not define second-level assembly, execution, asset save, market publish, scheduler, memory, or recommendation behavior

## Request

### `SkillAcquisitionRequest`

Required fields:

- `query`

Optional fields:

- `platform`
- `category`
- `limit`
- `remote_sources`
- `remote_source_ref`
- `allow_create_fallback`
- `creation_request`

### Request constraints

- Local search always runs before remote search.
- Default remote order is `skillsmp`, then `skillhub`.
- `github` requires `remote_source_ref`.
- `creation_request`, when present, must satisfy the existing P2-1 controlled creation contract.

## Success Result

### `SkillAcquisitionResult`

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
- `installed_path` for local/remote installed results

## Failure Result

Failure status:

- `failed`

Failure behavior:

- return bounded failure details
- include at least one `failure` explanation step
- do not expose raw provider payloads, secrets, stack traces, or unrestricted local paths
- do not continue into second-level skill behavior

## Explanation Stages

Accepted stage values:

- `local_hit`
- `local_miss`
- `remote_hit`
- `remote_install`
- `remote_miss`
- `local_create_fallback`
- `failure`

Every acquisition result must include explanation steps sufficient to reconstruct the branch sequence used for that result.
