# Workflow Step Dependency Quality

## Context

P2.2/P2.3 saves Applications as second-level workflow Skills. Each workflow step
can include `depends_on`, but current model-generated plans may leave dependency
lists empty even when later steps clearly consume earlier outputs.

Example:

```text
s1: extract reading insights
s2: extract interview pain points
s3: map interview pain points to reading framework
s4: write the action brief
```

The ideal dependencies are:

```text
s3 depends_on: s1, s2
s4 depends_on: s3
```

The current first version may still save a useful Application with empty
dependencies. This is acceptable for P2 because the first workflow loop is not a
strict DAG executor.

## Future Enhancement

Improve dependency quality for saved workflow Applications.

## Desired Behavior

- If a step input references earlier step outputs, `depends_on` should list the
  referenced step ids.
- Rendered Applications should preserve meaningful dependency chains.
- Future UI or workflow execution views should be able to display the step
  graph clearly.

## Possible Implementation Points

- Strengthen `workflow-lifecycle` examples for dependency fields.
- Add optional warnings in `validate_workflow_plan` when likely dependencies are
  missing.
- Add a separate `suggest_dependencies` action to the workflow tool if prompt
  guidance is not enough.
- Keep warnings non-blocking until Uniflo has a real workflow executor.

## P2 Relationship

This is not a P2 release blocker. P2 requires structured steps and traceable
workflow planning, but exact dependency inference can be improved later.
