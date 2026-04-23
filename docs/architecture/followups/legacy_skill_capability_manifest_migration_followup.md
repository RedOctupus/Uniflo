# Legacy Skill Capability Manifest Migration Follow-up

## Background

`005-skill-capability-driven-routing` promotes structured capability metadata into `SkillManifest` and makes router scoring prefer declared capability data over platform-name heuristics.

During implementation, the repository was found to contain existing user skill manifests whose `capabilities` field is not yet structured metadata. Several manifests still store `capabilities` as a flat string list such as:

- `analytics.report.collect`
- `repo.ci.collect`

To avoid breaking `003` and `004` run paths or local skill registry loading, `005` adds a compatibility coercion layer in `modules/data_ingest/skill_registry/models.py` that converts these legacy list values into the new structured capability model at load time.

## Why This Is Still Follow-up Work

The compatibility coercion is intentionally transitional.

It preserves runtime compatibility, but it is not the desired long-term state because:

1. The inferred mapping from dotted strings to `domains/resources/intents` is only heuristic.
2. Legacy manifests still do not declare executable modes and resource coverage as explicitly as the new schema intends.
3. Keeping too much meaning in coercion logic would reintroduce hidden routing policy outside manifest-authored declarations.

## Target State

The repository should eventually migrate remaining legacy manifests to the formal structured schema directly inside `manifest.json`:

- `capabilities.domains`
- `capabilities.resources`
- `capabilities.intents`
- `capabilities.executable_modes`

At that point, the compatibility coercion path can be narrowed further or removed.

## Recommended Follow-up Scope

1. Inventory every manifest still using list-shaped or otherwise legacy `capabilities`.
2. Backfill each manifest to the structured schema explicitly.
3. Add a validation check or test that flags newly introduced legacy-shaped `capabilities`.
4. Remove or minimize the load-time coercion once repository manifests are migrated.

## Non-goals

- This follow-up does not require changing the `005` run selector contract.
- This follow-up does not require expanding into remote market install/search behavior.
- This follow-up does not require multi-skill orchestration or richer recommendation ranking.
