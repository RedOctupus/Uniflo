# Research: P2-6C Post-Execution Save Adjustment Loop

## Decision: Store P2-6C state in existing chat session metadata

**Rationale**: P2-6B already uses `pending_interaction` metadata for candidate, input, parameter, remote/dependency, and clarification states. P2-6C is a direct continuation of the same chat session flow and needs the same lookup behavior before new classification.

**Alternatives considered**: A new persistence table would add migration and ownership complexity without new retention requirements.

## Decision: Save through `modules.personal_space.public_api`

**Rationale**: P2-4 owns personal-space assets and already validates that referenced second-level definitions exist and are active/reusable. P2-6C should be an orchestration layer, not a duplicate asset system.

**Alternatives considered**: Writing directly to personal-space storage was rejected because it bypasses existing validation and public contracts.

## Decision: Use P2-5 auto-composition for adjustment candidates

**Rationale**: The repository has P2-5 generation and validation but no formal second-level revision/version mechanism. Generating a new candidate with original context and user adjustment note satisfies minimum adjustment without overwriting the original skill.

**Alternatives considered**: Updating the original second-level definition was rejected because no formal versioning/update policy is currently present.

## Decision: Keep streaming parity through shared handler result conversion

**Rationale**: P2-6B streaming already calls `_handle_p2_6b_interaction()` before legacy agent streaming and converts its result through `_chat_result_to_sse()`. Returning `waiting_input`, `success`, or `failed` result dictionaries from the same handler keeps non-streaming and streaming behavior aligned.

**Alternatives considered**: A separate streaming-only P2-6C handler was rejected because it would duplicate state transitions and increase regression risk.

## Decision: Use bounded phrase intent helpers for P2-6C decisions

**Rationale**: P2-6B currently uses bounded confirmation/rejection parsing. P2-6C can add save/end/adjust phrase helpers as a minimal slice while leaving broader dialog-intent classification to future follow-up.

**Alternatives considered**: Adding an LLM dialog-intent classifier was rejected as broader than P2-6C and already identified as follow-up risk from P2-6B.
