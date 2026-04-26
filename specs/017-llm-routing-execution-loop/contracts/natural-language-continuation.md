# Contract: Natural Language Continuation

## Public Surfaces

### `/api/chat`

Request keeps the existing chat request shape. The service uses `session_id` to continue pending state when provided.

Response keeps existing chat response compatibility and adds metadata:

- `metadata.route_type`
- `metadata.next_action`
- `metadata.classifier_source`
- `metadata.fallback_reason`
- `metadata.pending_state`
- `metadata.execution`
- `metadata.acquisition`

Non-chat route responses must include user-readable `content`, not only raw internal JSON.

### `/api/interaction/route`

Existing route-only behavior remains compatible. New classifier metadata may be added, but current callers can still read route type, status, next action, candidates, clarification questions, and failures.

## Continuation Rules

- If a session has pending state, `/api/chat` processes that state before new classification.
- Candidate confirmation accepts ordinary confirmations such as "confirm", "use the first", "就用这个", and rejects/cancels explicit negative replies.
- Required input extraction must be schema validated and may degrade to rule extraction.
- Execution only occurs after parameter confirmation.
- Remote or dependency acquisition confirmation remains pending until explicit user confirmation or rejection.
- Clarification replies are appended to the original prompt and classified again with pending context.

## Failure Contract

- LLM classifier failure returns deterministic fallback metadata and does not fail `/api/chat`.
- LLM extractor failure returns rule fallback metadata and does not fail `/api/chat`.
- P2-2/P2-3/P2-5 structured failures are surfaced as failed or waiting-input chat responses with details bounded for user display.
- Pending states are never reported as successful execution.
