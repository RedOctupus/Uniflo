# Quickstart: P2-11 Closeout Continuation - Clean-Env Weather + Recoverable Auto-Compose Failure

## Automated Validation

Run targeted tests first:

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

Minimum automated scenarios:

- Ambiguous pending confirmation does not execute mutation.
- Natural-language confirm, reject, modify, save, adjust, and end-without-save work without fixed phrases.
- User input without `query:` maps to Skill/tool inputs.
- Chinese, English, and mixed date/location/person inputs map to provider/tool inputs.
- Invalid JSON, low confidence, timeout, unavailable LLM, and schema mismatch return structured failure, waiting input, or fallback evidence.
- Provider/tool output empty, wrong-location, mock/demo, placeholder, help/usage, command-not-found, or provider-error does not return success.
- Trigger create/control intent remains confirmation-gated.
- Remote/dependency confirmation cannot be bypassed by ambiguous replies.
- P2-1 through P2-10 regressions remain compatible.
- First-level weather, local-life, local Skill, remote Skill, and create fallback requests all use P2-2 acquisition and generic Skill execution; no `/api/chat` weather shortcut remains.
- Clean `skills/user` weather requests hit the stable `skills/default/open-meteo-weather` provider-backed Skill before remote install confirmation.
- P2-5 missing first-level capabilities return recoverable pending metadata with required/covered/missing capability areas and continuation choices.
- P2-5 fallback failures preserve `fallback_result` through routing so `/api/chat` can return `auto_compose_capability_choice` instead of terminal failed/null pending.
- Remote command Skills map documentation placeholders such as `LOCATION`, `City, State`, `{{location}}`, `[city]`, and `<location>` through the LLM-agent command placeholder policy before execution verification.
- Remote command verification blocks low-confidence, schema-invalid, unresolved-placeholder, whole-query location, command-not-found, semantic mismatch, and mock/demo outputs.
- Remote command placeholder mapping uses `placeholder_policy_evidence.policy_source=llm_agent` as the main path for real non-San Diego remote validation; deterministic fallback is acceptable only as an explicit blocked/fallback path.
- Remote command placeholder tests cover non-San Diego locations and multiple placeholder syntaxes without manual `verification_inputs`.
- One-shot first-level retrieval with multiple filters remains `first_level_route` when one first-level capability is sufficient; route correction metadata records `route_correction_reason` and `first_level_sufficient=true`.
- Real missing-capability auto-compose failure is validated as `auto_compose_capability_choice`, not only covered by automated tests.
- Contract-declared `geo_coordinates` resolver produces canonical location, latitude, longitude, timezone, confidence, field sources, and resolver evidence before provider execution.
- Contract mapper accepts arbitrary contract-declared fields, nested objects, arrays, enums, required groups, and oneOf/anyOf alternatives without adding those field names to code.
- Contract-declared provider mappings populate provider config from normalized inputs without business-field passthrough lists.
- Contract-declared provider output verification blocks success when returned records do not cover requested normalized inputs.
- Tianjin weather succeeds through first-level acquisition/execution with resolver evidence and real provider output.
- Complex Tianjin travel requests do not route to a single weather Skill when required capability coverage includes lodging, food, attractions, itinerary, and weather.
- Pending continuation confirmation/control text does not overwrite business query or confirmed Skill inputs.
- Recoverable provider timeout/failure creates `execution_recovery_choice` pending with readable recovery options.
- Non-tourism complex tasks return recoverable capability choice or structured failure, not chat-only or fake success.

## Real Validation

1. Confirm `.env` is present locally and not staged.
2. Confirm no validation-created temporary Skills are present:

```bash
find skills/user skills/second_level -mindepth 1 -maxdepth 2 -type d -print
```

The command should print no temporary validation Skill directories before the run.

3. Start API with real LLM/provider settings:

```bash
set -a
source .env
set +a
PYTHONPATH=. .venv/bin/python apps/api/main.py --host 127.0.0.1 --port 8001
```

4. Drive `/api/chat` with natural language only:

