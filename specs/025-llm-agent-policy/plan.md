# Implementation Plan: P2-11 LLM-Agent Dialog + Tool Argument Policy

**Branch**: `025-llm-agent-policy` | **Date**: 2026-04-26 | **Spec**: [spec.md](./spec.md)  
**Input**: Feature specification from `/specs/025-llm-agent-policy/spec.md`

## Summary

P2-11 consolidates dialog intent, parameter extraction, tool argument generation, Skill input mapping, provider config mapping, and remote command placeholder mapping into one auditable LLM-agent policy. The policy is the main understanding path; deterministic code remains as schema validation, allowed-action gating, provider/tool failure detection, compatibility fallback, and test control.

## Technical Context

**Language/Version**: Python 3.12+, Markdown  
**Primary Dependencies**: FastAPI, Pydantic, pytest, existing LLM runtime, chat service, skill lifecycle, data-ingest, task-trigger, personal-space, and remote Skill acquisition services  
**Storage**: Existing chat session metadata, local Skill registry files, personal-space SQLite store, task-trigger SQLite store, execution artifacts, and validation report files  
**Testing**: pytest service, skill-library, data-ingest, task-trigger, personal-space, startup regressions, `git diff --check`, real API/LLM/provider validation  
**Target Platform**: Local OpenUniflo backend/runtime environment  
**Project Type**: Layered Python backend service with React/Vite frontend present but not materially changed  
**Performance Goals**: Keep policy calls bounded by timeout and schema size; deterministic guardrails must preserve safe behavior when LLM is unavailable  
**Constraints**: No P2-12 dataflow, P2-13 renderer Skill, P3 memory/recommendation/learning, P4 identity/Market, full provider rewrite, or hardcoded validation phrases/cities/providers  
**Scale/Scope**: Cross-module P2 mainline policy consolidation across chat, Skill lifecycle, data ingest, task triggers, remote command verification, shared schemas, docs, tests, and real validation

## Constitution Check

- **Product positioning**: Pass. The feature directly improves Uniflo's intent-to-usable-result path through natural language, Skills, data access, traceability, and governance.
- **Reference boundary**: Pass. Spec Kit is workflow governance only; JSON-schema tool calling is adapted as an untrusted proposal/validation model.
- **Spec readiness**: Pass. The spec defines scope, non-goals, prioritized stories, workflow, failure behavior, governance, and measurable acceptance.
- **Governance-sensitive scope**: Pass. The feature changes cross-module Skill orchestration, provider/tool arguments, mutation gates, provenance, and audit evidence. The quality checklist is complete.
- **Incremental delivery**: Pass. Work splits into policy contracts, policy service, caller migration, guardrails, tests, docs, and validation.
- **Validation**: Pass. Automated and real validation cover every user story and high-risk fallback.

## Project Structure

### Documentation (this feature)

```text
specs/025-llm-agent-policy/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── llm-agent-policy.md
├── checklists/
│   └── requirements.md
└── tasks.md
```

### Source Code (repository root)

```text
shared/schemas/
├── natural_language_routing.py
└── llm_agent_policy.py

modules/
├── orchestration/
│   ├── api/chat_service.py
│   └── skill_runtime/input_normalization.py
├── skill_lifecycle/skill_registry/
│   ├── acquisition_service.py
│   ├── auto_composition_service.py
│   └── usability.py
├── data_ingest/
│   ├── core/
│   └── adapters/
└── task_triggers/service.py

tests/
├── service/
├── skill_library/
├── data_ingest/
├── task_triggers/
└── personal_space/
```

**Structure Decision**: Add shared policy schemas and a narrow orchestration/skill-runtime policy service, then migrate existing chat, tool, acquisition, data-ingest, trigger, and remote command callers to it. Keep domain execution ownership in existing modules.

## Complexity Tracking

No constitution violations are introduced.

## Phase 0: Research

See [research.md](./research.md).

Key decisions:

- Treat LLM-agent output as an untrusted structured proposal.
- Use one policy context/result contract for dialog and argument mapping.
- Keep deterministic rules as named guardrails and fallback evidence, not as business-understanding main path.
- Store policy evidence in metadata and validation reports while keeping user-facing responses concise.
- Preserve P2-10 remote/dependency semantics and provider/tool honesty.

## Phase 1: Design & Contracts

See [data-model.md](./data-model.md), [contracts/llm-agent-policy.md](./contracts/llm-agent-policy.md), and [quickstart.md](./quickstart.md).

Design outputs:

- Dialog policy and tool argument policy schemas.
- Policy context, evidence, field-source, schema-error, and safety-block entities.
- Caller contracts for `/api/chat`, `data_ingest_fetch`, acquisition verification, auto-compose, triggers, and remote command placeholders.
- Automated and real validation scenarios.

### Re-check Constitution After Design

Pass. The design remains within P2-11, keeps mutation gates explicit, preserves provenance and fallback evidence, and excludes P2-12/P2-13/P3/P4 scope.

## Implementation Strategy

### Increment 1: Shared Contracts And Policy Service

- Add policy schemas for dialog decisions, argument mapping, field sources, schema errors, safety blocks, and evidence.
- Add a policy service that calls the real LLM when configured and validates output before returning decisions.
- Add deterministic fake policy hooks only for tests.

### Increment 2: Chat Dialog And Parameter Migration

- Route pending-state replies through the policy and allowed-action guardrails.
- Replace scattered main-path phrase helpers and parameter extraction calls with policy decisions.
- Keep ambiguous replies non-advancing.

### Increment 3: Tool, Provider, Trigger, And Remote Command Mapping

- Route `data_ingest_fetch`, acquisition verification inputs, auto-compose validation inputs, trigger inherited/default inputs, and remote CLI placeholder mapping through the policy.
- Preserve provider/tool contract checks and structured failures for unsafe output.

### Increment 4: Evidence, Tests, Docs, And Validation

- Surface policy evidence in response metadata and validation reports.
- Update feature requirement status and follow-up documents.
- Run automated suites and real `.env` API/LLM/provider validation, then clean generated artifacts.

## Validation Plan

Automated:

```bash
.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q
.venv/bin/pytest tests/service/test_data_ingest_fetch_tool.py -q
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py tests/skill_library/test_auto_composition.py tests/skill_library/test_natural_language_routing.py tests/skill_library/test_second_level_skill.py -q
.venv/bin/pytest tests/task_triggers tests/service/test_task_trigger_api.py tests/personal_space -q
.venv/bin/pytest tests/service/test_api_startup_import.py tests/data_ingest/test_service.py -q
git diff --check
```

Real validation:

1. Load `.env` and start `/api/chat` with real LLM/provider settings.
2. Validate chat-only, first-level weather/local-life, second-level/P2-5 fallback, candidate confirmation, input completion, parameter confirmation, execution, save/adjust, and trigger create/control intent using natural language.
3. Validate one LLM-agent mapping case that is not a provider-specific hardcoded city/provider path.
4. Validate remote/dependency confirmation semantics if triggered.
5. Record policy source, model/provider, confidence, normalized inputs, field sources, schema errors, fallback reason, safety blocks, provider/source evidence, and cleanup.
6. Remove validation-created user Skills, second-level Skills, personal assets, triggers, logs, and runtime artifacts before commit.
