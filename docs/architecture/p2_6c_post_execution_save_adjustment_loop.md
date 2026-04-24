# P2-6C Post-Execution Save Adjustment Loop

P2-6C extends the P2-6B natural-language execution loop after second-level skill execution completes.

## Ownership

- `modules.orchestration.api` owns post-execution pending state, user save/end/adjust intent handling, and re-entry into the P2-6B confirmation loop.
- `modules.personal_space` remains the only owner of personal second-level skill assets and validation.
- `modules.skill_lifecycle` remains the owner of P2-5 auto-composition and P2-3 second-level execution.
- `shared.schemas.natural_language_routing` owns the pending-state type contract.

## Runtime Flow

1. `/api/chat` routes and executes second-level candidates through the existing P2-6B flow.
2. After `execute_second_level_skill` returns success or structured failure, chat state moves to `post_execution_review` instead of clearing pending state.
3. The response summarizes the result and asks the user to save, adjust, or end.
4. Explicit save intent calls `save_second_level_skill_asset` and clears pending state only on successful save.
5. Explicit no-save/end intent clears pending state and creates no asset.
6. Adjustment intent calls P2-5 auto-composition with original need, candidate context, confirmed inputs, execution summary, and the user adjustment note.
7. A generated adjustment candidate is stored as `candidate_confirmation` and then uses the existing P2-6B input, parameter confirmation, and execution flow.

## Streaming `/api/chat`

The streaming endpoint uses the same P2-6B/P2-6C handler before legacy agent streaming. Post-execution review is emitted as `requires_input`; successful save or end emits `complete`; save or adjustment failures emit `error`.

## Boundaries

P2-6C does not add triggers, long-term memory, recommendation, learning, identity, Market, remote second-level retrieval, vector search, or complex version management. It does not save run results as skills and does not save without explicit user confirmation.
