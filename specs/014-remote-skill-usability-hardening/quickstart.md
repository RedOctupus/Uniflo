# Quickstart: P2-2 Remote Skill Usability Verification Hardening

## Automated Validation

```bash
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py tests/skill_library/test_skill_sources.py -q
.venv/bin/pytest tests/data_ingest/test_service.py tests/service/test_data_ingest_fetch_tool.py tests/service/test_api_startup_import.py -q
.venv/bin/pytest tests/personal_space -q
.venv/bin/python -c "import modules.skill_lifecycle.public_api; import modules.orchestration.runtime.tools.skill_registry; import apps.api.main"
```

## Real Validation Command Shape

```bash
env -u http_proxy -u https_proxy -u all_proxy -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY OPENUNIFLO_LLM_TRUST_ENV=0 PYTHONPATH=. .venv/bin/python /tmp/openuniflo_p2_2_remote_repro.py
```

## Initial Reproduction: 2026-04-24

- Real LLM call succeeded and returned `llm-ok`.
- Real SkillsMP search for `weather forecast for Shanghai tomorrow` succeeded with weather forecast candidates.
- First candidate: `weather-forecast`, source `https://github.com/anzx01/LocalClaw/tree/main/bundled_skills/weather.forecast`.
- Confirmed install returned `remote_install` before the fix.
- Installed skill was `weather_forecast_find-skills`, manifest name `find-skills`.
- Verification selected command `npx skills find [query]`.
- Verification marked `execution_verified=true` and `remote_install` despite unresolved `[query]` and non-weather semantics.

## Expected Post-Fix Result

- The same candidate must not return `remote_install` if it still installs `find-skills` or produces no-skill/placeholder output.
- The result must include `execution_verification_failed` or earlier structured failure and a blocked reason such as `installed_skill_mismatch`, `unresolved_placeholder`, or `semantic_output_mismatch`.

## Final Validation Results

- Automated focused acquisition/source regression passed:
  `.venv/bin/pytest tests/skill_library/test_skill_acquisition.py tests/skill_library/test_skill_sources.py -q` -> 29 passed.
- Data ingest and startup regression passed:
  `.venv/bin/pytest tests/data_ingest/test_service.py tests/service/test_data_ingest_fetch_tool.py tests/service/test_api_startup_import.py -q` -> 11 passed.
- Personal-space regression passed:
  `.venv/bin/pytest tests/personal_space -q` -> 8 passed.
- Import/startup check passed:
  `.venv/bin/python -c "import modules.skill_lifecycle.public_api; import modules.orchestration.runtime.tools.skill_registry; import apps.api.main"`.

### Real LLM and SkillsMP Validation: 2026-04-24

- Real LLM call succeeded with `.env` credentials and proxy variables disabled.
- Real SkillsMP search succeeded for `weather forecast for Shanghai tomorrow`.
- The original false-positive class no longer returns fake success:
  - Candidate `weather-forecast`, source `https://github.com/anzx01/LocalClaw/tree/main/bundled_skills/weather.forecast`.
  - Before fix: installed `weather_forecast_find-skills`, selected `npx skills find [query]`, returned `remote_install`.
  - After fix: selected a weather child skill and failed verification with `command_not_found`; result status `failed`, not `remote_install`.
- Multi-candidate real attempts:
  - `weather` from `archibate/dotfiles-opencode/.../skills/weather` -> rejected with `command_not_found`.
  - `weather-fetch` from `e3python/wiggum-sandbox/.../weather-fetch` -> real `remote_install` succeeded as `weather_forecast_weather-fetch`, selected `curl -s "wttr.in/San+Diego?format=4"`, `execution_verified=true`.
  - `weather-forecast` from `IBM/CodeEngine/.../weather_forecast` -> rejected with `skills_add_failed`.
- P2-4 local personal-space closed loop passed:
  - LLM-backed local acquisition returned `local_hit`.
  - P2-3 assembly returned `assembled`.
  - P2-4 save/list/detail/execute returned success.
  - P2-4 disable returned success, and disabled execute returned failed with `ASSET_INACTIVE`.
