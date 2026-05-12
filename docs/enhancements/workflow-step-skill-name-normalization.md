# Workflow Step Skill Name Normalization

## Context

Workflow plans can mark a step as `kind: skill`. In validation, the family
day-trip workflow used:

```json
{
  "kind": "skill",
  "name": "天气查询",
  "skill": "weather"
}
```

The step worked conceptually, but the canonical Skill name should be stable and
machine-readable. Ideally, `name` or a dedicated `skill` field should reference
the exact Skill id, such as `weather`.

## Future Enhancement

Normalize workflow Skill references against the current Skills registry.

## Desired Behavior

- A `kind: skill` step should identify the exact local Skill id.
- Rendered Applications should preserve canonical Skill references.
- Human-facing labels can still exist separately from machine-facing Skill ids.
- Validation should warn or fail when a `kind: skill` step references an
  unknown Skill.

## Possible Implementation Points

- Extend `WorkflowStep` with optional `label` and canonical `name` semantics.
- Or add a dedicated `skill` field for `kind: skill` steps and keep `name` as a
  display label.
- Pass available Skill names into `validate_workflow_plan` or add a separate
  registry-aware validation layer.
- Keep the first version non-breaking by warning before enforcing.

## P2 Relationship

This is not a P2 first-version blocker. The first loop can save and reuse
Applications, but canonical Skill references are needed before building a
reliable workflow executor or visual editor.
