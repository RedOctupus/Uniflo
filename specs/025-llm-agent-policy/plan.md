# Implementation Plan: P2-11 Closeout Final Blocker - Contract-Driven Runtime

**Branch**: `025-llm-agent-policy` | **Date**: 2026-04-26 | **Spec**: [spec.md](./spec.md)
**Input**: Final closeout bugfix for `/specs/025-llm-agent-policy/spec.md`

## Summary

This P2-11 closeout continuation fixes the real-mainline blockers found after the earlier placeholder closeout: schema-driven contract mapping for arbitrary Skill inputs, contract-declared provider execution and output verification, capability-coverage route correction, pending continuation input hygiene, generic timeout/recovery handling, and user-facing failure responses. Remote command placeholder mapping remains covered, but the final acceptance target is the whole natural-language `/api/chat` path.

Already completed P2-11 work remains unchanged: `/api/chat` has no weather shortcut; `skills/default/open-meteo-weather` and `skills/default/meituan-travel` run through unified first-level acquisition/execution; route boundary correction is in place; missing-capability auto-compose failures return recoverable pending.

## Technical Context

**Language/Version**: Python 3.12+, Markdown
**Primary Dependencies**: FastAPI, Pydantic, pytest, existing LLM runtime, Skill lifecycle/acquisition/usability, SkillsMP/SkillHub remote sources, Skill execution engine, command execution, data-ingest
**Storage**: Existing local Skill registry roots (`skills/default`, `skills/user`), `skills/second_level`, ignored runtime logs/artifacts
**Testing**: pytest skill-library/service/data-ingest/startup regressions, `git diff --check`, real validation with `.env`, real LLM, real SkillsMP, and real network
**Target Platform**: Local OpenUniflo backend/runtime environment
**Project Type**: Layered Python backend service
**Performance Goals**: Keep policy, resolver, and provider calls bounded by contract timeout; provider timeouts become recoverable pending state instead of unbounded waits
**Constraints**: No new `026-*` spec, no P2-12/P2-13/P3/P4 scope, no city/provider/Skill-id/URL/prompt/test-scenario/business-field hardcoding, no default/local conversion for remote candidates, no manual `verification_inputs` in real validation, no skipped execution verification, no mock/demo success
**Scale/Scope**: P2-11 closeout blocker repair across existing routing, policy, resolver, runtime, failure rendering, docs/tests/real validation/cleanup only

## Constitution Check

- **Product positioning**: Pass. The work preserves Uniflo's natural-language remote Skill orchestration and evidence-driven execution.
- **Reference boundary**: Pass. SkillsMP remains an external source; no remote candidate is copied or disguised as local/default.
- **Spec readiness**: Pass. Existing P2-11 spec covers LLM-agent policy mapping, command placeholders, schema validation, provider honesty, and real validation.
- **Governance-sensitive scope**: Pass. Remote installation and execution verification remain evidence-gated and safe-failing.
- **Incremental delivery**: Pass. This is a narrow continuation on `025` only.
- **Validation**: Pass. Automated and real validation commands are explicitly listed.

## Project Structure

```text
modules/orchestration/skill_runtime/
└── llm_agent_policy.py

modules/skill_lifecycle/skill_registry/
├── acquisition_service.py
└── usability.py

tests/
├── service/
└── skill_library/
```

**Structure Decision**: Keep the final fix inside the existing P2-11 policy and remote usability verification boundaries. Do not add a default/local Skill or alter route behavior to force validation success.

## Complexity Tracking

No constitution violations are introduced.

## Phase 0: Research

Existing inspection confirmed:

- `LLMAgentPolicyService._ask_llm()` currently includes a San Diego-specific command placeholder example, weakening proof that real validation is generic.
- Remote usability verification already calls `PolicyTask.COMMAND_PLACEHOLDERS` before substitution and records placeholder evidence, but real validation must show `placeholder_policy_evidence.policy_source=llm_agent`, not fallback.
- Policy payload sanitization already normalizes non-list `field_sources`, `missing_inputs`, `schema_errors`, and `safety_blocks`; final work should make command-placeholder prompt/schema behavior stable enough that valid LLM output survives as LLM evidence.
- `SkillUsabilityVerifier` already blocks unresolved placeholders, whole-query location mapping, command-not-found, semantic mismatch, and mock/demo outputs; these remain guardrails.

Closeout blocker decisions:

- Replace concrete San Diego prompt example with an abstract command-placeholder JSON contract.
- Require command-placeholder policy output to include `normalized_inputs`, list-shaped `field_sources`, `missing_inputs`, `schema_errors`, `safety_blocks`, `confidence`, `reason`, `fallback_reason`, `source`, and `model_provider`.
- Preserve compatibility for legacy `args` payloads while retaining honest source evidence.
- Strengthen tests with non-San Diego locations and multiple placeholder syntaxes.
- Real validation must use remote-only acquisition, real LLM, real SkillsMP/network, no manual `verification_inputs`, and at least one non-San Diego location.
- Add schema-driven contract helpers for arbitrary field names, nested object paths, arrays, enums, required groups, oneOf/anyOf alternatives, provider mappings, and provider output coverage checks.
- Add a generic resolver contract whose source/target fields are contract-declared; provider config consumes resolved values only when the Skill contract requests them.
- Add contract-declared provider execution mapping so HTTP-style providers can declare request/response mapping without mainline code branching on a concrete provider.
- Route complex requests by required capability coverage; one first-level Skill is sufficient only when its declared capability covers all required areas.
- Treat dialog intent as control metadata before input merge; pure confirmation/control replies do not overwrite `query`.
- Add `execution_recovery_choice` pending for recoverable timeout/provider/capability/dependency/resolver failures.
- Render structured failure evidence into readable reasons, impact, recovery options, and next step.

