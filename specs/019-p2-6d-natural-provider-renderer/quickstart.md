# Quickstart: P2-6D Natural-Language Provider And Renderer Closeout

## Automated Validation

Run:

```bash
.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py -q
.venv/bin/pytest tests/skill_library/test_natural_language_routing.py -q
.venv/bin/pytest tests/skill_library/test_second_level_skill.py -q
.venv/bin/pytest tests/skill_library/test_auto_composition.py -q
.venv/bin/pytest tests/personal_space -q
.venv/bin/pytest tests/service/test_api_startup_import.py -q
```

## Real API Validation

Start API:

```bash
set -a
source .env
set +a
PYTHONPATH=. .venv/bin/python apps/api/main.py --host 127.0.0.1 --port 8001
```

Non-streaming scenario:

1. `POST /api/chat` with `帮我查上海明天的天气，并且以后可以复用这个能力`.
2. Verify candidate content and metadata include source, provider, risk, inputs, and expected output.
3. Reply `就用你推荐的那个吧`.
4. Verify `inputs.query` is `上海明天天气` and does not include the confirmation reply.
5. Reply `没问题，开始吧`.
6. Verify execution uses real provider or returns structured real-provider failure; no mock success.
7. Verify content is a readable weather summary with provider and limitations.
8. Reply `这个不错，帮我存下来，下次还用`.
9. Verify personal-space list/detail includes the saved asset.

Streaming scenario:

1. Repeat the same flow with `stream: true`.
2. Verify SSE events reach post-execution review or save and preserve metadata.

Adjustment scenario:

1. From post-execution review, reply `结果不太对，我想让它同时考虑穿衣建议`.
2. Verify `adjustment_request`, adjusted candidate confirmation, execution, and rendered result.

First-level route:

1. Send `查一下上海明天天气`.
2. Verify fallback does not create a mock skill as real success.

If LLM/network/provider fails, retry with escalated real-network permissions and record the exact blocker.

## Validation Evidence

Automated validation completed on 2026-04-25:

```bash
.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q  # 26 passed
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py -q             # 21 passed
.venv/bin/pytest tests/skill_library/test_natural_language_routing.py -q      # 13 passed
.venv/bin/pytest tests/skill_library/test_second_level_skill.py -q            # 7 passed
.venv/bin/pytest tests/skill_library/test_auto_composition.py -q              # 9 passed
.venv/bin/pytest tests/personal_space -q                                      # 10 passed
.venv/bin/pytest tests/service/test_api_startup_import.py -q                  # 3 passed
```

Real API validation completed on 2026-04-25 against the API on port 8002 with environment credentials loaded and escalated real-network access:

- Non-streaming `/api/chat`: `帮我查上海明天的天气，并且以后可以复用这个能力` returned candidate confirmation with `classifier_source=llm`; content and metadata showed `source=personal_space_asset`, `provider=open_meteo`, `required_inputs=query`, `expected_output=DataResult@v1`, and no mock risk. Replying `就用你推荐的那个吧` produced `inputs.query=上海明天天气`. Replying `没问题，开始吧` executed real Open-Meteo and rendered `上海, 中国 2026-04-26 天气；气温 12.6~24.4°C；降雨概率 0%；最大风速 10.7 km/h。数据源：open-meteo。`
- Personal space save: `这个不错，帮我存下来，下次还用` saved asset `psa_6d358e9859eb`; list and detail endpoints both returned the active asset.
- Streaming `/api/chat` with `stream:true`: the same natural-language request, candidate confirmation, and execution flow emitted `start` then `requires_input` events for candidate confirmation, parameter confirmation, and post-execution review; execution content matched the rendered Open-Meteo weather summary for 2026-04-26.
- Adjustment path: from post-execution review, `结果不太对，我想让它同时考虑穿衣建议` was classified as `adjustment_request`, generated an `auto_composed` adjusted candidate with input/risk/output summary, confirmed with `确认，就用这个调整版`, and re-executed with `query=上海明天天气`.
- First-level route: `查一下上海明天天气` returned a local first-level weather skill using `adapter_name=open_meteo`; it did not create or report a mock skill as real success.
- Mock policy check: `rg -n '"adapter_name"\s*:\s*"mock"|mock-weather|mock weather' skills/user skills/second_level` returned no generated mock provider artifacts.

Real validation bugs found and fixed before final validation:

- Candidate provider inference initially flagged a real Open-Meteo candidate as mock because nested presentation metadata was included in risk scanning.
- Open-Meteo geocoding initially failed for natural query text containing date words; connector extraction now recognizes known Chinese city names before geocoding.
- Weather renderer initially selected the first returned record for a `明天` query; renderer now selects the relative-day record when available.

## Closeout Note

`P2-6D` real validation passed for non-streaming `/api/chat`, streaming
`/api/chat`, post-execution save, adjustment, first-level weather route, and
mock policy checks.

Three known risks are intentionally deferred and do not block entry into
`P2-7`:

1. The execution renderer is still an orchestration helper, not a formal
   first-level renderer skill. P2-7 can trigger saved second-level skills and
   reuse the current renderer output while the formal skill remains a separate
   follow-up.
2. Dialog intent is schema-backed with deterministic fallback, but it is not a
   complete LLM dialog policy. P2-7 can keep explicit confirmation gates and
   safe defaults for trigger creation and trigger control.
3. Open-Meteo weather is a local-factory real provider, not Market-governed.
   P2-7 only needs local or personal-space saved second-level skills; Market,
   identity, permission, and provider governance remain P4 work.
