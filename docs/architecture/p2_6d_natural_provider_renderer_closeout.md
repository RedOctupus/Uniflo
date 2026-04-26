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

## Remaining Risks And Deferral Decision

The following risks remain after `P2-6D`, but they do not block entry into
`P2-7` because `P2-7` can trigger already saved local/personal-space
second-level skills through the existing execution path.

### Orchestration Renderer Is Not A Formal First-level Skill

Current impact:

- Users already receive readable execution results in `/api/chat`.
- The renderer is still an orchestration-layer helper, not a first-level skill.
- Renderer execution is therefore not audited, reused, published, or listed in
  `used_skills` / audit relations as a normal skill invocation.

Deferral decision:

- Do not implement the formal renderer skill in `P2-6D` closeout.
- Keep the dedicated follow-up in
  `followups/second_level_skill_result_renderer_followup.md`.
- Implement the formal first-level renderer skill in a separate slice,
  recommended during P2 closeout or before P3 memory/dialog enhancement.
- This does not block `P2-7`: trigger execution can call saved second-level
  skills and reuse the current orchestration renderer for user-facing output.

### Dialog Intent Is Not A Complete LLM Dialog Policy

Current impact:

- `P2-6D` has schema-backed `DialogIntentDecision` output and deterministic
  fallback.
- High-risk actions such as execution, save, remote install, and dependency
  install still require explicit state-appropriate intent.
- Complex natural-language replies, multi-intent replies, questions, and
  nuanced modification requests can still exceed the current policy.

Deferral decision:

- Do not implement a complete LLM dialog policy in `P2-6D` closeout.
- Track the full policy as a follow-up. Clear production misclassifications can
  still be handled as focused `P2-6D` bugfixes.
- Implement the broader policy in a later slice, recommended around P3
  memory/dialog enhancement.
- This does not block `P2-7`: trigger creation and trigger control can keep
  explicit confirmation gates and safe defaults.

### Open-Meteo Provider Is Local Factory, Not Market-governed

Current impact:

- The weather skill used for real validation is local-factory-created and uses
  the real Open-Meteo provider.
- It satisfies the P2 main-loop real-provider validation and is not mock data.
- It does not yet have Market publication, remote installation governance,
  identity, permissions, or version governance.

Deferral decision:

- Do not solve Market/identity/provider governance in `P2-6D` closeout.
- Keep this under the remote provider governance follow-up and the P4
  identity/Market/governance track.
- This does not block `P2-7`: trigger execution only needs local or
  personal-space saved second-level skills, not Market distribution.
