# Implementation Plan: P2-11 Closeout Continuation - Remote Placeholder Mapping + Route Boundary + Real Recovery Validation

**Branch**: `025-llm-agent-policy` | **Date**: 2026-04-26 | **Spec**: [spec.md](./spec.md)
**Input**: Continuation closeout bugfix for `/specs/025-llm-agent-policy/spec.md`

## Summary

This continuation fixes three remaining P2-11 closeout issues without creating a new slice. Remote SkillsMP command Skills must receive LLM-agent placeholder mapping before execution verification. Natural-language routing must avoid upgrading one-shot first-level retrieval tasks into second-level auto-compose when one first-level capability is sufficient. Real validation must prove missing first-level capability failures become recoverable `auto_compose_capability_choice` pending, not terminal failure.

## Technical Context

**Language/Version**: Python 3.12+, Markdown
**Primary Dependencies**: FastAPI, Pydantic, pytest, existing LLM runtime, chat service, Skill lifecycle, Skill registry, SkillsMP/SkillHub sources, Skill execution engine, command execution, data-ingest, task-trigger, personal-space
**Storage**: Existing local Skill registry roots (`skills/default`, `skills/user`), `skills/second_level`, chat session metadata, personal-space/task-trigger SQLite stores, ignored runtime logs/artifacts
**Testing**: pytest service, skill-library, data-ingest, task-trigger, personal-space, startup regressions, `git diff --check`, real validation with `.env`, real LLM, real SkillsMP, and real network
**Target Platform**: Local OpenUniflo backend/runtime environment
**Project Type**: Layered Python backend service with existing frontend untouched
**Performance Goals**: Preserve existing route/acquisition timeouts; add at most one policy mapping call before remote command verification and one bounded first-level sufficiency correction check during routing
**Constraints**: No new `026-*` spec, no P2-12 dataflow linkage, no P2-13 renderer Skill, no P3/P4 scope, no prompt/city/provider/remote-skill-id hardcoding, no remote candidate disguised as local/default Skill, no mock/demo success, no skipped execution verification
**Scale/Scope**: Three closeout issues plus docs/tests/real validation/cleanup only

## Constitution Check

- **Product positioning**: Pass. The work preserves Uniflo's natural-language Skill orchestration and real provider/remote Skill execution semantics.
- **Reference boundary**: Pass. SkillsMP remains an external source; no external project behavior is copied as blueprint.
- **Spec readiness**: Pass. Existing P2-11 spec covers policy mapping, command placeholders, route evidence, provider honesty, and real validation.
- **Governance-sensitive scope**: Pass. Remote install, execution verification, route correction, and recoverable pending all remain evidence-gated.
- **Incremental delivery**: Pass. This is a narrow closeout continuation on `025` only.
- **Validation**: Pass. Automated and real validation commands are explicitly listed.

## Project Structure

```text
modules/orchestration/skill_runtime/
├── llm_agent_policy.py
└── engine.py

modules/skill_lifecycle/skill_registry/
├── acquisition_service.py
├── natural_language_routing_service.py
└── usability.py

modules/orchestration/api/
└── chat_service.py

tests/
├── service/
└── skill_library/
```

**Structure Decision**: Keep generic policy and route changes in the existing P2-11 policy/acquisition/routing boundaries. Do not add a new default Skill or local fixture to force real validation success.

## Complexity Tracking

No constitution violations are introduced.

## Phase 0: Research

Existing inspection confirmed:

- Remote command verification currently selects a command, then substitutes existing `verification_inputs`; common placeholder fallback can still use whole `query` for `LOCATION` when no structured location is present.
- `SkillAcquisitionService._verification_inputs_from_acquisition()` maps general acquisition inputs, but remote command verification lacks selected-command and parsed-README context.
- `SkillUsabilityVerifier._verify_execution()` already blocks unresolved placeholders, command-not-found, semantic mismatch, and mock/demo outputs after substitution.
- Natural-language routing can accept an LLM `second_level_route` decision before proving a first-level capability can satisfy one-shot retrieval.
- Auto-compose failure preservation exists for failed fallback results, but real validation still needs a missing-capability scenario.

Closeout continuation decisions:

- Add command-placeholder mapping as a policy task immediately before remote command substitution and verification.
- Detect placeholders from the selected command and parsed Skill markdown, then require mapped values only for detected placeholder concepts.
- Treat whole-sentence location/query substitutions as unsafe for location-like placeholders when a more specific field cannot be mapped.
- Add a generic first-level sufficiency correction after LLM classification and before second-level candidate/auto-compose search.
- Use real validation prompts to prove remote-only mapping, first-level route correction, and recoverable missing-capability pending.

