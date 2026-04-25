# Dialog Intent Policy Follow-up

## Status

Closed for the P2-11 LLM-agent dialog and tool argument policy slice. The
remaining future work is limited to P3 memory-aware dialog and later product
policy refinements, not P2 confirmation safety.

## P2-11 Outcome

`P2-11` introduced a unified LLM-agent policy layer for dialog decisions and
tool argument mapping. Pending-state replies now carry policy evidence,
allowed-action checks, confidence, fallback reasons, and safety blocks. Ambiguous
remote/dependency/trigger replies remain non-advancing, and rules are retained as
guardrails rather than the main understanding path.

## Current P2-6D Boundary

`P2-6D` introduced schema-backed `DialogIntentDecision` handling for pending
states and deterministic fallback behavior. The current implementation covers
state-aware candidate confirmation, execution confirmation, save, end without
save, adjustment request, ambiguous/question replies, missing-input replies, and
remote/dependency safety gates.

High-risk actions remain safe by default:

- remote install
- dependency install
- execution
- save
- adjusted execution

These actions require explicit state-appropriate intent. Ambiguous remote or
dependency replies keep the pending state and do not install or execute.

`P2-8` extends the same safety model to auto-compose remote/dependency
continuation and coverage-driven candidate rejection. It still does not attempt
to solve full multi-intent dialog policy.

## Remaining Risk

The current dialog intent layer is no longer only a phrase helper or local
fallback. It is a policy-gated LLM-agent path with deterministic safety fallback.

Known gaps:

- complex natural-language replies can carry multiple intents
- users may answer with a question rather than direct confirmation
- adjustment requests can include several modifications at once
- subtle rejection or hesitation may not be fully represented
- future memory-aware dialog may need additional context and priority rules

These gaps do not invalidate `P2-11`; they define future P3 or governance work
once memory-aware dialog exists.

## Deferral Decision

Do not implement the complete LLM dialog policy in `P2-8` closeout.

Clear production misclassifications may be fixed as focused P2 bugfixes if
they violate the current state-aware safety contract. Broader policy work should
be handled as `P2-9`, before P3 memory/dialog enhancement depends on richer
conversation context.

## P2-7 Impact

This follow-up does not block `P2-7`.

`P2-7` can build trigger creation and trigger management on explicit
confirmation gates and safe defaults. It does not require a complete dialog
policy before it can trigger saved local or personal-space second-level skills.

## Non-goals

This follow-up is not:

- P2-7 scheduled or condition-triggered execution.
- P3 memory implementation.
- Recommendation or learning.
- Market or identity governance.
- A reason to weaken remote/dependency/execution/save confirmation gates.
