# Second-level Skill Result Renderer Follow-up

## Status

Deferred follow-up after `P2-8` complex mainline closeout. This is the planned
`P2-10` formal renderer slice.

## Background

`P2-3` proves that a second-level skill can be a formal local object: it can
reference first-level skills, execute them in an explicit order, persist run
evidence, create artifacts, and record audit relations.

The real three-source validation exposed a remaining product gap: the
second-level execution currently returns structured evidence and per-skill
outputs, but it does not always produce one explicit user-facing conclusion at
the second-level skill boundary.

For example, a second-level skill that calls three first-level skills may finish
successfully and persist:

- per-first-level skill reports
- run summary
- artifact refs
- audit relation refs

However, the final conclusion may still live inside one first-level skill's raw
output, or require a human or later system step to interpret multiple results.

## Problem

Second-level skills need a stable final output contract.

Without an explicit renderer/summarizer step, a second-level skill can prove
that it executed, but may fail to produce a clear answer that can be handed to:

- the end user
- a chat facade
- a downstream run
- a personal asset record
- a Market preview or evaluation flow

This is not an execution failure. It is a missing output-shaping capability.
The system currently has evidence, but does not always have a canonical
conclusion.

## Desired Direction

Introduce a built-in first-level skill for result rendering / summarization.

This should live in the preset skill inventory, for example under
`skills/default`, and should be treated as a normal first-level skill with a
manifest, input contract, output contract, execution policy, and auditability.

The default renderer should be explicitly appended or referenced by every
second-level skill that is expected to return a user-facing answer.

Expected behavior:

```text
second-level skill execution
  -> execute declared first-level skill refs in declared order
  -> collect structured outputs, artifacts, and bounded failures
  -> call preset renderer/summarizer first-level skill
  -> produce final conclusion according to the second-level output contract
  -> persist conclusion as an artifact and audit relation
```

The renderer must not become automatic task decomposition or P3 orchestration.
It should receive already-executed results and a declared output requirement,
then produce a final response.

## Preset Skill Requirement

The renderer/summarizer must be a preset first-level skill, not hidden logic in
the second-level runtime.

Minimum requirements:

1. It is shipped under `skills/default` or another clearly documented built-in
   skill root.
2. It has a stable skill id, for example `result-renderer` or
   `second-level-result-renderer`.
3. It accepts:
   - original user goal
   - second-level skill id
   - ordered first-level execution results
   - artifact refs
   - audit relation refs
   - requested output style or output contract
4. It returns:
   - final user-facing conclusion
   - structured evidence summary
   - unresolved limitations or warnings
   - source artifact refs used to produce the conclusion
5. It is called as a first-level skill and appears in `used_skills`, audit
   relations, and execution evidence.

## Second-level Skill Implication

Future second-level skill definitions should make the final rendering step
explicit.

Possible contract options:

1. Require every user-facing second-level skill to include the preset renderer
   as the final declared first-level ref.
2. Add a dedicated `result_renderer_ref` field to the second-level definition.
3. Allow system policy to inject a default renderer only when the definition
   explicitly opts in.

The important boundary is that the renderer is visible, auditable, and governed
as a first-level skill. It must not be invisible runtime magic.

## Acceptance Criteria For Future Slice

A future implementation should satisfy:

1. A preset renderer/summarizer first-level skill exists in the built-in skill
   inventory.
2. A second-level skill execution produces a canonical final conclusion field or
   artifact, not only per-skill raw outputs.
3. The final conclusion is queryable through run detail or audit/artifact APIs.
4. The renderer invocation is recorded as a normal used first-level skill.
5. The conclusion references the evidence it used.
6. If rendering fails, execution returns a bounded failure with preserved
   first-level evidence.
7. Tests prove the renderer does not search skills, choose skills, split tasks,
   build dependency graphs, or call Market/Scheduler.

## Non-goals

This follow-up is not:

- Automatic multi-skill selection.
- Automatic task decomposition.
- A P3 pipeline engine.
- Memory, recommendation, feedback, or self-learning.
- Market retrieval or publication.
- A replacement for second-level skill audit and artifact persistence.

## Current Status

- Functional status: partially mitigated by `P2-6D` orchestration-level
  renderer for `/api/chat`, with P2-8 preserving provider/source evidence in
  complex candidates and execution metadata.
- Remaining gap: the renderer is still not a formal first-level skill and is
  not recorded as a normal used skill in second-level execution evidence.
- Triggering evidence: `P2-3` real validation produced auditable execution
  evidence, but the final user-facing conclusion was not a canonical
  second-level output.
- Deferral decision: do not implement the formal renderer skill in `P2-8`
  closeout; keep it as `P2-10` before P3 memory/dialog enhancement.
- P2-7 impact: not blocking. P2-7 can trigger saved second-level skills and use
  the current orchestration renderer for user-facing output while this formal
  first-level skill remains deferred.
- Recommended priority: before promoting second-level skills as fully
  productized user-facing reusable assets.
