# Data Model: Skill Creation Framework + Controlled First-level Skill Sample

## SkillCreationRequest

- `creation_mode`: string enum; `controlled_template` is the required accepted value for this slice
- `platform`: supported `Platform` value
- `category`: supported `Category` value
- `name`: display name for the created skill
- `description`: bounded description of the skill
- `adapter_name`: adapter used by the controlled template; `mock` is the accepted sample value
- `capabilities`: additive capability declaration for domains, resources, intents, and executable modes
- `verification_inputs`: key-value map passed to execution verification, expected to include at least `query`
- `target_root`: optional local destination root; defaults to controlled `skills/user`

**Validation rules**:

- creation mode must be supported
- platform/category must be valid repository enums
- target root must resolve to a controlled local skill root
- executable modes must include `single_skill_run`
- request must not imply retrieval/acquisition or second-level assembly work

## SkillCreationFailure

- `error_code`: stable machine-readable reason code
- `message`: bounded human-readable summary
- `stage`: lifecycle stage where the failure occurred
- `details`: bounded structured diagnostics
- `recoverable`: boolean indicating whether the caller can reasonably retry after correction

**Stage values**:

- `contract_validation_failed`
- `template_generation_failed`
- `registration_failed`
- `eligibility_failed`
- `execution_verification_failed`

## SkillCreationResult

- `status`: success state for the creation attempt
- `manifest`: final registered `SkillManifest`
- `skill_path`: persisted local skill directory
- `registration`: bounded registration summary
- `eligibility_check`: `EligibilityCheckSchema` or equivalent summary
- `execution_verification`: bounded execution report summary including success state and report path
- `created_files`: explicit created file list

**State relationship**:

- result only exists when all lifecycle stages succeed
- failure object is returned instead of result for any failed stage

## ControlledTemplateBundle

- wraps the generated `SkillBundle`
- always uses the accepted first-level single-step `data_ingest_fetch` shape
- includes backfilled manifest metadata before registration

## ControlledFirstLevelSample

- logical acceptance fixture for:
  - `platform=weather`
  - `category=forecast`
  - `adapter_name=mock`
  - `single_skill_run`

**Expected lifecycle**:

1. request accepted
2. bundle built
3. bundle registered
4. eligibility/runnable confirmed
5. execution verification succeeds with `DataResult@v1`
