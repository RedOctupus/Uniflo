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
- Expose a read-only `assets` agent tool for active asset lookup.

## Agent Tool

The `assets` tool is read-only. It can search, get, and list asset records, but
it must not write assets, write skills, execute Applications, or create Runs.

P3.3 search is deterministic keyword search over asset records. It matches
record text fields such as title, description, path, and selected metadata. It
does not use embeddings, a vector index, or hybrid retrieval.

Search returns asset records only. It does not return the full contents of the
referenced Application `SKILL.md`; the agent must call `read_file` on the
returned path before deciding whether to reuse the Application.

Out of scope for this stage:

- Embedding, vector, RAG, or hybrid asset search.
- Tags, versions, deletion, and editing.
- Workflow draft storage.
- Frontend asset cards.
