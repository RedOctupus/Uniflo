# Contract: Skill Creation Framework

## Purpose

Define the formal internal contract for `P2-1` controlled first-level skill creation.

This contract is intentionally narrow:

- it covers controlled local creation only
- it requires registration, eligibility verification, and execution verification
- it does not define retrieval/acquisition, second-level skill assembly, asset save, or orchestration behavior

## Request

### `SkillCreationRequest`

Required fields:

- `creation_mode`
- `platform`
- `category`
- `name`
- `description`
- `adapter_name`
- `verification_inputs`

Optional fields:

- `capabilities`
- `target_root`

### Request constraints

- `creation_mode` MUST equal `controlled_template` for this slice
- `platform` and `category` MUST be valid repository-supported first-level values
- `target_root`, if provided, MUST remain inside the controlled local skill roots
- the framework MUST reject requests that imply remote retrieval/install, second-level assembly, or open-ended automatic skill generation

## Success Result

### `SkillCreationResult`

Required fields:

- `status`
- `manifest`
- `skill_path`
- `registration`
- `eligibility_check`
- `execution_verification`
- `created_files`

### Success guarantees

- the created skill is persisted under a controlled local root
- the skill is discoverable by the existing local registry
- the skill passes local eligibility/runnable checking
- execution verification succeeded through the existing skill runtime
- the execution verification evidence includes a report path or equivalent structured proof

## Failure Result

### `SkillCreationFailure`

Required fields:

- `error_code`
- `message`
- `stage`
- `details`
- `recoverable`

### Failure stage contract

Accepted stage values:

- `contract_validation_failed`
- `template_generation_failed`
- `registration_failed`
- `eligibility_failed`
- `execution_verification_failed`

### Failure behavior

- failures MUST be bounded and structured
- failures MUST NOT silently overwrite an existing skill
- failures MUST NOT continue to later lifecycle stages after the current stage fails
- failures MUST NOT expose secrets, raw provider payloads, or uncontrolled local execution internals

## Accepted Controlled Sample

The acceptance sample for this slice is:

- `platform=weather`
- `category=forecast`
- `adapter_name=mock`
- `capabilities.executable_modes=["single_skill_run"]`

The sample exists to prove the framework is real. It is not a general-purpose automatic skill generation contract.
