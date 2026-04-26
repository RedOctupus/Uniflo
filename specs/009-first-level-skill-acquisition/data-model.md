# Data Model: First-level Skill Retrieval And Acquisition

## SkillAcquisitionRequest

Structured input for P2-2 acquisition.

Fields:

- `query`: natural-language user need.
- `platform`: optional first-level platform constraint or caller override.
- `category`: optional first-level category constraint or caller override.
- `limit`: maximum candidates per source.
- `allow_local_search`: whether local runnable first-level search may run.
- `allow_remote_search`: whether remote first-level search/install may run.
- `allow_create_fallback`: whether P2-1 controlled creation may run.
- `remote_sources`: ordered remote source types; defaults to `skillsmp`, `skillhub`.
- `remote_source_ref`: optional explicit remote reference, primarily for GitHub URL installs or confirmation.
- `remote_confirmation`: `none`, `confirm`, or `reject`.
- `confirmed_source_type`: source type selected for confirmation install/rejection.
- `confirmed_source_ref`: source ref selected for confirmation install/rejection.
- `dependency_confirmation`: `none`, `confirm`, or `reject`.
- `confirmed_dependency_plan_id`: dependency plan selected for install/rejection.
- `confirmed_skill_id`: installed skill id whose dependencies are being confirmed.
- `allow_dependency_install`: whether allowlisted dependency installation may be offered.
- `verification_inputs`: optional minimum execution inputs; defaults to acquisition query and inferred constraints.
- `creation_request`: optional controlled P2-1 creation request payload.

Validation:

- `query` must be non-empty.
- `limit` is bounded to a small positive value.
- `github` in `remote_sources` requires `remote_source_ref`.
- `confirm` or `reject` requires `confirmed_source_type` and `confirmed_source_ref`.
- `dependency_confirmation=confirm` or `reject` requires `confirmed_dependency_plan_id` and `confirmed_skill_id`.

## SkillAcquisitionNeed

Internal bounded interpretation of natural-language need.

Fields:

- `original_query`: original request text.
- `normalized_query`: search-oriented query text.
- `search_terms`: bounded list of terms for local/remote search.
- `platform`: inferred or caller-provided platform hint.
- `category`: inferred or caller-provided category hint.
- `constraints`: bounded constraints such as city/days.
- `interpreter`: `llm`, `rule_fallback`, or `explicit`.
- `confidence`: bounded confidence value.

Validation:

- Must never contain multi-step plans, second-level assembly instructions, memory/recommendation directives, or provider secrets.
- Caller-provided platform/category overrides inferred values.

## SkillAcquisitionExplanationStep

Bounded explanation item for one branch decision.

Fields:

- `stage`: one of `local_hit`, `local_miss`, `local_disabled`, `remote_hit`, `remote_confirmation_required`, `remote_install`, `remote_install_rejected`, `remote_miss`, `remote_disabled`, `dependency_confirmation_required`, `dependency_install`, `dependency_install_rejected`, `execution_verification`, `execution_verification_failed`, `local_create_fallback`, `create_disabled`, `failure`.
- `reason`: short safe reason.
- `source_type`: optional source type.
- `source_ref`: optional source reference.
- `candidate_count`: summarized count.
- `candidates`: bounded candidate summaries.
- `blocked_reason`: safe blocked/failure text.
- `metadata`: bounded metadata such as installed skill id, confirmation decision, or need interpretation mode.

Validation:

- Candidate summaries are capped.
- Blocked reasons must not include stack traces, secrets, raw provider payloads, or unrestricted paths.

## PendingRemoteCandidate

Result-side summary used when remote confirmation is required.

Fields:

- `source_type`
- `source_ref`
- `name`
- `description`
- `platform`
- `category`
- `install_reason`
- `risk_summary`
- `boundary`

Validation:

- Must be sufficient for caller/user confirmation.
- Must not include raw provider payload or credentials.

## PendingDependencyPlan

Result-side summary used when an installed remote skill needs user confirmation
before installing allowlisted external dependencies.

Fields:

- `plan_id`
- `skill_id`
- `dependencies`
- `install_commands`
- `risk_summary`
- `boundary`

Validation:

- Dependencies must be allowlisted.
- Commands must be bounded and must not include provider secrets.
- The initial allowlist contains `agent-browser`.

## SkillUsabilityVerification

Result-side summary for the confirmed remote install usability gate.

Fields:

- `dependency_ready`
- `missing_dependencies`
- `dependency_install_attempted`
- `execution_verified`
- `execution_status`
- `selected_command`
- `report_path`
- `summary`
- `blocked_reason`

Validation:

- Missing dependencies and blocked reasons are bounded.
- Verification summaries do not expose stack traces, secrets, raw provider payloads, or unrestricted paths.

## SkillAcquisitionResult

Final or pending acquisition outcome.

Fields:

- `status`: `local_hit`, `remote_confirmation_required`, `dependency_confirmation_required`, `remote_install`, `local_create_fallback`, or `failed`.
- `skill_id`: selected/installed/created skill id when available.
- `manifest`: local manifest when available.
- `installed_path`: local installed skill directory when available.
- `source_type`: final or pending source type.
- `source_ref`: final or pending source reference.
- `pending_remote_candidate`: optional confirmation candidate summary.
- `pending_dependency_plan`: optional dependency confirmation summary.
- `usability_verification`: optional dependency and minimum execution verification summary.
- `explanation`: ordered explanation steps.
- `failure`: optional bounded final failure summary.

State transitions:

- `local_hit`: local runnable candidate selected.
- `remote_confirmation_required`: remote candidate selected, install not yet run.
- `remote_install`: confirmed remote candidate installed and verified locally.
- `dependency_confirmation_required`: confirmed remote candidate installed locally, but missing allowlisted dependency confirmation is required before success.
- `local_create_fallback`: P2-1 creation fallback succeeded.
- `failed`: no enabled branch produced a directly usable first-level skill.
