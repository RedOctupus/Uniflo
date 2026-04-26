# Implementation Plan: P2-10 Remote Skill Install And Dependency Execution Closeout

**Branch**: `024-remote-skill-install-dependency-closeout` | **Date**: 2026-04-25 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/024-remote-skill-install-dependency-closeout/spec.md`

## Summary

Close the remote first-level Skill acquisition gap left after P2-9. The implementation strengthens SkillsMP install identity matching, adds explicit remote/dependency/verification evidence, makes dependency rejection and failures honest, expands execution usability checks, and verifies that `/api/chat` plus P2-5/P2-8 continuation resume or fail structurally without bypassing confirmation.

## Technical Context

**Language/Version**: Python 3.12+, Markdown  
**Primary Dependencies**: FastAPI, Pydantic, pytest, existing skill lifecycle, SkillsMP client, chat runtime, auto-composition, task-trigger and personal-space services  
**Storage**: Existing local skill registry files, chat session metadata, personal-space SQLite store, task-trigger SQLite store, runtime workspace reports  
**Testing**: pytest service and skill-library regressions, `git diff --check`, real API/LLM/SkillsMP validation  
**Target Platform**: Local OpenUniflo backend/runtime environment  
**Project Type**: Layered Python backend service with React/Vite frontend present but not materially changed  
**Performance Goals**: Keep identity and verification checks bounded; avoid extra remote calls beyond install/search/verification needed for remote acquisition  
**Constraints**: No P2-11 dataflow, P2-12 dialog policy, P2-13 renderer, P3 memory/learning, P4 identity/Market, or hardcoded provider success fixtures  
**Scale/Scope**: Cross-module reliability patch covering skill lifecycle acquisition/source/usability, chat continuation, auto-compose continuation, docs, tests, and real validation

## Constitution Check

- **Product positioning**: Pass. The feature directly supports Uniflo's intent-to-usable-result path by making remote Skill supply truthful and executable.
- **Reference boundary**: Pass. SkillsMP behavior is adapted as an untrusted provider boundary; Spec Kit is used only for repository governance.
- **Spec readiness**: Pass. The spec defines scope, non-goals, prioritized stories, workflow, errors, validation, and measurable acceptance.
- **Governance-sensitive scope**: Pass. Remote install, dependency installation, provenance, and continuation evidence are governance-sensitive and the completed checklist records readiness.
- **Incremental delivery**: Pass. Work splits into evidence/schema, identity matching, verification, dependency continuation, chat/auto-compose continuation, docs, and validation.
- **Validation**: Pass. Automated and real validation requirements are defined for each scenario.

## Project Structure

### Documentation (this feature)

```text
specs/024-remote-skill-install-dependency-closeout/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── remote-skill-install.md
├── checklists/
│   └── requirements.md
└── tasks.md
```

### Source Code (repository root)

```text
modules/
├── orchestration/api/chat_service.py
├── skill_lifecycle/
│   ├── providers/skillsmp_client.py
│   └── skill_registry/
│       ├── acquisition_service.py
│       ├── auto_composition_service.py
│       ├── registry.py
│       ├── sources/skillsmp.py
│       └── usability.py

shared/schemas/
├── natural_language_routing.py
└── skill_acquisition.py

tests/
├── service/test_chat_natural_language_continuation.py
└── skill_library/
    ├── test_auto_composition.py
    ├── test_skill_acquisition.py
    └── test_skill_sources.py
```

**Structure Decision**: Keep Skill identity/install/verification ownership in `modules/skill_lifecycle`; keep pending-state and streaming/non-streaming continuation in `modules/orchestration/api`; keep public evidence contracts in `shared/schemas`; keep validation artifacts under the P2-10 spec directory.

## Complexity Tracking

No constitution violations are introduced.

## Phase 0: Research

See [research.md](./research.md).

Key decisions:

- Use explicit install and verification evidence rather than inferring success from status alone.
- Match remote identity using candidate metadata, source_ref/package hints, installed child directory, parsed Skill identity, manifest, command text, and need terms.
- Keep dependency installation allowlisted and confirmation-gated.
- Treat dependency rejection as structured cancellation/failure for remote acquisition, not as permission to create a mock fallback.
- Normalize semantic verification failure reasons into stable error codes while preserving bounded summaries.

## Phase 1: Design & Contracts

See [data-model.md](./data-model.md), [contracts/remote-skill-install.md](./contracts/remote-skill-install.md), and [quickstart.md](./quickstart.md).

Design outputs:

- Remote candidate and installed identity evidence.
- Dependency plan/result evidence.
- Execution verification output summary and stable error-code mapping.
- Chat and auto-compose continuation requirements.
- Real validation report format and cleanup rules.

### Re-check Constitution After Design

Pass. The design stays within P2-10, preserves provenance, avoids Market/identity scope, and defines tests plus real validation.

## Implementation Strategy

### Increment 1: Evidence And Error Contracts

- Add optional evidence fields to acquisition and verification schemas.
- Map install, dependency, command, semantic, mock/demo, provider, and identity failures to stable codes.
- Ensure failed results preserve candidate/source/installed evidence.

### Increment 2: Install Identity And Verification Gates

- Harden SkillsMP child Skill ranking and mismatch reporting.
- Validate installed manifest and parsed Skill identity against confirmed candidate and need.
- Expand semantic verification to reject help, usage, placeholder, empty, mock/demo, unrelated, and location-mismatched output.

### Increment 3: Dependency And Continuation

- Keep dependency pending explicit and resumable.
- Return structured cancellation/failure on rejection.
- Resume verification after confirmed dependency install and propagate failures honestly.
- Keep `/api/chat`, streaming, and auto-compose continuation aligned.

### Increment 4: Docs, Validation, Cleanup

- Update P2 status docs, quickstart, validation report, and follow-ups.
- Run required automated tests and real `.env` SkillsMP/LLM validation.
- Clean validation artifacts before commit.

## Validation Plan

Automated:

```bash
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py -q
.venv/bin/pytest tests/skill_library/test_skill_sources.py -q
.venv/bin/pytest tests/skill_library/test_auto_composition.py -q
.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q
.venv/bin/pytest tests/service/test_api_startup_import.py tests/data_ingest/test_service.py -q
.venv/bin/pytest tests/task_triggers tests/service/test_task_trigger_api.py tests/personal_space -q
git diff --check
```

Real validation:

1. Clean validation-created non-preset Skills, second-level Skills, personal-space assets, triggers, and runtime artifacts.
2. Load `.env` and real LLM/SkillsMP settings.
3. Validate remote success, installed mismatch, dependency pending/confirm/reject, chat first-level route, P2-5/P2-8 continuation, and P2-9 regressions.
4. Record route type, pending state, classifier source, LLM call evidence, source_ref/package/command, dependency state, installed identity, verification output summary, `execution_verified`, error code, recoverability, and cleanup.
