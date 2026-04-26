# Implementation Plan: First-level Skill Retrieval And Acquisition

**Branch**: `009-first-level-skill-acquisition` | **Date**: 2026-04-24 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/009-first-level-skill-acquisition/spec.md`

## Summary

Complete P2-2 acceptance gaps in the existing first-level skill acquisition slice. The service will accept natural-language needs, derive bounded first-level acquisition hints, enforce independent local/remote/create switches, pause remote hits for explicit confirmation, install only confirmed remote candidates, and return remote install success only after local eligibility, dependency readiness, and minimum execution verification pass. Missing allowlisted dependencies require a second user confirmation gate before install. P2-1 controlled creation remains the enabled fallback for miss/reject/failure. The runtime tool exposes the same contract. Tests and docs cover all switch combinations, disabled-path proof, dependency confirmation, execution verification, bounded failure, live LLM validation, and real SkillsMP attempt/blocked evidence.

## Technical Context

**Language/Version**: Python 3.12+, Markdown
**Primary Dependencies**: Pydantic, pytest, existing `modules.data_ingest.skill_registry`, existing skill source interfaces, P2-1 `SkillCreationService`, `NormalizeService`, optional existing runtime LLM wrapper
**Storage**: Filesystem-backed local skills under `skills/user/` and `skills/default/`; no new database storage
**Testing**: pytest unit/service-style tests under `tests/skill_library/`, plus import/startup checks and manual/live validation notes
**Target Platform**: Local Uniflo backend/runtime environment on macOS/Linux
**Project Type**: Layered Python backend service with runtime tool wrappers
**Performance Goals**: Local-hit path must not call remote/create; pending remote confirmation must not install; confirmed remote install stops only after first directly usable skill passes eligibility, dependency readiness, and minimum execution verification
**Constraints**: Must stay inside P2-2; no second-level assembly/execution, no assetization, no HTTP route or CLI command, no P1 mainline rewrite, no raw provider payload/secret/stack trace exposure
**Scale/Scope**: Additive schema/service/tool updates, targeted source client fix, focused tests, docs/spec artifacts, and validation evidence

## Constitution Check

- **Product positioning**: Pass. The feature completes first-level skill supply closure before later second-level work.
- **Reference boundary**: Pass. The work reuses internal P2 roadmap docs, local/remote source adapters, and P2-1 creation framework.
- **Spec readiness**: Pass. The spec defines natural-language input, path switches, remote confirmation, fallback, validation, and non-goals.
- **Governance-sensitive scope**: Pass. Remote install is confirmation-gated and explanations are bounded.
- **Incremental delivery**: Pass. Work splits into contracts/foundation, local search, remote confirmation/install, creation fallback, runtime/docs/validation.
- **Validation**: Pass. Automated and live validation requirements are explicit.

## Project Structure

### Documentation (this feature)

```text
specs/009-first-level-skill-acquisition/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── first-level-acquisition.md
└── tasks.md
```

### Source Code (repository root)

```text
docs/
└── architecture/
    └── first_level_skill_acquisition.md

modules/
├── data_ingest/
│   ├── public_api.py
│   └── skill_registry/
│       ├── acquisition_service.py
│       ├── usability.py
│       └── sources/
└── orchestration/
    └── runtime/
        └── tools/
            └── skill_registry.py

shared/
└── schemas/
    └── skill_acquisition.py

tests/
└── skill_library/
    └── test_skill_acquisition.py
