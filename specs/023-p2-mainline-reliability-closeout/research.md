# Research: P2-9 Mainline Reliability Closeout

## Decision: Real Mode Rejects Mock Success

**Rationale**: P2-8 validation showed that mock/demo output can pollute real acceptance. P2-9 must treat mock/demo/placeholder or empty provider output as failure unless the user explicitly asks for development/mock debugging.

**Alternatives considered**: Allow mock fallback with warning; rejected because user-facing success would still be false.

## Decision: Pending State Remains In Chat Session Metadata

**Rationale**: The existing chat runtime already persists pending interactions in session metadata and both streaming/non-streaming paths call the same P2 handler. Strengthening this path is lower risk than creating a new state store.

**Alternatives considered**: Add a new pending table; rejected as unnecessary for P2-9 and potentially duplicative.

## Decision: Trigger Status Comes From Downstream Evidence

**Rationale**: A trigger wrapper can complete while personal-space, second-level, first-level, or provider execution failed. The trigger run status must inspect nested execution status, output summary, records, provider errors, artifact refs, and failed step metadata.

**Alternatives considered**: Continue using wrapper status only; rejected because it is the false-success bug.

## Decision: Trigger Input Query Is Stable Unless Explicitly Overridden

**Rationale**: Scheduling language is control text, not business query. Saved asset confirmed inputs are the most reliable source for city, dates, travelers, and query.

**Alternatives considered**: Rebuild query from the trigger prompt; rejected because it concatenates control language into business parameters.

## Decision: Unsupported Non-Tourism Complex Tasks Fail Recoverably

**Rationale**: P2-9 must not implement new office/project-management providers. It should honestly report missing capability and preserve context for user recovery.

**Alternatives considered**: Route to generic chat; rejected because it loses mainline context and hides capability gaps.
