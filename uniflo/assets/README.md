# Assets

Workspace-scoped asset index for user-created reusable objects.

The current implementation focuses on Applications, which are saved
second-level workflow Skills under:

```text
<workspace>/skills/second_level/<application-name>/SKILL.md
```

When an Application is rendered and then successfully written, the agent records
an `application` asset in:

```text
<workspace>/assets/assets.json
```

This asset index is a sidecar. It helps APIs and the agent find saved user
assets, but it must not block the underlying Run, tool execution, or Application
save flow.

Current scope:

- Register saved Applications as assets.
- Expose assets through read-only API routes.
- Inject a compact User Assets summary into the agent context.

Out of scope for this stage:

- Asset search tools.
- Tags, versions, deletion, and editing.
- Workflow draft storage.
- Frontend asset cards.
