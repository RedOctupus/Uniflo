# Data Model: P2-10 Remote Skill Install And Dependency Execution Closeout

## Remote Candidate Evidence

- `source_type`: remote source, usually `skillsmp` or `skillhub`
- `source_ref`: confirmed package or source reference
- `name`, `description`: remote candidate presentation fields
- `platform`, `category`: requested or inferred first-level capability family
- `metadata_summary`: bounded provider metadata useful for identity matching
- `install_reason`, `risk_summary`, `boundary`: user-facing confirmation context

## Installed Skill Identity Evidence

- `candidate_source_ref`: confirmed source reference
- `candidate_name`, `candidate_description`: confirmed candidate identity
- `installed_skill_id`: local skill id produced by install
- `installed_path`: local path of installed bundle
- `manifest_name`, `manifest_description`, `manifest_platform`, `manifest_category`
- `parsed_name`, `parsed_description`: parsed `SKILL.md` identity
- `selected_command`: command used for minimum verification when applicable
- `capability_terms`: normalized capability and need terms used for matching
- `identity_match`: boolean result
- `mismatch_reason`: bounded reason, with `installed_skill_mismatch` for hard mismatch

## Dependency Plan Evidence

- `plan_id`: stable id for the missing dependency set
- `skill_id`: installed Skill awaiting dependency confirmation
- `dependencies`: missing dependency names
- `install_commands`: allowlisted commands proposed for confirmation
- `status`: `pending`, `confirmed`, `rejected`, `installed`, or `failed`
- `error_code`: `dependency_confirmation_required` or `dependency_install_failed`
- `risk_summary`, `boundary`: user-facing safety context

## Execution Verification Evidence

- `dependency_ready`: whether dependencies are available
- `dependency_install_attempted`: whether dependency install ran after confirmation
- `execution_verified`: final verification gate result
- `execution_status`: bounded runtime status
- `selected_command`: verification command if command-based
- `report_path`: local report path when produced
- `output_summary`: bounded output text or structured summary
- `semantic_verification_status`: `completed` or `failed`
- `error_code`: stable failure code
- `blocked_reason`: bounded reason for failure
- `provider`, `source_type`, `is_mock_or_demo`: provenance and mock/demo evidence

## Continuation Evidence

- `state_type`: `remote_confirmation`, `dependency_confirmation`, `auto_compose_remote_confirmation`, or `auto_compose_dependency_confirmation`
- `original_user_input`: natural-language request that created the pending state
- `acquisition_request`: serializable request to resume
- `pending_acquisition_result`: candidate or dependency result that created the pending state
- `auto_compose_continuation`: plan, acquired results, current need index, pending request, and pending result

## State Transitions

1. `remote_confirmation_required` -> user ambiguous -> same pending state.
2. `remote_confirmation_required` -> user rejects -> structured failure/cancellation.
3. `remote_confirmation_required` -> user confirms -> install -> identity gate.
4. identity mismatch -> failed with `installed_skill_mismatch`.
5. identity match -> dependency gate.
6. dependency missing -> `dependency_confirmation_required`.
7. dependency pending -> user ambiguous -> same pending state.
8. dependency pending -> user rejects -> structured failure/cancellation.
9. dependency pending -> user confirms -> dependency install -> verification.
10. verification pass -> `remote_install`.
11. verification fail -> failed with stable error code and evidence.
