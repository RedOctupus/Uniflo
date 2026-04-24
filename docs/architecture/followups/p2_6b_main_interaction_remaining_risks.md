# P2-6B Main Interaction Remaining Risks Follow-up

## Status

Deferred follow-up after `P2-6B` LLM-assisted routing and execution loop closeout.

## Background

`P2-6B` moved the natural-language main interaction beyond route-only behavior.
The non-streaming and streaming `/api/chat` paths now share the P2-6B handler
for pending state, assisted routing, first-level acquisition, second-level
candidate confirmation, input completion, parameter confirmation, and P2-3
execution.

The closeout also fixed the main safety regression from the initial P2-6B
implementation: remote skill installation and dependency installation now
require explicit confirm or reject text. Ambiguous replies keep the pending
state and do not continue acquisition.

The following issues remain real, but they do not block P2-6B from being
accepted as the minimal main-interaction execution loop.

## Remaining Risks

### Confirmation And Rejection Parsing Is Still Minimal

The current confirmation parser is a bounded hardcoded phrase list. It handles
common replies such as `确认`, `可以`, `继续`, `安装`, `yes`, `ok`, and explicit
rejections such as `取消`, `不要`, `拒绝`, `no`, `cancel`.

This is sufficient for a controlled P2-6B closeout, but it is not a robust
natural-language dialog policy. Users can still express approval, rejection,
hesitation, or questions in forms that are not recognized.

Future work should introduce a schema-validated dialog-intent classifier for
confirmation, rejection, clarification, and modification intent, with the same
safe fallback behavior used by the P2-6B route classifier.

### Parameter Extraction Is Rule-based

P2-6B parameter collection currently works for explicit `key: value` or
`key=value` style input, with a `query` fallback that uses the available prompt
text. This proves the confirmation-to-execution loop, but it does not fully
understand arbitrary parameter descriptions in natural language.

Future work should add schema-validated parameter extraction that can combine:

- declared second-level skill input contracts
- current user reply
- original user request
- pending state
- optional LLM extraction with deterministic fallback

The system should continue to ask for missing values instead of guessing
high-risk parameters.

### Remote Candidate Quality Remains Provider-dependent

P2-6B can safely enter P2-2 acquisition and preserve remote/dependency
confirmation gates, but real remote installation can still fail after explicit
confirmation. The observed closeout case reached SkillsMP successfully but
failed with `installed_skill_mismatch`.

This is not a P2-6B routing bug. It is a provider/package quality and matching
issue that must remain a structured failure, not a mock success.

The related governance follow-up is documented in
`remote_skill_provider_governance.md`.

### Main Interaction Still Stops Before Save Or Adjustment

P2-6B executes the selected second-level skill after user confirmation, but it
does not ask whether to save the skill, save execution-backed reusable assets,
or let the user adjust an unsatisfactory second-level skill. Those behaviors are
the next product slice, not P2-6B.

The expected next slice is `P2-6C`: execution result review, save decision, and
adjustment loop for second-level skills.

## Non-goals

This follow-up is not:

- P2-6C save or adjustment implementation.
- P2-7 scheduled or condition-triggered execution.
- P3 memory, recommendation, or learning.
- Market or Store retrieval.
- A vector database rollout.
- A replacement for P2-2 remote provider governance.

## Acceptance Criteria For Future Work

A future slice that resolves this follow-up should satisfy:

1. Confirmation and rejection handling uses a schema-validated dialog-intent
   classifier or equivalent policy layer.
2. Ambiguous replies continue to be safe by default and never trigger remote
   install, dependency install, or execution.
3. Parameter extraction can parse ordinary natural-language replies, not only
   `key: value`.
4. Parameter extraction failures produce bounded clarification prompts.
5. Remote acquisition failures remain structured failures and are not converted
   into local mock success.
6. The save/adjustment loop is implemented as P2-6C, not folded into this
   follow-up silently.
