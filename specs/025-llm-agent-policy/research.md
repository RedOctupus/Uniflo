# Research: P2-11 LLM-Agent Dialog + Tool Argument Policy

## Decision: Use LLM-agent proposals only behind schema and safety gates

**Rationale**: P2-11 needs the LLM-agent as the main understanding path, but every mutation gate and executable argument must remain verifiable. The policy therefore treats LLM output as a proposal that must pass JSON parsing, Pydantic/schema validation, confidence thresholds, pending-state allowed-action checks, required-input checks, provider/tool contract checks, and safety-block evaluation.

**Alternatives considered**:

- Directly trust LLM tool calls: rejected because install, dependency, trigger, save, and execution gates require explicit audit and refusal.
- Keep current deterministic helpers as main path: rejected because the slice goal is to stop relying on phrase/city/provider-specific mainline rules.

## Decision: Add one policy contract with two decision families

**Rationale**: Dialog decisions and tool argument mapping share context, evidence, confidence, fallback, and safety behavior. A shared `PolicyContext` plus `DialogPolicyDecision` and `ToolArgumentPolicyDecision` prevents another set of scattered helpers while preserving distinct validation rules.

**Alternatives considered**:

- Separate services per caller: rejected because `/api/chat`, data-ingest, acquisition, auto-compose, triggers, and remote CLI placeholders would drift.
- Only extend existing natural-language routing schemas: rejected because provider/tool mapping is wider than routing.

## Decision: Deterministic rules remain as guardrails and fallback evidence

**Rationale**: Rules still serve safety, compatibility, schema enforcement, provider output failure classification, test determinism, and bounded fallback. P2-11 does not delete them; it demotes them from business-understanding main path to named guardrails with evidence.

**Alternatives considered**:

- Remove all rules: rejected because high-risk actions need reliable non-LLM enforcement.
- Hide fallback behavior: rejected because validation must show when rules blocked or substituted for LLM-agent output.

## Decision: Store policy evidence in metadata and reports, not full prompts

**Rationale**: Users do not need internal JSON in normal content, but P2-11 needs auditability. Metadata/report evidence should include policy source, model/provider, confidence, normalized inputs, field sources, schema errors, fallback reasons, safety blocks, and risk without exposing secrets or unbounded raw provider/LLM output.

**Alternatives considered**:

- Show full policy JSON to users: rejected as noisy and potentially unsafe.
- Store only final mapped args: rejected because it would not prove guardrails or explain fallback.

## Decision: Preserve P2-10 remote/dependency gates as non-negotiable allowed-action checks

**Rationale**: Remote install and dependency install mutate the local environment. P2-11 can improve intent recognition, but ambiguous replies and disallowed decisions must not advance these gates.

**Alternatives considered**:

- Let high-confidence LLM infer confirmation from broad positivity: rejected because the user explicitly forbids "non-rejection as confirmation".

## Decision: Validate provider/tool outputs separately from argument mapping

**Rationale**: Good mapped inputs do not prove execution success. Empty, wrong-location, placeholder, mock/demo, command-not-found, no-result, help/usage, and provider-error outputs must remain structured failures or clarification states.

**Alternatives considered**:

- Fold output validation into LLM summary: rejected because provider/tool failure classification must work even when LLM is down or unsafe.
