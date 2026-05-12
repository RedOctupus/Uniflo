# Workflow Planning Enforcement for Complex Multi-Skill Requests

## Context

P2.2/P2.3 adds a policy-driven workflow loop:

```text
complex request
-> validate temporary workflow with workflow.validate_plan
-> trace workflow_planned
-> complete current task
-> ask whether to save as an Application
-> after confirmation, render and write a second-level Skill
```

Manual CLI validation with a realistic request showed that the model can
complete a complex task and ask whether to save an Application, but skip
`workflow.validate_plan` during the first turn.

Observed request shape:

```text
Turn one course reading and a few interview notes into a one-page Chinese
action brief. Use this material now, and after completion ask whether to save it
as an Application.
```

Observed behavior:

- The agent completed the brief.
- The agent asked whether to save the reusable flow.
- After confirmation, the agent rendered and saved
  `skills/second_level/weekly-reading-interview-brief/SKILL.md`.
- The first turn did not call `workflow.validate_plan`, so no
  `workflow_planned` trace event was recorded.

## Future Enhancement

Strengthen workflow planning enforcement for complex requests that one skill
cannot satisfy alone.

The workflow trigger is not "weekly", "recurring", or "reusable" by itself.
Those are save-as-Application signals. The workflow trigger is:

```text
the request is complex
and no single existing skill clearly covers it
and multiple skills/tools/stages are needed
```

In that case, the agent should call `workflow.validate_plan` before executing
the task.

## Desired Behavior

- Natural-language requests trigger workflow planning when they require multiple
  skills/tools/stages and no single skill is enough.
- `workflow_planned` appears before any Application rendering.
- Confirmation and save behavior remains unchanged:
  `workflow.render_second_level_skill` only after explicit user confirmation.
- Recurring/reusable language should influence whether to ask to save as an
  Application after execution, not whether the task needs workflow planning.

## Possible Implementation Points

- Tighten `workflow-lifecycle` instructions:
  - complex request + no single skill covers it + multiple stages/skills/tools
    needed => validate a temporary workflow first
  - recurring/reusable/weekly/save-as-Application language => after successful
    execution, ask whether to save the workflow as an Application
  - finishing the task without validation is only acceptable when a single
    existing skill clearly covers the whole task or the task is ordinary
    one-step chat/tool use
- Add examples to the lifecycle skill for complex requests that should trigger
  workflow planning.
- Consider a lightweight deterministic hint in context building for requests
  that combine multiple verbs/stages and no single matching skill.
- Add a regression test with a scripted provider or prompt snapshot that
  verifies complex multi-skill requests include `workflow.validate_plan` before
  render/save.

## Acceptance Criteria

- A complex CLI prompt that no single skill can satisfy produces at least one
  `workflow_planned` trace event before the user confirmation turn.
- Before confirmation, no `workflow_app_rendered` event is recorded.
- After confirmation, exactly one `workflow_app_rendered` event is recorded and
  the following `write_file` saves the Application under
  `<workspace>/skills/second_level/<app-name>/SKILL.md`.

## Relationship to P2.2/P2.3

This does not block the current minimal loop. The current implementation can
save Applications after confirmation, but workflow planning is still policy
driven and may be skipped by a model on terse requests.
