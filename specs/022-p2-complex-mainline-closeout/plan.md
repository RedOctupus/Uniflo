# Implementation Plan: P2-8 Complex Mainline Closeout

**Branch**: `022-p2-complex-mainline-closeout` | **Date**: 2026-04-25 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/022-p2-complex-mainline-closeout/spec.md`

## Summary

Close the P2 natural-language mainline for complex reusable multi-skill tasks. The implementation adds coverage-aware second-level candidate evaluation, continuation from insufficient candidates to P2-5 auto-compose, explicit sequential multi-first-level composition for complex needs, resumable remote acquisition confirmation, stronger semantic usability checks, provider/mock attribution, generic location propagation for data-source skills, and P2-7 trigger regression protection.

## Technical Context

**Language/Version**: Python 3.12+, Markdown
**Primary Dependencies**: Pydantic, pytest, FastAPI, existing P2-2 acquisition service, P2-3 second-level execution, P2-4 personal space, P2-5 auto-composition, P2-6 chat pending state, P2-7 task triggers
**Storage**: Existing local skill registry files, `skills/second_level`, personal-space SQLite store, task-trigger SQLite store, run/artifact store, and workspace execution reports
**Testing**: pytest unit, service, API, personal-space, task-trigger, skill-library, data-ingest, startup regressions; real `/api/chat` validation with real LLM/network/provider where available
**Target Platform**: Local OpenUniflo backend/runtime environment
**Project Type**: Layered Python backend service with FastAPI adapters and runtime tools
**Performance Goals**: Keep capability-area coverage local; use bounded LLM calls only for structured request-vs-candidate constraint matching and optional complex result aggregation; keep trigger operations lightweight and confirmation-gated
**Constraints**: Preserve P2 boundaries; no P3 memory/recommendation/learning; no Market/identity; no formal first-level renderer; no full dialog policy; no distributed scheduler; no mock validation success
**Scale/Scope**: Shared schemas, skill lifecycle routing/acquisition/auto-compose/usability, orchestration chat/API facade, data-ingest connectors, docs/spec artifacts, and focused regression tests

## Constitution Check

- **Product positioning**: Pass. The feature directly improves Uniflo's intent-to-usable-result path through data access, reusable skills, execution chains, traceability, and governance.
- **Reference boundary**: Pass. No external project behavior is copied.
- **Spec readiness**: Pass. The spec defines goal, scope, non-goals, prioritized scenarios, workflow, failure behavior, dependencies, and measurable acceptance criteria.
- **Governance-sensitive scope**: Pass. This affects cross-module skill orchestration, provenance, remote execution, and triggers. The spec checklist is complete and explicit safety gates are defined.
- **Incremental delivery**: Pass. Work splits into coverage contracts, routing continuation, auto-compose continuation, acquisition/usability hardening, data-source parameterization, trigger regression, docs, and validation.
- **Validation**: Pass. Tests are defined for every main scenario, including mock policy, semantic mismatch, provider metadata, and P2-7 regression.

## Project Structure

### Documentation (this feature)

```text
specs/022-p2-complex-mainline-closeout/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── complex-mainline.md
├── checklists/
│   └── requirements.md
└── tasks.md
```

### Source Code (repository root)

```text
shared/schemas/
├── natural_language_routing.py
├── second_level_auto_composition.py
└── skill_acquisition.py

modules/
├── orchestration/api/
│   ├── chat_service.py
│   └── api.py
├── skill_lifecycle/skill_registry/
│   ├── natural_language_routing_service.py
│   ├── auto_composition_service.py
│   ├── acquisition_service.py
│   ├── usability.py
│   └── registry.py
├── data_ingest/
│   ├── core/connectors.py
│   └── adapters/meituan_travel.py
├── personal_space/
└── task_triggers/