- chat-only request;
- first-level weather request through unified acquisition/execution;
- Tianjin first-level weather request with resolver/provider evidence;
- first-level local-life/travel request through unified acquisition/execution;
- remote-only SkillsMP acquisition with local search and create fallback disabled;
- second-level route or P2-5 fallback for a complex task;
- complex Tianjin family travel request through candidate confirmation, parameter confirmation, execution or recoverable pending;
- non-tourism complex request that must not recommend travel/weather candidates and must not fall back to chat-only;
- missing-capability recovery pending and one continuation choice;
- candidate confirmation;
- input completion;
- parameter confirmation;
- execution;
- save or adjust after execution;
- trigger creation or control intent;
- one LLM-agent mapping case that proves the path is not provider-specific hardcoding.

Acceptance checks:

- Open-Meteo appears only as provider-backed Skill/source evidence, not as a chat-service branch.
- Resolver evidence records canonical location and coordinates or provider-equivalent fields for weather execution.
- In clean env, weather acquisition reports stable local/default/provider-backed Skill evidence and does not enter `remote_confirmation`.
- `skills/default/meituan-travel` may be selected only through registry/acquisition data, not chat-service hardcoding.
- Remote SkillsMP candidates must not be disguised as local/default Skills; selected command before/after placeholder mapping and policy evidence must be recorded.
- For final closeout, remote-only SkillsMP placeholder validation must use real LLM evidence, at least two natural-language locations, no hand-supplied `verification_inputs`, and at least one non-San Diego location whose mapping reports `placeholder_policy_evidence.policy_source=llm_agent`.
- For location-like placeholders, final selected commands must contain a short location value, not an unresolved placeholder or whole natural-language request.
- `帮我找北京故宫附近适合带孩子吃饭和玩的地方` must route as `first_level_route`, execute `skills/default/meituan-travel`, avoid `candidate_confirmation`, and avoid generating a second-level Skill.
- Complex second-level either reaches candidate/parameter/execution when all required first-level capabilities are available, or missing capability returns a pending choice to continue remote search, continue degraded with covered capabilities, or cancel.
- `status=failed` with `pending_state=null` is not acceptable for `FIRST_LEVEL_ACQUISITION_FAILED`.
- Provider timeout, provider failure, resolver ambiguity, dependency required, parameter missing, and missing capability must preserve recoverable pending state when the user can continue.
- User-facing failure text must explain reason, impact, available choices, and next step; raw internal JSON or `Finished 1 step(s), success=False` alone is not acceptable.

5. If remote install or dependency confirmation is triggered, verify P2-10 semantics:

- ambiguous reply keeps pending state;
- explicit rejection cancels;
- explicit confirmation continues only with preserved evidence.

6. Record in `validation-report.md`:

- route type and pending state;
- policy source and model/provider;
- confidence;
- normalized inputs and field sources;
- schema errors;
- fallback reason;
- safety blocks;
- provider/source evidence;
- mutation ids, Skill ids, asset ids, trigger ids where applicable;
- cleanup outcome.
- the two continuation blockers, their reproduction status, fix evidence, real validation results, and cleanup status.
- remote SkillsMP placeholder mapping candidate attempts, command templates, mapped commands, mapping evidence, and final success/failure classification.
- final blocker evidence showing whether prior fallback mapping was replaced by LLM-agent mapping, including non-San Diego candidate output and the real final failure/success reason.
- route-boundary correction evidence for first-level-sufficient requests.
- real missing-capability pending evidence and continuation result.
- resolver evidence and provider config evidence for Tianjin weather.
- continuation hygiene evidence showing confirmation text was not merged into business query.
- execution recovery evidence for timeout/failure choices.

## Cleanup

Before commit:

- Remove validation-created `skills/user/*` entries unless explicitly preserved as fixtures.
- Remove validation-created `skills/second_level/*` entries unless tracked fixtures.
- Delete personal-space assets and triggers created by validation.
- Remove runtime logs/artifacts generated only by validation.
- Confirm `.env`, logs, runtime artifacts, temporary remote Skills, and mock Skills are not staged.
