# Quickstart: Skill Creation Framework + Controlled First-level Skill Sample

## Purpose

This runbook validates the `P2-1` controlled creation framework end-to-end.

It proves:

- controlled request acceptance
- local bundle generation
- local registration
- local eligibility/runnable validation
- minimal execution verification

It does not validate:

- local-first/remote-first retrieval and acquisition
- second-level skill assembly or execution
- asset save or personal space lifecycle
- Market / Scheduler expansion
- orchestration, memory, feedback, recommendation, or learning

## Automated Validation

Run:

```bash
.venv/bin/pytest \
  tests/skill_library/test_factory.py \
  tests/skill_library/test_skill_sources.py \
  tests/skill_library/test_creation_framework.py \
  -q
```

Expected result:

- framework success path passes
- invalid input path passes
- duplicate creation path passes
- eligibility failure path passes
- execution verification failure path passes
- default skill and legacy capability compatibility do not regress

## Startup Non-Regression Validation

Run:

```bash
.venv/bin/python -c "import modules.orchestration.skill_runtime.tools"
.venv/bin/python -c "import apps.api.main"
```

If environment allows, also run:

```bash
.venv/bin/python apps/api/main.py --host 127.0.0.1 --port 8001
```

Expected result:

- skill runtime tools import without circular import failures
- `apps.api.main` import succeeds
- the API process starts without `P2-1` package initialization breaking the main app boot path

If startup still fails after imports succeed, classify the remaining issue explicitly:

- code regression introduced by `P2-1`
- environment/config/provider issue unrelated to `P2-1`

## Real-Scene Validation

### 1. Create the controlled sample

Use the new creation framework entry with a controlled request equivalent to:

- `creation_mode=controlled_template`
- `platform=weather`
- `category=forecast`
- `name=<controlled sample name>`
- `description=<controlled sample description>`
- `adapter_name=mock`
- `verification_inputs.query=<sample weather query>`

Expected result:

- structured success result
- final `skill_path`
- manifest present in result
- execution verification summary present in result

### 2. Inspect generated files

Confirm the new skill directory exists under:

```text
skills/user/<skill_id>/
```

Confirm the directory contains:

- `SKILL.md`
- `skill.json`
- `manifest.json`
- `adapter_config.json`

### 3. Confirm registry discovery

Query the local registry and confirm the new skill is listed by `skill_id`.

Expected result:

- manifest returned from the local registry
- `platform=weather`
- `category=forecast`
- controlled capability metadata present

### 4. Confirm eligibility/runnable state

Run the local source eligibility check for the new `skill_id`.

Expected result:

- `is_runnable=true`
- `state=runnable`

### 5. Confirm minimal execution verification

Execute the new skill through `SkillEngineExecuteTool` using the controlled query input.

Expected result:

- execution succeeds
- report path or equivalent execution evidence is returned
- last output is a valid `DataResult@v1`

### 6. Record outcome

Capture:

- request used
- created `skill_id`
- created directory path
- registry recognition result
- eligibility result
- execution verification result
- report path

If any step fails:

1. record the failing stage
2. fix the bug inside `P2-1` scope
3. rerun automated validation
4. rerun the full real-scene validation

## Observed Validation Record

Observed on 2026-04-24 with the controlled sample:

- `skill_id`: `weather_forecast_p2-controlled-weather-sample-20260424`
- initial created path:
  `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/skills/user/weather_forecast_p2-controlled-weather-sample-20260424`
- registration result:
  - `source_type=local_factory`
  - `source_ref=controlled_template`
  - `installed_by=skill_creation_framework`
- eligibility result:
  - `source_type=local`
  - `state=runnable`
  - `is_runnable=true`
- execution verification result:
  - `verified=true`
  - `status=completed`
  - `report_path=skill_runs/dc8a440dc9d2/report.json`
  - `data_result_total=3`

Observed bundle files:

- `SKILL.md`
- `skill.json`
- `manifest.json`
- `adapter_config.json`

After validation, the generated sample directory was moved out of the repository working tree to keep the branch clean while preserving the recorded validation result.

## Observed Startup Validation Record

Observed on 2026-04-24 during `P2-1` closeout:

- `.venv/bin/python -c "import modules.orchestration.skill_runtime.tools"`: succeeded
- `.venv/bin/python -c "import apps.api.main"`: succeeded
- `.venv/bin/python apps/api/main.py --host 127.0.0.1 --port 8001"`:
  - application import and startup completed successfully
  - the remaining failure was `Errno 48` because port `8001` was already in use
  - this was an environment/runtime port-allocation issue, not a `P2-1` import or package-initialization regression

Observed `P2-1` closeout controlled sample:

- `skill_id`: `weather_forecast_p2-controlled-startup-closeout-sample`
- initial created path:
  `/Users/fanyuhang/Documents/OpenUniflo/Uniflo/skills/user/weather_forecast_p2-controlled-startup-closeout-sample`
- registration result:
  - `source_type=local_factory`
  - `source_ref=controlled_template`
  - `installed_by=skill_creation_framework`
- eligibility result:
  - `source_type=local`
  - `state=runnable`
  - `is_runnable=true`
- execution verification result:
  - `verified=true`
  - `status=completed`
  - `report_path=skill_runs/c822580db08a/report.json`
  - `data_result_total=3`

Observed bundle files:

- `SKILL.md`
- `skill.json`
- `manifest.json`
- `adapter_config.json`

After validation, the generated sample directory was moved to `/Users/fanyuhang/p2_1_validation_artifacts/` to keep the repository working tree clean while preserving the verification artifact.