tests/
├── service/test_chat_natural_language_continuation.py
├── skill_library/
│   ├── test_skill_acquisition.py
│   ├── test_auto_composition.py
│   ├── test_natural_language_routing.py
│   └── test_second_level_skill.py
├── task_triggers/
├── personal_space/
└── data_ingest/
```

**Structure Decision**: Keep orchestration responsible for `/api/chat` pending-state continuation and API/runtime adapters; keep skill lifecycle responsible for acquisition, auto-composition, second-level definitions, execution metadata, and usability gates; keep data ingest responsible for connector parameterization; keep personal space and task triggers as existing asset and trigger owners.

## Complexity Tracking

No constitution violations are introduced.

## Phase 0: Research

See [research.md](./research.md).

Key decisions:

- Use deterministic capability-area coverage in natural-language routing.
- Model auto-compose interruption as resumable continuation state.
- Keep complex composition limited to explicit sequential first-level refs.
- Strengthen remote usability with semantic relevance checks.
- Propagate city/location constraints generically before adapter defaults.

## Phase 1: Design & Contracts

See [data-model.md](./data-model.md), [contracts/complex-mainline.md](./contracts/complex-mainline.md), and [quickstart.md](./quickstart.md).

Design outputs:

- Coverage metadata contract for route candidates and presentation.
- Auto-compose continuation contract for remote/dependency pending state.
- Provider/source evidence contract for candidates and execution metadata.
- Constraint propagation rules for data-source execution.
- Real validation runbook for the Shanghai family trip scenario.

Agent context update:

- Update `AGENTS.md` spec-kit pointer to `specs/022-p2-complex-mainline-closeout/plan.md`.
- Keep `.specify/feature.json` aligned with `specs/022-p2-complex-mainline-closeout`.

## Implementation Strategy

### Increment 1: Coverage Contracts And Routing

- Add coverage metadata fields to natural-language route candidates and presentation.
- Normalize required capability areas from complex requests.
- Score second-level candidates by coverage and prevent insufficient candidates from blocking fallback.

### Increment 2: Chat Continuation And Multi-Skill Auto-Compose

- Continue from insufficiency rejection to auto-compose fallback in the same session.
- Use `max_first_level_skills=3` for complex reusable tasks.
- Preserve candidate confirmation before execution.

### Increment 3: Auto-Compose Remote Continuation

- Add resumable auto-compose state for pending remote/dependency acquisition.
- Resume confirmed acquisition and remaining needs, then assemble, validate, and return candidate confirmation.
- Return structured failure for rejected or semantically failed remote candidates.

### Increment 4: Acquisition, Usability, Metadata, And Data Sources

- Expand first-level need normalization and capability matching.
- Harden semantic usability checks for unrelated output.
- Correct provider/source/mock attribution.
- Propagate city/location constraints before adapter defaults.

### Increment 5: Trigger Regression, Docs, And Validation

- Persist default and last-successful execution inputs on saved personal-space assets.
- Preserve P2-7 clarification/confirmation/manual fire behavior for saved complex assets.
- Inherit saved asset inputs when creating triggers, while allowing explicit user-provided trigger inputs to override defaults.
- Update architecture, roadmap, matrices, follow-ups, and quickstart evidence.
- Run required automated and real validation commands.

### Increment 6: Natural Complex Interaction Bugfix 2

- Add LLM-assisted constraint match metadata for route candidates and saved personal-space assets.
- Demote or withhold high-confidence mismatched candidates from direct confirmation.
- Continue natural candidate mismatch feedback into re-search or P2-5 fallback.
- Normalize natural dates, destinations, people/party descriptions, and compatible input aliases before asking for missing inputs.
- Convert recoverable auto-compose input mismatch validation failures into input-completion pending state.
- Aggregate multi-first-level execution outputs so complex business results are visible alongside weather or other supporting data.

## Validation Plan

Automated:

```bash
.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q
.venv/bin/pytest tests/task_triggers tests/service/test_task_trigger_api.py -q
.venv/bin/pytest tests/personal_space -q
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py tests/skill_library/test_auto_composition.py tests/skill_library/test_natural_language_routing.py tests/skill_library/test_second_level_skill.py -q
.venv/bin/pytest tests/service/test_api_startup_import.py tests/data_ingest/test_service.py -q
rg -n '"adapter_name"\s*:\s*"mock"|mock-weather|mock weather' skills/user skills/second_level
git diff --check
```

Real validation:

1. Start API with `.env` loaded.
2. Send the representative Hangzhou first-time family trip prompt to `/api/chat` with real LLM/provider configuration.
3. Verify weather-only candidates are coverage-insufficient and continuation reaches auto-compose fallback.
4. Verify local matching prioritizes a runnable local-life/travel capability under current manifests.
5. Verify weather uses real provider metadata and mock is not counted as success.
6. Confirm remote candidates only after user approval; reject semantic mismatch such as London-only output for Shanghai.
7. Continue through candidate confirmation, parameter confirmation, execution, save, daily 08:00 trigger creation, and manual fire when capabilities are available.
8. Send the non-travel product-release preparation meeting prompt and verify the LLM constraint matcher does not accept travel/weather/old-city candidates.
9. Record exact external blockers if a required provider capability is unavailable.

### Re-check Constitution After Design

Pass. The design stays inside P2, preserves module ownership and confirmation gates, strengthens real-provider provenance, and excludes P3, Market, identity, formal renderer skill, and full dialog policy.
