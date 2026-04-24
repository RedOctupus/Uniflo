# Implementation Plan: P2-2 Remote Skill Usability Verification Hardening

**Branch**: `014-remote-skill-usability-hardening` | **Date**: 2026-04-24 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/014-remote-skill-usability-hardening/spec.md`

## Summary

Harden P2-2 confirmed remote first-level skill acquisition so `remote_install` is returned only when the installed skill actually matches the confirmed candidate/acquisition need and passes semantic execution verification. The fix targets SkillsMP multi-skill packages, installed manifest mismatch, command-output false positives, and structured failure mapping while preserving local hit, confirmation gates, dependency gates, creation fallback, P2-3, and P2-4 behavior.

## Technical Context

**Language/Version**: Python 3.12+  
**Primary Dependencies**: Pydantic, pytest, existing `modules.skill_lifecycle`, SkillsMP source/client, `SkillEngineExecuteTool`, `CommandExecute`, `DataIngestFetchTool`  
**Storage**: Existing local skill registry files under `skills/` and runtime outputs under ignored `skill_runs/`; no new persistent store  
**Testing**: pytest focused skill acquisition/source tests, data_ingest/startup regressions, personal-space regressions, real LLM/SkillsMP validation  
**Target Platform**: Local OpenUniflo backend/runtime on macOS/Linux  
**Project Type**: Layered Python backend service/runtime  
**Performance Goals**: Verification remains bounded to one selected child skill and one minimum execution; no full package scan beyond installed manifest/SKILL.md metadata  
**Constraints**: Preserve user confirmation gates; no SkillsMP protocol rewrite; no P2-5, second-level search, personal-space feature expansion, memory, recommendation, or fallback-to-mock success  
**Scale/Scope**: One bugfix slice across registry install selection, usability verification, acquisition failure mapping, tests, specs, docs, and real validation evidence

## Constitution Check

- **Product positioning**: Pass. The fix protects user intent to usable skill handoff, execution traceability, and governance.
- **Reference boundary**: Pass. SkillsMP behavior is treated as external provider input and adapted into Uniflo validation rules.
- **Spec readiness**: Pass. Scope, non-goals, user scenarios, workflow, failure behavior, and measurable criteria are defined.
- **Governance-sensitive scope**: Pass. The feature affects Skill acquisition and remote execution trust; requirements checklist is complete.
- **Incremental delivery**: Pass. Work splits into install selection, semantic verification, failure mapping, tests/docs, and real validation.
- **Validation**: Pass. Automated and real-provider validation cover each user scenario and failure mode.

## Project Structure

### Documentation (this feature)

```text
specs/014-remote-skill-usability-hardening/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── skill-acquisition-usability.md
├── checklists/
│   └── requirements.md
└── tasks.md
```

### Source Code (repository root)

```text
modules/
└── skill_lifecycle/
    └── skill_registry/
        ├── acquisition_service.py
        ├── registry.py
        └── usability.py

shared/
└── schemas/
    └── skill_acquisition.py

tests/
└── skill_library/
    ├── test_skill_acquisition.py
    └── test_skill_sources.py

docs/
└── architecture/
    └── followups/
```

**Structure Decision**: Keep all behavior inside the existing `skill_lifecycle` boundary because P2-2 acquisition, remote sources, registry import, and usability verification already live there. Use `shared/schemas/skill_acquisition.py` only for minimal result evidence if current fields are insufficient.

## Phase 0: Research

See [research.md](./research.md).

## Phase 1: Design & Contracts

See [data-model.md](./data-model.md), [contracts/skill-acquisition-usability.md](./contracts/skill-acquisition-usability.md), and [quickstart.md](./quickstart.md).

### AGENTS Context

- Update `AGENTS.md` spec-kit pointer to `specs/014-remote-skill-usability-hardening/plan.md`.
- Keep `.specify/feature.json` aligned with `specs/014-remote-skill-usability-hardening`.

## Implementation Strategy

### Increment 1: Remote package child selection

- Extend SkillsMP install selection to score child skills by source_ref basename, candidate identity, parsed skill name/description, and acquisition need terms.
- Pass candidate/need context from acquisition/source install into registry install without changing the external provider protocol.
- Fail installation when no imported child skill can be explainably matched.

### Increment 2: Installed identity and semantic output verification

- Add installed manifest/SKILL.md identity validation before returning remote success.
- Add semantic validators for command outputs and DataResult-oriented outputs.
- Detect stable failure reasons including `installed_skill_mismatch`, `semantic_output_mismatch`, `unresolved_placeholder`, `command_not_found`, and `skills_add_failed`.

### Increment 3: Acquisition failure mapping and regressions

- Ensure semantic failures append `EXECUTION_VERIFICATION_FAILED` and return failed/fallback result, never `remote_install`.
- Preserve confirmation and dependency gates.
- Add focused automated tests and update docs/spec quickstart with real validation results.

## Validation Plan

### Automated Validation

```bash
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py tests/skill_library/test_skill_sources.py -q
.venv/bin/pytest tests/data_ingest/test_service.py tests/service/test_data_ingest_fetch_tool.py tests/service/test_api_startup_import.py -q
.venv/bin/pytest tests/personal_space -q
.venv/bin/python -c "import modules.skill_lifecycle.public_api; import modules.orchestration.runtime.tools.skill_registry; import apps.api.main"
```

### Real-Scene Validation

1. Run with `.env` credentials and proxy envs disabled: `env -u http_proxy -u https_proxy -u all_proxy -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY OPENUNIFLO_LLM_TRUST_ENV=0 ...`.
2. Confirm real LLM call succeeds.
3. Confirm real SkillsMP search for `weather forecast for Shanghai tomorrow` succeeds.
4. Re-confirm the previously false-positive `weather.forecast` candidate and verify `find-skills` or `No skills found` is rejected.
5. Try 2-3 weather candidates and record real success or structured failure.
6. Run P2-4 local personal-space closed-loop regression.

### Re-check Constitution After Design

Pass. The design stays inside P2-2 hardening, preserves governance and confirmation boundaries, and keeps broader P2-5, personal-space, memory, recommendation, and second-level orchestration work out of scope.
