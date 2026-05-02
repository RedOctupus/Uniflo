# Workflow App Saved Trace Event

## Context

P2.3 records Application rendering with `workflow_app_rendered`. The actual save
is currently represented by the following `write_file` tool trace that writes
`SKILL.md` under `<workspace>/skills/second_level`.

This is sufficient for the first implementation, but a dedicated save event may
make future frontend timelines and audit views clearer.

## Future Enhancement

Add a dedicated trace event:

```text
workflow_app_saved
```

## Desired Behavior

- `workflow_app_rendered` records that path/content was generated.
- `workflow_app_saved` records that the Application was actually persisted.
- The save event includes:
  - Application name
  - target path
  - source Run id
  - source workflow title or id
  - confirmation method/token when confirmation guards exist

## Possible Implementation Points

- Emit `workflow_app_saved` after a successful `write_file` under
  `<workspace>/skills/second_level`.
- Correlate the write with the previous `workflow_app_rendered` event in the
  same Run.
- Avoid emitting the event for arbitrary file writes outside Application saves.

## P2 Relationship

This is not a P2 release blocker. The current first version uses
`workflow_app_rendered` plus `write_file` trace as the save record.
