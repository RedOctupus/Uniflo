# Data Model: P2-8 Complex Mainline Closeout

## CapabilityCoverage

- `required_capability_areas`: normalized areas inferred from the user request.
- `covered_capability_areas`: areas satisfied by a candidate's second-level metadata and first-level refs.
- `missing_capability_areas`: required areas not covered by the candidate.
- `coverage_sufficient`: true only when no required area is missing.
- `coverage_reason`: short explanation for presentation and tests.

## AutoComposeContinuation

- `original_user_input`: natural-language request that started composition.
- `request`: normalized auto-compose request options.
- `plan`: fixed composition plan created before interruption.
- `acquisition_results`: completed first-level acquisition results.
- `current_need_index`: zero-based first-level need index awaiting confirmation.
- `pending_acquisition_request`: acquisition request that requires remote or dependency confirmation.
- `pending_acquisition_status`: remote or dependency pending status.
- `metadata`: provider risk, candidate summary, and route context.

## ProviderEvidence

- `provider`: resolved provider or source name.
- `source_type`: local, local default, local factory, SkillsMP, SkillHub, GitHub, or command.
- `source_ref`: source reference or skill id.
- `adapter_name`: adapter name only when an adapter is actually used.
- `is_mock_or_demo`: explicit mock/demo flag.
- `semantic_verification_status`: completed, failed, blocked, or pending.
- `semantic_blocked_reason`: structured reason such as `semantic_output_mismatch`.
- `report_path`: execution report path when available.

## ConstraintPropagation

- `query`: original query or execution query.
- `city`: user-specified or extracted city.
- `location`: user-specified or extracted location.
- `date_range`: normalized date range when available.
- `constraints`: extra normalized constraints passed through acquisition and data ingest.

## State Transitions

- `candidate_confirmation` + sufficient confirm -> input collection.
- `candidate_confirmation` + insufficiency rejection -> `auto_compose_continuation`.
- `auto_compose_continuation` + remote/dependency pending -> confirmation state.
- confirmation accepted -> resume acquisition and composition.
- confirmation rejected or semantic failure -> fallback or structured failure.
- validated execution -> post-execution review.
- save accepted -> personal-space asset.
- trigger request after save -> trigger clarification/confirmation.