## Phase 1: Design & Contracts

- LLM-agent command placeholder prompt:
  - Instruct the model to inspect original user text, normalized need, remote candidate identity, parsed Skill markdown, manifest schema, selected command template, detected placeholders, allowed fields, and known inputs.
  - Define location-like placeholders as short city/location/destination values only.
  - Define query-like placeholders as concise search queries without control wording.
  - Put dates/times in `date` or `date_range`, not in `location` or `city`.
  - Return `missing_inputs` or `safety_blocks` when the mapping is unclear.
  - Avoid concrete validation locations or repository-specific examples.

- Policy parser/schema:
  - Accept valid LLM-agent payloads as `source=llm_agent`.
  - Convert legacy `args` to `normalized_inputs` without overwriting explicit source/model evidence.
  - Treat invalid JSON, schema mismatch, low confidence, blocked decisions, and LLM unavailability as fallback/guardrail evidence, not LLM success.

- Remote command mapping:
  - Keep mapping immediately before command substitution and verification.
  - Use mapping to replace `LOCATION`, `City, State`, `<location>`, `[city]`, `{{location}}`, and `{{query}}`.
  - Record `selected_command_template`, `detected_placeholders`, `placeholder_mapping`, `placeholder_policy_evidence`, `placeholder_failure_reason`, and final `selected_command`.
  - Block whole-query substitution for location-like placeholders and unresolved placeholders.
  - Continue dependency, command-not-found, semantic mismatch, and mock/demo checks after substitution.

- Schema and provider config mapping:
  - Skill/tool/provider contracts declare accepted fields, nested provider config, required alternatives, value mappings, and output verification paths.
  - Runtime derives allowed fields and required groups from the active contract instead of fixed business-field lists.
  - Runtime applies contract mappings from normalized inputs into provider config and blocks execution when required groups remain unsatisfied.

- Resolver and provider execution mapping:
  - Skill/tool/provider contracts may declare resolvers with resolver type, source fields, target fields, and minimum confidence.
  - Runtime calls resolvers before provider execution, stores resolver evidence, and passes resolved provider config only when schema-valid.
  - HTTP-style providers may declare method, URL, request params/body/headers, response record extraction, field mapping, and output verification in the provider contract.
  - Resolver ambiguity or missing required resolved fields returns recoverable pending rather than terminal provider failure.

- Failure/recovery policy:
  - Execution timeout policy is generic and can come from Skill/provider contract or conservative defaults.
  - Recoverable failure evidence creates `execution_recovery_choice` with wait/retry/switch/remote-search/degrade/cancel options.
  - User-facing failure content is generated from structured evidence and must not expose raw internal JSON as the only answer.

### Re-check Constitution After Design

Pass. The final continuation remains inside P2-11 policy/evidence/remote verification boundaries and does not add P2-12 dataflow, P2-13 renderer Skill, Market/governance, memory, recommendation, learning, identity, or permissions.

## Implementation Strategy

1. Update Spec Kit artifacts for this final blocker.
2. Add/adjust automated tests for non-San Diego remote placeholder mapping without manual `verification_inputs`.
3. Add tests for multiple placeholder syntaxes and whole-query/low-confidence/schema failure blocking.
4. Remove the San Diego-specific command-placeholder prompt example and strengthen schema instructions.
5. Tighten parser/evidence compatibility so valid LLM command-placeholder payloads remain `llm_agent`.
6. Run required automated validation.
7. Run real remote-only SkillsMP validation with real `.env`, real LLM, real network, at least two locations, and no manual `verification_inputs`.
8. Run required real regressions for weather, local-life route boundary, missing-capability pending, chat-only, and trigger clarification.
9. Clean validation artifacts and commit through `speckit-git-commit`.
10. Add contract-driven resolver/provider config mapping, capability-coverage route guard, continuation hygiene, timeout recovery pending, readable failure policy, full A-F real validation, cleanup, and commit using `speckit-git-commit`.

## Validation Plan

Automated:

```bash
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py -q
.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py tests/skill_library/test_natural_language_routing.py -q
.venv/bin/pytest tests/service/test_data_ingest_fetch_tool.py tests/service/test_skill_runtime_input_normalization.py -q
.venv/bin/pytest tests/data_ingest/test_service.py -q
.venv/bin/pytest tests/service/test_api_startup_import.py -q
git diff --check
```

Real validation:

1. Confirm `skills/user` and `skills/second_level` contain no temporary validation Skills.
2. Run remote-only first-level acquisition with real `.env`, real LLM, real SkillsMP/network, `allow_local_search=false`, `allow_remote_search=true`, `allow_create_fallback=false`, and no manual `verification_inputs`.
3. Validate at least two natural-language locations and at least one non-San Diego location such as Tokyo, Paris, London, Singapore, or Sydney.
4. Record every attempted real remote command candidate's `source_ref`, command template, detected placeholders, mapping, policy source, final command, execution status, and failure/success evidence.
5. Accept external dependency/candidate failures only if non-San Diego mapping has `placeholder_policy_evidence.policy_source=llm_agent`, correct short location mapping, no whole-query location, no unresolved placeholder, empty `placeholder_failure_reason`, and execution verification was not skipped.
6. Regress weather first-level, Beijing local-life route boundary, missing-capability recoverable pending, chat-only, and trigger clarification.
7. Regress Tianjin weather, complex Tianjin travel candidate/parameter/execution/save/trigger, non-tourism complex fallback, and remote SkillsMP dependency/verification honesty through `/api/chat`.
8. Clean validation-created Skills, second-level Skills, personal assets, triggers, and runtime artifacts before commit.
