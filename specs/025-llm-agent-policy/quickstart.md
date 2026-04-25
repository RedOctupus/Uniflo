# Quickstart: P2-11 Closeout Bugfix - Unified First-Level Skill Policy Path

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
- P2-5 missing first-level capabilities return recoverable pending metadata with required/covered/missing capability areas and continuation choices.

## Real Validation

1. Confirm `.env` is present locally and not staged.
2. Start API with real LLM/provider settings:

```bash
set -a
source .env
set +a
PYTHONPATH=. .venv/bin/python apps/api/main.py --host 127.0.0.1 --port 8001
```

3. Drive `/api/chat` with natural language only:

- chat-only request;
- first-level weather request through unified acquisition/execution;
- first-level local-life/travel request through unified acquisition/execution;
- second-level route or P2-5 fallback for a complex task;
- candidate confirmation;
- input completion;
- parameter confirmation;
- execution;
- save or adjust after execution;
- trigger creation or control intent;
- one LLM-agent mapping case that proves the path is not provider-specific hardcoding.

Acceptance checks:

- Open-Meteo appears only as provider-backed Skill/source evidence, not as a chat-service branch.
- `skills/default/meituan-travel` may be selected only through registry/acquisition data, not chat-service hardcoding.
- Complex second-level missing capability returns a pending choice to continue remote search, continue degraded with covered capabilities, or cancel.

4. If remote install or dependency confirmation is triggered, verify P2-10 semantics:

- ambiguous reply keeps pending state;
- explicit rejection cancels;
- explicit confirmation continues only with preserved evidence.

5. Record in `validation-report.md`:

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

## Cleanup

Before commit:

- Remove validation-created `skills/user/*` entries unless explicitly preserved as fixtures.
- Remove validation-created `skills/second_level/*` entries unless tracked fixtures.
- Delete personal-space assets and triggers created by validation.
- Remove runtime logs/artifacts generated only by validation.
- Confirm `.env`, logs, runtime artifacts, temporary remote Skills, and mock Skills are not staged.
