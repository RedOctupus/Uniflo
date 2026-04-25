# P2-6D Natural-Language Provider And Renderer Closeout

## Status

Implemented as the P2-6 natural-language usability and authenticity closeout.

## What Changed

P2-6D keeps the P2-6B/P2-6C main loop but removes the most visible technical seams in the chat experience:

1. Users no longer need to write `query:` for the common second-level skill path.
2. Candidate and execution confirmations are interpreted as dialog intent, not business parameters.
3. Pending-state replies are classified through a schema-validated decision object with deterministic fallback.
4. Weather fallback creation defaults to a real Open-Meteo provider instead of mock.
5. Candidate responses include source, provider, required input, expected output, and risk metadata.
6. Second-level execution results are rendered into concise user-facing summaries while raw execution evidence remains in metadata.

## Runtime Flow

1. `/api/chat` checks pending state before route classification.
2. Pending-state replies produce `DialogIntentDecision`.
3. Candidate confirmation and input completion produce `ParameterExtractionDecision`.
4. Parameter confirmation requires explicit `confirm_execution`.
5. Execution calls the existing P2-3 second-level path.
6. The orchestration renderer produces `RenderedExecutionResult`.
7. Post-execution review uses intent decisions for save, end, and adjustment.

## Provider And Mock Policy

Weather forecast fallback now derives `adapter_name=open_meteo` unless mock fallback is explicitly allowed. If Open-Meteo or the real provider path fails, the system returns structured failure and does not silently claim mock success.

Mock/demo candidates are labeled in candidate presentation metadata and receive a score penalty unless the user explicitly asks for mock/demo behavior.

## Renderer Boundary

This slice implements an orchestration-level renderer. It is intentionally not the formal first-level renderer skill described in the follow-up. The follow-up remains valid for making rendering visible as a normal auditable skill invocation.

## Validation Boundary

Automated validation covers natural-language query extraction, dialog intent fallback, provider policy, candidate presentation, renderer output, P2-6B/P2-6C regressions, and personal-space save/adjustment continuity. Real `/api/chat` validation must use real LLM/network/provider when available; blocker details must be recorded instead of substituting mock success.