## Phase 1: Design & Contracts

- Remote placeholder mapping:
  - Extend `SkillUsabilityVerifier` with command placeholder detection and policy mapping before `substitute_inputs()`.
  - Policy context includes original query, normalized need, candidate/source evidence, manifest fields, parsed `SKILL.md` summary, selected command template, detected placeholders, allowed fields, and existing known inputs.
  - Policy output updates verification inputs with structured fields such as `location`, `city`, `date_range`, and `query`.
  - Verification evidence records `selected_command_template`, `selected_command`, `detected_placeholders`, `placeholder_mapping`, `placeholder_policy_evidence`, and `placeholder_failure_reason`.
  - Low confidence, schema mismatch, missing required placeholder input, unresolved placeholders, or whole-query location substitution blocks verification.

- Route boundary correction:
  - Strengthen the classifier prompt to state that one-shot retrieval with multiple filters remains first-level when one first-level capability is sufficient.
  - Add a first-level sufficiency gate using capability context summaries and semantic constraint matching, independent of fixed Skill ids or prompts.
  - If LLM chooses `second_level_route` but sufficiency gate says one first-level capability covers the request and no reuse/workflow/schedule/save/multi-step-composition signal exists, return `first_level_route` with correction evidence.
  - Metadata/explanation records `route_correction_reason`, `first_level_sufficient=true`, candidate identifier/source, and classifier source.

- Recoverable pending validation:
  - Preserve existing `fallback_result` route-to-chat recovery.
  - Ensure partial or missing acquisition failure payload still produces required/covered/missing areas and continuation choices.
  - Real validation tries non-tourism complex missing-capability requests until `auto_compose_capability_choice` is observed, then verifies a continuation choice keeps state.

### Re-check Constitution After Design

Pass. The continuation remains inside P2-11 policy, evidence, routing, and validation boundaries; it does not add P2-12 dataflow, P2-13 renderer Skill, Market/governance, memory, recommendation, learning, identity, or permissions.

## Implementation Strategy

1. Update Spec Kit artifacts for this continuation.
2. Add tests for command placeholder policy mapping and failure blocking without manual `verification_inputs`.
3. Add tests for generic first-level sufficiency correction and Beijing local-life routing.
4. Add or strengthen tests for recoverable missing-capability pending metadata.
5. Implement remote command placeholder policy mapping in usability verification.
6. Implement generic route sufficiency correction in natural-language routing.
7. Run required automated validation.
8. Run real `.env` validation for remote SkillsMP mapping, route boundary, missing-capability pending continuation, and regressions.
9. Clean validation artifacts and commit through `speckit-git-commit`.

## Validation Plan

Automated:

```bash
.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q
.venv/bin/pytest tests/service/test_data_ingest_fetch_tool.py tests/service/test_skill_runtime_input_normalization.py -q
.venv/bin/pytest tests/data_ingest/test_service.py -q
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py -q
.venv/bin/pytest tests/skill_library/test_auto_composition.py -q
.venv/bin/pytest tests/skill_library/test_natural_language_routing.py tests/skill_library/test_second_level_skill.py -q
.venv/bin/pytest tests/task_triggers tests/service/test_task_trigger_api.py tests/personal_space -q
.venv/bin/pytest tests/service/test_api_startup_import.py -q
git diff --check
```

Real validation:

1. Confirm `skills/user` and `skills/second_level` contain no temporary validation Skills.
2. Start `/api/chat` or call public APIs with real `.env`, real LLM, real SkillsMP, and real network.
3. Validate remote-only SkillsMP acquisition with local search and create fallback disabled, no manual `verification_inputs`, and record every candidate's source, command before/after mapping, mapping evidence, status, and failure/success.
4. Validate `帮我找北京故宫附近适合带孩子吃饭和玩的地方` returns `status=success`, `route_type=first_level_route`, acquisition `local_hit`, Skill `skills/default/meituan-travel`, no candidate confirmation, and no generated second-level Skill.
5. Validate a real missing-capability complex request returns `waiting_input` with `pending_state=auto_compose_capability_choice`, required/covered/missing areas, missing acquisition evidence, and continuation choices; then send a continuation choice and verify pending state continues.
6. Regress weather first-level through `skills/default/open-meteo-weather`, trigger clarification, and chat-only.
7. Clean validation-created Skills, second-level Skills, personal assets, triggers, and runtime artifacts before commit.
