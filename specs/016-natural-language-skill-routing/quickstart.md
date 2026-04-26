# Quickstart: P2-6A Natural-language Second-level Routing

## Automated Validation

```bash
.venv/bin/pytest tests/skill_library/test_natural_language_routing.py -q
.venv/bin/pytest tests/skill_library/test_auto_composition.py -q
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py tests/skill_library/test_skill_sources.py tests/skill_library/test_second_level_skill.py -q
.venv/bin/pytest tests/personal_space -q
.venv/bin/pytest tests/service/test_api_startup_import.py -q
.venv/bin/python -c "import modules.skill_lifecycle.public_api; import modules.orchestration.runtime.tools.skill_registry; import apps.api.main"
```

## Real Validation

1. Start the API:

```bash
.venv/bin/python apps/api/main.py --host 127.0.0.1 --port 8001
```

2. Pure chat:

```bash
curl -s http://127.0.0.1:8001/api/interaction/route \
  -H 'content-type: application/json' \
  -d '{"user_input":"你好，今天怎么样？","user_id":"default_user"}'
```

Expected: `route_type=chat_only`.

3. Simple first-level route:

```bash
curl -s http://127.0.0.1:8001/api/interaction/route \
  -H 'content-type: application/json' \
  -d '{"user_input":"查一下上海明天天气","user_id":"default_user"}'
```

Expected: `route_type=first_level_route`.

4. Existing second-level hit:

```bash
curl -s http://127.0.0.1:8001/api/interaction/route \
  -H 'content-type: application/json' \
  -d '{"user_input":"帮我复用上海天气预报能力","user_id":"default_user"}'
```

Expected: `route_type=second_level_route`, at least one candidate, `confirmation.status=pending_confirmation`.

5. Local miss with P2-5 fallback:

```bash
curl -s http://127.0.0.1:8001/api/interaction/route \
  -H 'content-type: application/json' \
  -d '{"user_input":"帮我建立一个可复用流程，每周整理一个新领域的公开资料并形成结构化摘要","user_id":"default_user","allow_auto_compose_fallback":true}'
```

Expected: either an `auto_composed` confirmation-gated candidate from real P2-5 LLM fallback or a structured blocker that records the exact LLM/environment failure.

## Boundaries

- P2-6A stops at candidate confirmation gate.
- P2-6B owns parameter completion and confirmed execution.
- P2-6C owns post-execution save/adjust.
- P2-7 owns trigger execution.
- Market, memory, recommendation, learning, identity, and remote second-level retrieval are not part of this slice.

## Validation Evidence 2026-04-25

Automated validation:

- `tests/skill_library/test_natural_language_routing.py -q`: `8 passed`
- `tests/personal_space/test_personal_space_api.py -q`: `5 passed`
- `tests/skill_library/test_auto_composition.py -q`: `8 passed`
- `tests/skill_library/test_skill_acquisition.py tests/skill_library/test_skill_sources.py tests/skill_library/test_second_level_skill.py -q`: `36 passed`
- `tests/personal_space -q`: `10 passed`
- `tests/service/test_api_startup_import.py -q`: `3 passed`
- Import/startup check for `modules.skill_lifecycle.public_api`, `modules.orchestration.runtime.tools.skill_registry`, and `apps.api.main`: passed

Real API validation:

- API startup: `agent_initialized=true`, `chat_error=null`
- `POST /api/interaction/route` pure chat input `"你好，今天怎么样？"` returned `route_type=chat_only`
- `POST /api/interaction/route` simple first-level input `"查一下上海明天天气"` returned `route_type=first_level_route`
- `POST /api/interaction/route` local second-level input `"帮我复用上海天气预报能力"` returned `route_type=second_level_route`, local candidates, match reasons, required inputs, and `pending_confirmation`
- `POST /api/interaction/route` local miss with high threshold and real P2-5 fallback returned `auto_composed` candidate `sls_bb05aa91c03c`, `status=validated_not_saved`, P2-3 validation run `run_10d26ec2b5134110bf684bc932219770`, and `pending_confirmation`
- `POST /api/chat` natural-language input `"帮我复用上海天气预报能力"` returned through the P2-6A router with `metadata.route_type=second_level_route` and `metadata.next_action=confirm_second_level_candidate`, proving the main chat entry can trigger P2-6A without the caller naming the route API

Environment notes:

- Real LLM fallback succeeded through the existing P2-5 planner path.
- A separate exploratory local-miss query for quantum material patent monitoring reached real P2-5 planning but failed at first-level acquisition with structured `FIRST_LEVEL_ACQUISITION_FAILED`; this was not counted as the accepted fallback success.
