# Quickstart: P2-6C Post-Execution Save Adjustment Loop

## Automated Validation

Run after implementation:

```bash
.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q
.venv/bin/pytest tests/personal_space -q
.venv/bin/pytest tests/skill_library/test_natural_language_routing.py -q
.venv/bin/pytest tests/skill_library/test_second_level_skill.py -q
.venv/bin/pytest tests/skill_library/test_auto_composition.py -q
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py -q
.venv/bin/pytest tests/service/test_api_startup_import.py -q
```

## Real `/api/chat` Validation

Start API:

```bash
.venv/bin/python apps/api/main.py --host 127.0.0.1 --port 8001
```

Non-streaming scenario:

1. Send a complex second-level need to `POST /api/chat` with `stream:false`.
2. Confirm candidate.
3. Complete missing inputs if requested.
4. Confirm parameters.
5. Verify response enters `post_execution_review`.
6. Reply with save intent.
7. Verify personal-space list/detail show the saved asset.
8. Send a similar need and verify routing can return a personal-space candidate.

Streaming scenario:

1. Send the same type of need with `stream:true`.
2. Confirm and execute through SSE flow.
3. Verify `requires_input` event for `post_execution_review`.
4. Reply with save or end and verify `complete` event.

Adjustment scenario:

1. From `post_execution_review`, reply with dissatisfaction and an adjustment note.
2. Verify adjusted candidate confirmation is returned.
3. Confirm adjusted candidate and execute.

## Evidence Log

Implementation must update this section with:

- Automated command results.
- Non-streaming `/api/chat` result.
- Streaming `/api/chat` result.
- Adjustment path result.
- Real LLM status, including fallback/blocker reason if applicable.
- Any escalated retry result if real network or credential access is blocked.

### Automated Results

- `.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q` -> `21 passed`
- `.venv/bin/pytest tests/personal_space -q` -> `10 passed`
- `.venv/bin/pytest tests/skill_library/test_natural_language_routing.py -q` -> `12 passed`
- `.venv/bin/pytest tests/skill_library/test_second_level_skill.py -q` -> `7 passed`
- `.venv/bin/pytest tests/skill_library/test_auto_composition.py -q` -> `9 passed`
- `.venv/bin/pytest tests/skill_library/test_skill_acquisition.py -q` -> `20 passed`
- `.venv/bin/pytest tests/service/test_api_startup_import.py -q` -> `3 passed`

### Real Validation Results

- API started with `.venv/bin/python apps/api/main.py --host 127.0.0.1 --port 8001`.
- Non-streaming `/api/chat` ran a complex weather second-level request through candidate confirmation, parameter confirmation, P2-3 execution, `post_execution_review`, explicit save, personal-space list/detail, and later similar request routing.
- Saved asset observed: `psa_fc3a65a8521e`, source second-level skill `sls_bb05aa91c03c`.
- Streaming `/api/chat` with `stream:true` emitted `requires_input` for candidate confirmation, parameter confirmation, and post-execution review, then emitted `complete` for no-save/end.
- Adjustment path was exercised from post-execution review. Initial real LLM plans exposed two bugs: inconsistent execution policy normalization and missing validation inputs for generated contracts. Both were fixed. A subsequent adjustment generated validated candidate `sls_976784c0e469`; adjusted candidate confirmation and execution returned to `post_execution_review`.
- Real LLM classifier succeeded in the non-streaming and streaming scenarios with `classifier_source: llm`. P2-5 adjustment planning also reached the real LLM and produced real candidate plans. No sandbox/network/credential escalation was required for the LLM path.
- Real execution used the existing local weather first-level skill and reported provider data from the repository's current weather mock provider. This is a real P2-3 execution path, not a mocked test response.
