# Quickstart: P2-6B Validation

## Automated Validation

```bash
.venv/bin/pytest tests/skill_library/test_natural_language_routing.py -q
.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py tests/skill_library/test_second_level_skill.py tests/skill_library/test_auto_composition.py -q
.venv/bin/pytest tests/personal_space -q
.venv/bin/pytest tests/service/test_api_startup_import.py -q
```

## Real `/api/chat` Validation

Start the service:

```bash
set -a; source .env; set +a
PYTHONPATH=. .venv/bin/python apps/api/main.py --host 127.0.0.1 --port 8001
```

Scenarios:

1. Pure chat: POST `/api/chat` with a greeting and verify no skill route or execution metadata.
2. First-level need: POST a natural request that requires a simple local capability and verify P2-2 acquisition metadata.
3. Existing second-level need: POST a complex reusable request matching a local or personal candidate; confirm candidate, complete missing inputs, confirm parameters, and verify P2-3 execution result.
4. P2-5 fallback: POST a complex local-miss request; verify auto-composed candidate, confirmation, input collection, parameter confirmation, and execution or exact blocker.
5. Clarification: POST an ambiguous request; answer the clarification and verify assisted classification continues.
6. LLM classifier: verify at least one response records `classifier_source=llm`; if blocked, record exact credential/network/proxy failure after escalated retry.
7. Streaming parity: POST `/api/chat` with `stream: true` and verify P2-6B pending state, assisted routing, and explicit remote/dependency confirmation are handled before the legacy streaming agent loop.

## Evidence

Implementation validation on 2026-04-25:

- Automated validation passed:
  - `.venv/bin/pytest tests/skill_library/test_natural_language_routing.py -q` -> 12 passed.
  - `.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q` -> 6 passed.
  - `.venv/bin/pytest tests/skill_library/test_skill_acquisition.py tests/skill_library/test_second_level_skill.py tests/skill_library/test_auto_composition.py -q` -> 35 passed.
  - `.venv/bin/pytest tests/personal_space -q` -> 10 passed.
  - `.venv/bin/pytest tests/service/test_api_startup_import.py -q` -> 3 passed.
  - `.venv/bin/python -c "import modules.skill_lifecycle.public_api; import modules.orchestration.api.chat_service; import apps.api.main"` -> passed.
- Real API startup required escalated execution because sandboxed bind to `127.0.0.1:8001` failed with `operation not permitted`; escalated server start succeeded.
- Pure chat via `/api/chat` with `你好，今天怎么样？` returned normal UniFlo chat content and did not expose skill execution metadata.
- Real LLM classifier succeeded via `/api/chat` with `我明早出门前想知道要不要带伞`; response metadata recorded `classifier_source=llm`, `route_type=clarification_required`, and reason `缺少地点信息`.
- Clarification continuation with Shanghai location re-entered routing and reached P2-2 first-level acquisition. It returned `remote_confirmation_required`, proving pending remote install is not reported as execution success.
- Existing second-level route via `/api/chat` with `帮我复用上海天气预报能力，query: 上海明天天气` returned local/personal second-level candidates with `classifier_source=llm`.
- Candidate confirmation `用第一个` moved to `parameter_confirmation`; final confirmation `确认执行` called P2-3 and returned `status=success` with execution metadata for `sls_bb05aa91c03c`.
- Local-miss P2-5 fallback was triggered via `/api/chat` with reusable news/restaurant workflow prompts. It reached `auto_compose_fallback` but failed honestly at first-level acquisition (`FIRST_LEVEL_ACQUISITION_FAILED`, no runnable skill for the generated query). No mock success was used.
- Bug fixed during validation: LLM indicated existing second-level match but metadata scoring missed it; routing now retries local second-level search with a relaxed threshold when high-confidence LLM context says an existing second-level may match.
- Bug fixed during validation: P2-5 LLM planner could return `execution_policy.expected_first_level_skill_count` inconsistent with `first_level_needs`; planner now drops inconsistent model-supplied execution policy so schema can derive the policy from needs.

Bugfix closeout validation on 2026-04-25:

- Remote and dependency acquisition continuations now require explicit confirm/reject text. Ambiguous replies keep `pending_state`, return `waiting_input`, and set `confirmation_required=true` plus `no_execution_until_confirmed=true`.
- Streaming `/api/chat` now checks P2-6B pending state and assisted route decisions before the legacy streaming agent flow. P2-6B handled stream results are emitted as SSE `requires_input`, `complete`, or `error` events after the initial `start` event.
- Added automated coverage for remote/dependency ambiguous replies, explicit confirmation, explicit rejection, preserved pending state, streaming remote confirmation safety, streaming clarification continuation, and streaming second-level candidate routing.
- Automated closeout validation passed:
  - `.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q` -> 12 passed.
  - `.venv/bin/pytest tests/skill_library/test_natural_language_routing.py -q` -> 12 passed.
  - `.venv/bin/pytest tests/skill_library/test_skill_acquisition.py -q` -> 20 passed.
  - `.venv/bin/pytest tests/skill_library/test_second_level_skill.py -q` -> 7 passed.
  - `.venv/bin/pytest tests/skill_library/test_auto_composition.py -q` -> 8 passed.
  - `.venv/bin/pytest tests/personal_space -q` -> 10 passed.
  - `.venv/bin/pytest tests/service/test_api_startup_import.py -q` -> 3 passed.
- Real non-streaming `/api/chat` validation with `我明早出门前想知道要不要带伞` recorded `classifier_source=llm`, `route_type=clarification_required`, and a location clarification.
- Real non-streaming clarification continuation with Shanghai reached `remote_confirmation_required`. Ambiguous reply `这是什么风险` returned `远程能力安装需要明确确认。请回复确认/取消。` and did not continue installation. Explicit `取消` rejected the pending remote install and returned failure rather than success.
- Real non-streaming explicit remote confirmation with `确认安装` continued to the configured SkillsMP remote source. Network access succeeded, but install/import failed honestly with `installed_skill_mismatch`; no mock success was used.
- Real streaming `/api/chat` with `stream: true` reached the same `remote_confirmation` pending state and an ambiguous follow-up emitted SSE `requires_input` with `confirmation_required=true` and `no_execution_until_confirmed=true`.
- Real second-level route via `/api/chat` with `帮我复用上海天气预报能力，query: 上海明天天气` still returned local/personal candidates, accepted `用第一个`, moved to parameter confirmation, and `确认执行` completed P2-3 execution for `sls_bb05aa91c03c`.
