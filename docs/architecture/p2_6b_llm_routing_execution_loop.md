# P2-6B LLM Routing And Execution Loop

P2-6B extends the P2-6A route-only main interaction into a minimal execution loop.

## Ownership

- `modules.skill_lifecycle` owns capability context collection, LLM-assisted route classification, deterministic fallback, local second-level search, and P2-5 fallback candidate creation.
- `modules.orchestration.api` owns chat-session pending state, user confirmation parsing, parameter collection, first-level acquisition continuation, and second-level execution dispatch.
- `shared.schemas.natural_language_routing` owns the structured contracts for classification, capability context, pending state, parameter extraction, and continuation metadata.

## Runtime Flow

1. `/api/chat` checks existing session pending state before classifying a new prompt. Both non-streaming requests and streaming requests use the same P2-6B pending-state and route handler before falling back to the legacy chat agent path.
2. New prompts call `route_natural_language_interaction`.
3. The routing service builds bounded summaries of local first-level manifests, local second-level definitions, personal-space assets, and pending state.
4. The optional LLM classifier returns a schema-validated route decision. Invalid output, low confidence, missing config, or call failure falls back to deterministic classification.
5. `chat_only` continues through the original chat agent path.
6. `first_level_route` calls P2-2 acquisition. Remote and dependency gates are stored as pending confirmations. Remote download/install and dependency installation require explicit user confirmation; ambiguous replies keep the pending state and do not continue acquisition.
7. `second_level_route` returns a user-readable candidate prompt. Confirmation leads to required input extraction, missing-input prompts, parameter confirmation, and P2-3 execution.
8. `clarification_required` stores a pending clarification and reclassifies after the user replies.

## Streaming `/api/chat`

The React chat frontend sends `stream: true` by default, so streaming is a P2-6B main interaction entrypoint. The stream path now emits a `start` SSE event, runs the same pending-state and assisted-route handler as non-streaming `/api/chat`, and wraps handled P2-6B results as `requires_input`, `complete`, or `error` events. `chat_only` remains on the existing streaming agent flow.

Streaming parity is intentionally limited to the P2-6B interaction loop. It does not add P2-6C result saving, P2-7 triggers, P3 memory, Market search, vector retrieval, or recommendation behavior.

## Boundaries

P2-6B does not save execution results, adjust unsatisfactory second-level skills, create triggers, use long-term memory, search Market, or add vector retrieval. Those remain later slices.
