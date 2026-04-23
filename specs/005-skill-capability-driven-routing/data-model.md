# Data Model: Skill Capability-Driven Routing

## SkillManifest

**Purpose**: Existing local-skill registry record that now gains explicit routing capability metadata without replacing legacy registry fields.

**Relevant Existing Fields**:

- `skill_id`
- `name`
- `platform`
- `category`
- `status`
- `workflow_compatible`
- `description`
- `source_type`
- `source_ref`
- `skill_dir`

**New Additive Field**:

- `capabilities: SkillCapabilityManifest | None`

**Validation Rules**:

- Existing manifests without `capabilities` must still parse and serialize.
- `platform` and `category` remain required for registry compatibility even when capabilities are present.
- Capability declarations must stay bounded, JSON-serializable, and safe to expose through existing manifest/admin surfaces if listed.

## SkillCapabilityManifest

**Purpose**: Formal explicit routing declaration embedded inside a manifest.

**Fields**:

- `domains: list[str]`
- `resources: list[str]`
- `intents: list[str]`
- `executable_modes: list[str]`

**Validation Rules**:

- All fields are optional lists with normalized string values.
- Empty or missing lists are allowed to keep the schema additive.
- Values should be treated case-insensitively by routing logic after normalization.

## FallbackCapabilityProfile

**Purpose**: Internal capability view inferred for a legacy manifest that does not declare `capabilities`.

**Fields**:

- `domains`
- `resources`
- `intents`
- `executable_modes`
- `source: "fallback"`

**Validation Rules**:

- Created only when explicit capability metadata is absent.
- Derived from existing manifest fields through a single bounded helper.
- Must not become a second persistent manifest artifact in this slice.

## SkillCandidate

**Purpose**: Ranked candidate output for the selector and run lifecycle layer.

**Existing Fields**:

- `skill_id`
- `score`
- `reason`
- `executable`
- `supported_needs`

**Expected Additive Routing Metadata**:

- whether routing coverage came from explicit manifest capabilities or fallback inference
- enough deterministic rank context to preserve explicit-over-fallback and source-class tie-break behavior

**Validation Rules**:

- Candidate reasons remain bounded and privacy-safe.
- `supported_needs` or its logical successor must be derived from capabilities, not direct platform-name expansion in the main path.

## SkillSelectionInput

**Purpose**: Existing bounded input built from run and plan context to drive single-skill selection.

**Relevant Fields**:

- `goal`
- `plan_summary`
- `plan_steps`
- `normalized_goal`
- `domain`
- `resource_needs`
- `constraints`
- `missing_info`
- `shared_context_summary`

**Validation Rules**:

- No prompt internals, provider responses, secrets, or unrestricted file paths.
- `domain` and `resource_needs` remain the main request-side routing signals used against capability metadata.

## SkillSelectionOutcome

**Purpose**: Existing normalized selector result that keeps `004` behavior stable while the routing internals change.

**Fields**:

- `selected`
- `selected_skill_id`
- `failure_category`
- `reason_summary`
- `candidate_summaries`

**Validation Rules**:

- Success and failure remain mutually exclusive.
- A selected skill must still be active and executable for the current single-skill run path.
- Failure categories remain the `004` set.

## Run

**Purpose**: Existing run-owned execution record that continues to carry the selected skill binding for the bridge.

**Relevant Fields**:

- `run_id`
- `goal`
- `state`
- `stage`
- `second_level_skill_id`
- `shared_context`

**Behavior for This Slice**:

- `second_level_skill_id` remains the authoritative selected-skill binding.
- `005` changes how that field is chosen, not where it is stored or how `003` consumes it.

## Event and Audit Payload Usage

**Purpose**: Preserve current selector visibility while shifting reasoning to capability metadata.

**Relevant Payload Elements**:

- `selected_skill_id`
- `failure_category`
- `reason_summary`
- `candidate_summaries`

**Validation Rules**:

- Explanations may mention capability coverage in bounded form.
- Payloads remain safe for audit and user-facing debugging.
- No raw provider output, secrets, or unrestricted paths may appear.
