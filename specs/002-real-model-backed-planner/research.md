# Research: Real Model Backed Planner

## Decision: Keep Model Integration Inside Planner Service

**Rationale**: `PlannerService` already owns normalization-to-plan behavior. Putting prompt construction, LLM invocation, parsing, validation, and fallback in planner-owned code keeps route handlers thin and keeps `RunEngine` focused on run lifecycle, persistence, events, and plan-action semantics.

**Alternatives considered**:

- Put prompt assembly in `POST /api/runs`: rejected because it couples API shape to model internals and makes CLI/service reuse harder.
- Put prompt assembly in `RunEngine`: rejected because the run engine should not own provider config, prompt formats, raw model output, or parsing rules.
- Reuse legacy `modules/orchestration/planning/planning.py`: rejected for this slice because the target is a minimal P1 integration, not a broader planner orchestration refactor.

## Decision: Reuse `modules/orchestration/runtime/llm_impl.py`

**Rationale**: The feature spec requires one model-call entrypoint. The existing `LLM` class already centralizes provider configuration, OpenAI-compatible clients, token counting, retries, and ask/stream behavior. A planner-owned adapter should call `LLM(...).ask(..., stream=False)` rather than creating a second model client.

**Alternatives considered**:

- Create a new provider client in planner code: rejected because it duplicates configuration and error behavior.
- Call provider SDKs directly from tests/routes: rejected because it weakens fallback and local no-key testability.

## Decision: Use Strict JSON Candidate Parsing Before Pydantic Validation

**Rationale**: Model output is untrusted. The safest minimal path is to require a compact JSON object containing only summary, steps, and risks, then generate backend-owned identifiers and lifecycle fields. Pydantic validation enforces the existing `Plan` / `PlanStep` contract after parsing.

**Alternatives considered**:

- Accept free-form markdown and heuristically split steps: rejected because it is brittle and not contract-first.
- Ask the model to return full backend `Plan` JSON including ids/status/timestamps: rejected because backend-owned lifecycle fields should not come from the model.
- Store raw model output for debugging: rejected because it risks leaking prompts, credentials, local paths, or hidden reasoning.

## Decision: Preserve Rule Fallback as First-Class Behavior

**Rationale**: Local development and automated tests must run without model credentials. The existing `build_minimum_plan` is already deterministic and contract-valid, so every model failure should return that fallback path.

**Alternatives considered**:

- Fail run creation when model planning fails: rejected because it breaks `001` reliability and makes model configuration a hard dependency.
- Return partial model output with warnings: rejected because partial model output may be unsafe or contract-invalid.

## Decision: Source Marker Is Safe Metadata Only

**Rationale**: Users and future frontend code need to distinguish model-backed plans from fallback plans, but they do not need prompts, provider names, keys, stack traces, or raw responses. Use `llm` / `rule_fallback` and bounded fallback categories only.

**Alternatives considered**:

- Expose full prompt or provider response for debugging: rejected because it violates privacy and safety requirements.
- Omit source completely: rejected because the spec requires traceable planner mode.

## Decision: Replan Reuses Same Planner Entry Point

**Rationale**: `001` already uses the same minimal planner for create and replan. Keeping one planner entrypoint avoids divergent plan quality and divergent fallback behavior.

**Alternatives considered**:

- Keep replan rule-only: rejected because it creates inconsistent user experience.
- Build a separate replan prompt pipeline: rejected because it increases scope and risk for no current need.