```

**Structure Decision**: Keep acquisition policy in `modules/data_ingest/skill_registry/`, because this slice is skill supply rather than run lifecycle. Keep runtime tooling thin. Keep natural-language understanding bounded to first-level acquisition hints and avoid planner/orchestrator ownership.

## Phase 0: Research

1. Confirm natural-language handling:
   - Use a narrow acquisition need interpreter that can call the existing LLM wrapper when available.
   - Always provide deterministic fallback through `NormalizeService.normalize_task_semantics`.
   - Output only query/platform/category/constraints/search terms; do not output plans or multi-skill workflows.
2. Confirm switch semantics:
   - `allow_local_search=false` records `local_disabled` and does not call local search.
   - `allow_remote_search=false` records `remote_disabled` and does not call remote search/install.
   - `allow_create_fallback=false` records `create_disabled` and does not call P2-1 creation.
3. Confirm remote confirmation:
   - Remote hit without confirmation returns `remote_confirmation_required`.
   - Candidate summary includes source/ref/name/description/platform/category and bounded risk/boundary metadata.
   - Install is only allowed when request confirms a selected source/ref.
4. Confirm live SkillsMP behavior:
   - `SKILLSMP_API_BASE`, `SKILLSMP_AUTH_SCHEME`, and `SKILLSMP_API_KEY` are read from environment/ancestor `.env`.
   - Logs and docs must not leak the key.
   - Sandbox/network failures require an escalated retry before declaring provider/environment block.
5. Confirm remote usability gate:
   - Confirmed remote installs are not successful until dependency checks and minimum execution verification pass.
   - Missing allowlisted dependencies return pending dependency confirmation; initial allowlist contains `agent-browser`.
   - Document-style bash skills use one safe selected verification command; structured JSON skills use the existing skill engine path.

## Phase 1: Design & Contracts

### Data Model Changes

Update `shared/schemas/skill_acquisition.py` with:

- Path switches: `allow_local_search`, `allow_remote_search`, `allow_create_fallback`.
- Confirmation fields: `remote_confirmation`, `confirmed_source_type`, `confirmed_source_ref`.
- Dependency confirmation fields: `dependency_confirmation`, `confirmed_dependency_plan_id`, `confirmed_skill_id`, `allow_dependency_install`, `verification_inputs`.
- Status `remote_confirmation_required`.
- Status `dependency_confirmation_required`.
- Stages `local_disabled`, `remote_disabled`, `create_disabled`, `remote_confirmation_required`, `remote_install_rejected`, `dependency_confirmation_required`, `dependency_install`, `dependency_install_rejected`, `execution_verification`, `execution_verification_failed`, plus existing hit/miss/install/create/failure stages.
- Pending remote candidate fields on result.
- Pending dependency plan and usability verification fields on result.
- Bounded natural-language interpretation metadata in explanation steps.

### Contract Changes

- Keep `modules.data_ingest.public_api.acquire_first_level_skill(request)` as the public Python entry.
- Extend runtime tool `skill_first_level_acquire` with switches and confirmation fields.
- Extend runtime tool `skill_first_level_acquire` with dependency confirmation and verification input fields.
- Keep one result shape across service, public API, and tool.
- Fix SkillsMP source/client to respect configured `SKILLSMP_API_BASE`.

### AGENTS Context

- Keep `AGENTS.md` spec-kit pointer aligned with `specs/009-first-level-skill-acquisition/plan.md`.
- Keep `.specify/feature.json` aligned with `specs/009-first-level-skill-acquisition`.

## Design Decisions

### Decision 1: Single tool, two-stage remote confirmation

Use `skill_first_level_acquire` for both initial acquisition and confirmation. Initial remote hit returns pending confirmation. A second call with confirmation fields installs or rejects the selected candidate. This avoids adding unrelated API/CLI surface.

### Decision 2: Bounded LLM use

LLM use is allowed only to normalize a natural-language need into first-level acquisition hints. The service must still work deterministically through rule fallback, and tests inject deterministic interpreters rather than calling real providers.

### Decision 3: Disabled paths are contract-visible

Disabled local, remote, and create paths each get explicit explanation stages. Tests use spy/fake source/service call counts to prove disabled paths were not invoked.

### Decision 4: Remote install follows confirmation and local verification

Remote search may return candidates, but install happens only after confirmation. A successful install is not accepted until the local source reports the installed skill runnable.

### Decision 5: Creation fallback remains P2-1 controlled

The fallback builds or uses a `SkillCreationRequest` and calls `SkillCreationService.create_skill()`. It does not introduce arbitrary automatic generation, multi-skill assembly, or second-level assets.

### Decision 6: Remote install usability gate is mandatory

Every confirmed remote install must pass a shared usability verifier. The verifier checks command/tool dependencies, offers allowlisted dependency install only after explicit confirmation, and executes a minimum verification path. A remote install that fails this gate returns pending dependency confirmation, creation fallback, or bounded failure; it never returns fake `remote_install`.

### Decision 7: Dependency install is allowlisted and confirmation-gated

The initial allowlist contains `agent-browser`. The installer uses the documented commands `npm install -g agent-browser` and `agent-browser install` only after caller confirmation. Non-allowlisted missing dependencies remain blocked.

## Implementation Strategy

### Increment 1: Spec-kit artifacts and contracts

- Update spec/plan/research/data-model/contracts/quickstart/tasks before code.
- Add schema fields and status/stage enums.
- Update service/request serialization tests first.

### Increment 2: Local and natural-language acquisition

- Add bounded need interpretation helper with LLM hook and rule fallback.
- Search local with normalized search terms and metadata scoring.
- Enforce local switch and local-hit short-circuiting.

### Increment 3: Remote confirmation/install

- Enforce remote switch.
- Return pending confirmation on remote hit.
- Install only confirmed candidate, verify locally, and support rejection/failure fallback.
- Run dependency readiness and minimum execution verification before `remote_install`.
- Return dependency confirmation when allowlisted dependencies are missing.
- Install confirmed allowlisted dependencies and rerun verification.

### Increment 4: Creation fallback, runtime tool, docs

- Enforce create switch and P2-1 fallback.
- Extend runtime tool.
- Update architecture docs, skills README, quickstart, and validation evidence.
- Add remote usability docs and tests proving no fake runnable success.

## Validation Plan

### Automated Validation

Run:

```bash
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py -q
.venv/bin/pytest tests/skill_library/test_creation_framework.py tests/skill_library/test_skill_sources.py -q
```

Run import/startup checks:

```bash
.venv/bin/python -c "import modules.orchestration.runtime.tools.skill_registry"
.venv/bin/python -c "import apps.api.main"
```

### Real-Scene Validation

Run natural-language validation using a real configured LLM and a request such as `我想查询某个城市未来几天的天气预报`.

Required observations:

- local-only: local hit, remote/create not called.
- remote-only: pending confirmation first, then confirmed install and runnable verification.
- create-only: local/remote disabled and P2-1 controlled creation returns runnable skill.
- at least one pair combination and one all-enabled combination.
- record status, explanation stages, skill_id, runnable state, and minimum execution result.

### Live SkillsMP Validation

Attempt real SkillsMP with configured `.env` before declaring unavailable. If the first attempt fails with sandbox/network/DNS/TLS/connection behavior, rerun with escalation. If still blocked or provider rejects the call, record source type, base URL read, auth scheme read, failure stage, error category, escalation status, and why this is not a P2-2 implementation failure.

### Re-check Constitution After Design

Pass. The design remains first-level only, governed, spec-first, validation-backed, and bounded away from P2-3 and later work.
