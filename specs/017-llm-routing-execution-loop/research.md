# Research: P2-6B LLM-Assisted Routing And Execution Loop

## Decision: Use an injectable LLM-assisted classifier with deterministic fallback

**Rationale**: P2-6A already has deterministic route behavior. P2-6B needs improved intent understanding but `/api/chat` must remain available without LLM credentials or network.

**Alternatives considered**: Replacing deterministic classification entirely was rejected because it would make local and test environments fragile.

## Decision: Use bounded metadata retrieval, not vector search

**Rationale**: Requirements explicitly exclude vector databases. Existing manifests, second-level definitions, and personal-space assets already contain enough metadata for bounded summaries and token scoring.

**Alternatives considered**: Adding embeddings or a persistent index was rejected as out of scope.

## Decision: Store pending state in chat session metadata

**Rationale**: Existing chat session records already carry metadata and are keyed by session. This is enough for candidate confirmation, input completion, parameter confirmation, remote/dependency confirmation, and clarification.

**Alternatives considered**: A new state table was rejected unless metadata helpers prove insufficient.

## Decision: Use existing P2 public APIs for execution and acquisition

**Rationale**: P2-2 and P2-3 already own first-level acquisition/usability and second-level execution. P2-6B should orchestrate user interaction, not duplicate skill execution.

**Alternatives considered**: Adding a new first-level executor was rejected because it would bypass existing usability verification.

## Decision: Real validation distinguishes success, fallback, and blockers

**Rationale**: The feature explicitly requires real LLM and network attempts without mock success. Validation evidence must record whether the classifier used real LLM, deterministic fallback, or failed due to credentials/network/proxy.

**Alternatives considered**: Service-level mocks are acceptable for automated tests but not final real acceptance.
