# Second-Level Skill Confirmation Guard

## Context

P2.2/P2.3 introduces Applications as product-facing second-level workflow
Skills. The first implementation relies on agent policy and trace verification:
the agent should only write to `<workspace>/skills/second_level` after the user
confirms saving the completed workflow as an Application.

This is enough for the first backend loop, but it is not a hard safety boundary.
A future model mistake could still call `write_file` against
`skills/second_level` too early.

## Future Enhancement

Add a code-level confirmation guard before frontend Application save cards are
introduced.

Target product flow:

```text
workflow completes
-> backend/frontend emits a save-Application card
-> user clicks Confirm Save
-> confirmation token/state is recorded
-> write to <workspace>/skills/second_level is allowed
```

## Desired Behavior

- Before confirmation, writes under `<workspace>/skills/second_level` are
  rejected unless they are part of a trusted migration/test/debug path.
- After confirmation, exactly the approved Application path can be written.
- The save action is traceable and linked to the source Run/workflow.
- The frontend presents this as a separate card, not just natural-language
  confirmation in chat.

## Possible Implementation Points

- Add a session-scoped confirmation state such as
  `pending_workflow_app_confirmation` and `confirmed_workflow_app_creation`.
- Emit a confirmation payload containing:
  - source `run_id`
  - workflow title
  - normalized Application name
  - target second-level Skill path
  - short workflow summary
- Require a confirmation token before allowing `write_file` to write under
  `<workspace>/skills/second_level`.
- Enforce the guard in the file-writing path or a write policy layer, not only
  in prompt instructions.

## Open Design Questions

- Should the guard live inside `WriteFileTool`, a filesystem policy wrapper, or
  an agent hook?
- Should tests and local developer tools bypass the guard through an explicit
  debug flag?
- Should confirmation allow one exact path only, or a short-lived directory
  scope for resources alongside `SKILL.md`?
- Should the save event be named `workflow_app_saved` in addition to the existing
  `workflow_app_rendered` event?

## Relationship to P2.2/P2.3

Do not block the first workflow/Application loop on this guard. Implement P2.2
and P2.3 first with:

```text
WorkflowTool renders path/content
-> agent asks for confirmation
-> write_file saves after confirmation
-> trace records workflow_planned and workflow_app_rendered
```

Add this guard when the frontend save card becomes part of the product flow.
