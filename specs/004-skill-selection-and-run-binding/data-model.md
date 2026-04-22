# Data Model: Skill Selection and Run Binding

## Run

**Purpose**: Existing run-owned execution spine that now also carries the current single-skill binding outcome.

**Relevant Existing Fields**:

- `run_id`
- `goal`
- `status`
- `stage`
- `second_level_skill_id`
- `shared_context`
- `updated_at`

**Behavior for This Slice**:

- Before and after selection, the run remains in `waiting_input/plan_build`.
- On selector success, `second_level_skill_id` is written for the current plan version.
- On selector failure, `second_level_skill_id` remains unset or is cleared if a previous binding is superseded.

**Validation Rules**:

- Selector success must not move the run into execution state.
- A stale binding must not survive as authoritative for a newer plan version unless explicitly validated.

## Plan

**Purpose**: Existing user-visible control object that defines which plan version selection applies to.

**Relevant Existing Fields**:

- `plan_id`
- `run_id`
- `version`
- `status`
- `summary`
- `steps`
- `planner_mode`
- `planner_fallback_reason`

**Behavior for This Slice**:

- Selector evaluation is always scoped to the current plan version in `awaiting_confirmation`.
- Replan creates a new authoritative plan version and invalidates or supersedes earlier selector outcomes.

## SkillSelectionInput

**Purpose**: Internal bounded selector input built from existing run and plan state.

**Fields**:

- `run_id`
- `plan_id`
- `plan_version`
- `goal`
- `plan_summary`
- `plan_steps`
- `planner_mode`
- `planner_fallback_reason`
- `normalized_goal`
- `domain`
- `resource_needs`
- `constraints`
- `missing_info`
- `shared_context_summary`

**Validation Rules**:

- Built only from already persisted or safely recomputable run/plan inputs.
- Must not include prompt text, provider output, secrets, or unrestricted file paths.

## SkillSelectionCandidate

**Purpose**: Bounded candidate record used for ranking and explanation.

**Fields**:

- `skill_id`
- `score`
- `executable`
- `reason_summary`

**Validation Rules**:

- Reasons remain short, safe, and deterministic.
- Only active executable manifest candidates may become a final bound selection.

## SkillSelectionOutcome

**Purpose**: Internal normalized selector result returned to the run-owned lifecycle layer.

**Fields**:

- `selected`: boolean
- `selected_skill_id`: optional stable skill id
- `failure_category`: optional bounded selector failure category
- `reason_summary`: bounded safe explanation
- `candidate_summaries`: bounded ordered competing candidates
- `plan_id`
- `plan_version`

**Validation Rules**:

- Exactly one of `selected_skill_id` or `failure_category` should be present.
- `selected_skill_id` must map to one active executable local skill.
- `failure_category` must come from the bounded selector category set.

## SkillSelectionFailureCategory

**Purpose**: Stable, pre-bridge, audit-safe classification for binding outcomes.

**Allowed Values**:

- `no_skill_match`
- `ambiguous_skill_match`
- `unsupported_for_execution`

**Usage**:

- Appears in selector event payloads and any optional run/audit summary fields added for this slice.
- Does not replace `ExecutionBridgeFailureCategory`.

## RunEvent Additions

**Existing Event Types Reused**:

- `plan.created`
- `plan.replanned`
- `audit.relation_recorded`

**Additive Event Types Proposed**:

- `skill.selection_succeeded`
- `skill.selection_failed`
- `run.skill_bound`
- `run.skill_binding_cleared`

**Payload Fields**:

- `plan_id`
- `plan_version`
- `selected_skill_id`
- `failure_category`
- `reason_summary`
- `candidate_summaries`

**Validation Rules**:

- Payloads must be bounded and privacy-safe.
- Candidate summaries should include only stable ids, bounded scores, and short explanations.

## AuditRelationRef Usage

**Purpose**: Explain which reusable skill the run is prepared to use without changing audit response shape.

**Relation Types Used**:

- existing `uses_skill` for successful binding
- existing `has_plan` remains unchanged and continues to link run and plan

**Validation Rules**:

- Relation refs should use stable safe skill ids only.
- Failure cases do not require a fake relation if no skill is bound.

## SharedContext Usage

**Purpose**: Provide bounded existing context that can improve selection without inventing a new run-owned semantic object.

**Relevant Existing Fields**:

- `goal`
- `confirmed_facts`
- `used_skills`
- `used_tools`
- `data_ingest_sources`

**Behavior for This Slice**:

- May contribute tie-breaking or unsupported classification.
- Should not become a second authoritative binding source when `second_level_skill_id` is present.
