# Dialog Intent Policy Follow-up

## Status

Deferred follow-up after `P2-6D` natural-language provider and renderer
closeout.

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

## Remaining Risk

The current dialog intent layer is not yet a complete LLM dialog policy.

Known gaps:

- complex natural-language replies can carry multiple intents
- users may answer with a question rather than direct confirmation
- adjustment requests can include several modifications at once
- subtle rejection or hesitation may not be fully represented
- future memory-aware dialog may need additional context and priority rules

These gaps do not invalidate `P2-6D`; they define the next policy-hardening
boundary.

## Deferral Decision

Do not implement the complete LLM dialog policy in `P2-6D` closeout.

Clear production misclassifications may be fixed as focused `P2-6D` bugfixes if
they violate the current state-aware safety contract. Broader policy work should
be handled as a separate slice, recommended around P3 memory/dialog enhancement
when richer conversation context is available.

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
