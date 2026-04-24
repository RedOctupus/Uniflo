# Quickstart: First-level Skill Retrieval And Acquisition

## Automated Validation

Run the focused regression suite:

```bash
.venv/bin/pytest \
  tests/skill_library/test_skill_acquisition.py \
  tests/skill_library/test_creation_framework.py \
  tests/skill_library/test_skill_sources.py \
  -q
```

Run import/startup checks:

```bash
.venv/bin/python -c "import modules.orchestration.runtime.tools.skill_registry"
.venv/bin/python -c "import apps.api.main"
```

## Deterministic Real-Scene Validation

The required real-scene validation uses temporary local libraries and injected fake remote sources so it does not require external network or credentials.

Required observations:

1. Local hit returns an existing local skill and explanation includes `local_hit`.
2. Local miss plus fake remote hit installs a remote bundle, verifies local eligibility, and explanation includes `local_miss`, `remote_hit`, `remote_install`.
3. Local miss plus remote miss invokes P2-1 creation fallback and explanation includes `local_miss`, `remote_miss`, `local_create_fallback`.
4. Remote install blocked produces bounded failure details and either falls back to creation or returns `failed` when fallback is unavailable.

Observed on 2026-04-24:

- `tests/skill_library/test_skill_acquisition.py` validates local hit without remote calls.
- The same test file validates deterministic fake remote install and local eligibility verification.
- The same test file validates remote miss into P2-1 controlled creation fallback.
- The same test file validates blocked install with bounded failure output and runtime tool serialization.
- Manual deterministic validation also observed:
  - `local local_hit ['local_hit']`
  - `remote remote_install ['local_miss', 'remote_hit', 'remote_install']`
  - `create local_create_fallback ['local_miss', 'remote_miss', 'local_create_fallback']`

Optional live SkillsMP/SkillHub validation was not required for acceptance in this environment because deterministic validation covers the P2-2 branch contract without external credentials or network assumptions.

## Optional Live Remote Validation

When environment credentials and network are available, optionally validate SkillsMP/SkillHub search and install behavior. Missing credentials, API failures, or network failures are environment blockers, not blockers for this slice if deterministic validation passes.

## Explicit Non-goals

This validation must not exercise:

- second-level skill assembly or execution
- second-level retrieval
- save-to-personal-space or asset lifecycle
- Market publish/browse expansion
- Scheduler
- memory, recommendation, feedback, or learning
