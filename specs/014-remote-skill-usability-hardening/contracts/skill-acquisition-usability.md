# Contract: Remote Skill Acquisition Usability

## Inputs

Confirmed remote acquisition uses the existing `SkillAcquisitionRequest` fields:

- `query`
- `platform`
- `category`
- `remote_confirmation=confirm`
- `confirmed_source_type`
- `confirmed_source_ref`
- `verification_inputs`
- `allow_dependency_install`
- dependency confirmation fields when required

## Success Contract

`SkillAcquisitionResult.status=remote_install` is valid only when:

- a remote candidate was explicitly confirmed by the user
- dependency readiness passes or confirmed allowlisted dependency installation succeeds
- installed manifest and parsed `SKILL.md` identity match the request/candidate/need
- minimum execution succeeds
- semantic output validation passes
- `usability_verification.execution_verified=true`

## Failure Contract

When usability fails:

- `status` is not `remote_install`
- explanation includes `execution_verification_failed` or an earlier precise failure stage
- `blocked_reason` contains one of:
  - `installed_skill_mismatch`
  - `semantic_output_mismatch`
  - `unresolved_placeholder`
  - `command_not_found`
  - `skills_add_failed`
  - existing dependency failure text for dependency gate failures
- fallback to local creation occurs only when `allow_create_fallback=true`

## Compatibility

- Remote confirmation remains mandatory before install.
- Dependency installation remains mandatory before installing allowlisted dependencies.
- Existing local hit and local creation contracts remain unchanged.
