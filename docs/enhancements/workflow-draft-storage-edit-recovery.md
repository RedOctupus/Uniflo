# Workflow Draft Storage, Editing, and Recovery

## Context

P2.2 keeps temporary workflow plans in the active session/messages and Run
trace. This is enough for the first workflow loop, but it does not support
long-lived draft workflows.

If the user waits too long, context is compacted, or the app restarts, the
temporary plan may not be recoverable as an editable workflow draft.

## Future Enhancement

Persist workflow drafts separately from finalized Applications.

Possible storage:

```text
<workspace>/workflows/drafts/<workflow_id>.json
```

or as an asset in a future asset store:

```text
<workspace>/assets/workflows/<workflow_id>.json
```

## Desired Behavior

- A planned workflow can be saved as a draft before it becomes an Application.
- Users can inspect and edit draft workflow steps.
- Drafts can survive context compaction, app restart, or delayed confirmation.
- A draft can later be promoted into an Application under
  `<workspace>/skills/second_level`.

## P2 Relationship

This is not a P2 release blocker. P2 only requires session/trace-level temporary
workflow planning and confirmed Application saving.
