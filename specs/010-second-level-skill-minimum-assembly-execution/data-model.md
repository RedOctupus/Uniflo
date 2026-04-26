# Data Model: Second-level Skill Minimum Assembly / Execution

## SecondLevelSkillDefinition

Represents a local executable second-level skill object.

Fields:

- `second_level_skill_id`: stable id, `sls_...`
- `name`, `description`
- `user_goal`, `intent`
- `first_level_skill_refs`: one or more explicit `SecondLevelFirstLevelSkillRef` entries
- `input_contract`: required input keys and schema summary
- `output_contract`: expected result schema and summary
- `execution_policy`: `mode=single_first_level_skill` or `mode=explicit_sequential_first_level_skills`, no auto orchestration
- `source_refs`: source run id, acquisition statuses/sources, assembly goal
- `created_at`, `updated_at`, `created_by`
- `status`: `draft`, `active`, `disabled`

Validation:

- ref count must match `execution_policy.expected_first_level_skill_count`
- `single_first_level_skill` requires exactly one ref
- `explicit_sequential_first_level_skills` requires at least two explicit refs; the real three-source acceptance uses exactly three
- status must be active for execution
- execution policy must keep `allow_auto_orchestration=false` and `allow_multi_skill_pipeline=false`

## SecondLevelFirstLevelSkillRef

References the underlying first-level skill.

Fields:

- `skill_id`
- `name`
- `platform`
- `category`
- `source_type`
- `source_ref`
- `runnable`
- `acquisition_status`

## SecondLevelSkillAssemblyRequest

Assembly input.

Fields:

- `name`, `description`, `user_goal`, `intent`
- `first_level_skill_ids`
- `acquisition_result`
- `acquisition_results`
- `execution_policy`
- `input_contract`
- `output_contract`
- `created_by`
- `source_run_id`

Validation:

- exactly `execution_policy.expected_first_level_skill_count` first-level skill ids after merging explicit ids and acquisition results
- user goal and name required

## SecondLevelSkillAssemblyResult / Failure

Success returns:

- `status=assembled`
- `definition`
- `definition_path`
- `first_level_manifest`
- `first_level_manifests`

Failure returns:

- `status=failed`
- `stage`
- `error_code`
- `message`
- bounded `details`
- `recoverable`

## SecondLevelSkillExecutionRequest

Execution input.

Fields:

- `second_level_skill_id`
- `inputs`
- `user_id`
- `source_run_id`

Validation:

- definition id required
- required input keys from `input_contract.required` must exist

## SecondLevelSkillExecutionResult / Failure

Success returns:

- `status=completed`
- `second_level_skill_id`
- `run_id`
- `first_level_skill_id`
- `first_level_skill_ids`
- `artifact_refs`
- `audit_relation_refs`
- `output_summary`
- `skill_execution_report_path`
- `skill_execution_report_paths`

Failure returns:

- `status=failed`
- `stage`
- `error_code`
- `message`
- bounded `details`
- optional `run_id`

## Relationships

- One second-level definition uses the explicitly declared first-level skills in order.
- One execution creates one run.
- One successful execution produces at least one artifact ref.
- One successful execution writes audit relations:
  - run uses second-level skill
  - second-level skill uses each first-level skill
  - run produced artifact
  - optional source run/acquisition relation
