# Validation Report: P2-11 LLM-Agent Dialog + Tool Argument Policy

Date: 2026-04-26
Branch: `025-llm-agent-policy`

## Closeout Scope

This closeout removed the residual `/api/chat` weather-specific first-level shortcut. After the closeout, first-level weather, local-life, default local Skills, remote candidates, and create-fallback acquisitions all enter the same path:

1. natural-language route decision;
2. LLM-agent policy argument normalization or honest fallback evidence;
3. P2-2 `acquire_first_level_skill()`;
4. runnable Skill execution through `SkillEngineExecuteTool`;
5. provider/tool guardrail checks;
6. structured rendering and audit metadata.

Open-Meteo remains a provider-backed local Skill/source. It is not a chat-service branch. `skills/default/meituan-travel` remains a preset Skill and is reached only through registry/acquisition data.

## Closeout Continuation Blockers

Clean-environment validation after the first closeout exposed two blockers:

1. **Clean-env weather local hit**: after removing validation-created `skills/user/weather_forecast_controlled-weather-forecast-skill`, `查一下上海明天天气` could enter remote `weather-forecast` install confirmation because there was no stable default weather Skill.
2. **Recoverable auto-compose failure**: a complex Suzhou family-trip request could return terminal `FIRST_LEVEL_ACQUISITION_FAILED` with no pending state because routing converted P2-5 failures into route failures and dropped full `plan/acquisition_results`.

Fixes:

- Added `skills/default/open-meteo-weather`, a stable provider-backed default Skill using `data_ingest_fetch` with `adapter_name=open_meteo`.
- Preserved `SecondLevelAutoCompositionFailure` as `NaturalLanguageRouteResult.fallback_result` and routed failed fallback results back through `/api/chat` recovery handling.
- Hardened missing-capability evidence construction for partial P2-5 failure payloads.

## Phase 10 Closeout Continuation Blockers

Subsequent closeout review identified three remaining P2-11 blockers:

1. **Remote SkillsMP placeholder mapping**: remote command Skills could keep `LOCATION`/`City, State` unresolved or substitute an entire natural-language request into a location slot.
2. **Route boundary**: one-shot local-life retrieval with multiple filters could be misclassified as `second_level_route` and enter auto-compose.
3. **Real recoverable pending proof**: `auto_compose_capability_choice` was automated-test covered, but still needed real missing-capability validation.

Fixes:

- Added a command-placeholder policy step before remote command verification, with selected command template, detected placeholders, mapped inputs, policy evidence, and whole-query location blocking recorded in remote install evidence.
- Added generic first-level sufficiency route correction using local first-level capability summaries and one-shot retrieval signals, with `route_correction_reason` and `first_level_sufficient=true` metadata.
- Extended real validation requirements to cover remote-only SkillsMP mapping and a real missing-capability continuation scenario.

## Automated Validation

Required closeout commands:

```bash
.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q
# 59 passed

.venv/bin/pytest tests/service/test_data_ingest_fetch_tool.py tests/service/test_skill_runtime_input_normalization.py -q
# 8 passed

.venv/bin/pytest tests/data_ingest/test_service.py -q
# 11 passed

.venv/bin/pytest tests/skill_library/test_skill_acquisition.py -q
# 45 passed

.venv/bin/pytest tests/skill_library/test_auto_composition.py -q
# 12 passed

.venv/bin/pytest tests/skill_library/test_natural_language_routing.py tests/skill_library/test_second_level_skill.py -q
# 30 passed

.venv/bin/pytest tests/task_triggers tests/service/test_task_trigger_api.py tests/personal_space -q
# 28 passed

.venv/bin/pytest tests/service/test_api_startup_import.py -q
# 3 passed
```

Final `git diff --check` is recorded in the commit checklist.

Phase 10 targeted pre-validation:

```bash
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py -q
# 45 passed

.venv/bin/pytest tests/skill_library/test_natural_language_routing.py -q
# 23 passed

.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q
# 59 passed
```

Phase 11 final validation:

```bash
.venv/bin/pytest tests/skill_library/test_skill_acquisition.py -q
# 45 passed

.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py tests/skill_library/test_natural_language_routing.py -q
# 82 passed

.venv/bin/pytest tests/service/test_data_ingest_fetch_tool.py tests/service/test_skill_runtime_input_normalization.py -q
# 8 passed

.venv/bin/pytest tests/data_ingest/test_service.py -q
# 11 passed

.venv/bin/pytest tests/service/test_api_startup_import.py -q
# 3 passed

git diff --check
# passed
```

## Real Validation

API was started with real `.env`, real LLM, real provider/network:

```bash
set -a
source .env
set +a
PYTHONPATH=. .venv/bin/python apps/api/main.py --host 127.0.0.1 --port 8002
```

Port `8001` was already occupied during the continuation run, so the validation server used `8002`. All requests still exercised `/api/chat`.

### A. Chat-only

Input: `你好，用一句话说明你能帮我做什么。`

Result: `status=success`, no Skill execution. Response did not identify as OpenManus. Metadata included `policy_evidence.policy_source=deterministic_guardrail`, `normalized_inputs.route_type=chat_only`, `fallback_reason=chat_only_agent_path`.

Conclusion: passed.

### B. First-level Weather

Input: `查一下上海明天天气`

Continuation result: `status=success`, `route_type=first_level_route`, no `remote_confirmation`. Acquisition returned `local_hit` for the stable default/provider-backed local source `skills/default/open-meteo-weather`. Execution ran `SkillEngineExecuteTool` with `data_ingest_fetch` and returned real Open-Meteo records for Shanghai.

Evidence summary:

- `acquisition.status=local_hit`
- `acquisition.skill_id=skills/default/open-meteo-weather`
- `manifest.source_type=local_default`
- `execution.inputs.query=查一下上海明天天气`
- `execution.report.steps[0].tool=data_ingest_fetch`
- `execution.report.steps[0].output.records` included Shanghai forecasts for 2026-04-26, 2026-04-27, and 2026-04-28 from `provider=open-meteo`
- `rendered_execution.data_source_summary=数据源：open-meteo`
- `provider_failure={}`
- `policy_evidence.policy_source=fallback` with schema mismatch fallback evidence; the fallback was not presented as LLM success.

Conclusion: passed. Weather did not bypass P2-2 acquisition/execution.

### C. First-level Local-life / Travel

Input: `帮我找北京故宫附近适合带孩子吃饭和玩的地方`

Result: `status=success`, `route_type=first_level_route`. Acquisition returned `local_hit` for `skills/default/meituan-travel`; execution ran through the generic first-level helper and returned real `mttravel` output with Meituan provider evidence.

Evidence summary:

- `acquisition.skill_id=skills/default/meituan-travel`
- `manifest.source_type=local_default`
- `execution.skill_id=skills/default/meituan-travel`
- `rendered_execution.data_source_summary=meituan`
- `provider_failure={}`
- policy argument mapping fallback recorded schema mismatch evidence rather than fabricating LLM success.

Conclusion: passed. Meituan was reached through acquisition metadata, not a chat-service special branch.

### D. Complex Second-level

Input: `我下个月想带孩子去苏州玩两天，帮我安排一个包含天气、景点门票、餐饮和住宿建议的行程。`

Result: `status=waiting_input`, `route_type=second_level_route`. The system searched the second-level path and presented an auto-composed candidate with required/covered capability areas and no missing areas for this environment.

Evidence summary:

- `pending_state=candidate_confirmation`
- `next_action=confirm_second_level_candidate`
- `candidate_presentation.source=auto_composed`
- `required_capability_areas=["local_life_travel_data","weather_forecast","itinerary_route_planning"]`
- `covered_capability_areas=["local_life_travel_data","weather_forecast","itinerary_route_planning"]`
- `missing_capability_areas=[]`
- `coverage_sufficient=true`
- `policy_evidence.policy_source=llm`

Closeout continuation behavior: if all required first-level capabilities are available, the request may proceed to candidate confirmation/parameter confirmation/execution. If any required first-level capability is missing, `FIRST_LEVEL_ACQUISITION_FAILED` now preserves the P2-5 failure as route `fallback_result` and `/api/chat` returns `pending_state=auto_compose_capability_choice` with required, covered, missing capability areas and choices to continue remote search, continue degraded, or cancel.

Conclusion: passed for real all-covered path; recoverable missing-capability path passed in automated validation.

### E. Trigger Clarification

Input: `每天早上8点帮我运行这个上海天气能力`

Result: `status=waiting_input`, `pending_state=trigger_clarification`. No trigger mutation occurred. Metadata recorded missing personal-space asset, partial normalized trigger proposal, and `policy_evidence.policy_source=deterministic_guardrail` with safety block `missing_trigger_inputs`.

Conclusion: passed.

### F. Cleanup / Pollution Check

Generated validation directories were removed:

- `skills/user/weather_forecast_controlled-weather-forecast-skill`
- `skills/second_level/sls_20929d7f18c5`
- `skills/second_level/sls_31db342ebc76`
- continuation validation `skills/second_level/sls_e93bafe4e50f`
- first-level validation report directories were not present in `git status` and no `skill_runs/` directory existed after cleanup

Continuation validation must also confirm `skills/default/open-meteo-weather` remains tracked as the stable preset capability and is not treated as validation pollution.

Post-cleanup checks:

```bash
find skills/user skills/second_level -mindepth 1 -maxdepth 2 -type d -print
# no output
```

`workspace/` and `logs/` remain ignored runtime roots and are not staged. No `.env`, generated Skill, second-level Skill, or mock/demo artifact is staged.

### G. Remote SkillsMP Placeholder Mapping

Input shape: remote-only first-level acquisition with `allow_local_search=false`, `allow_remote_search=true`, `allow_create_fallback=false`, and no manual `verification_inputs`.

User request: `Please get the weather forecast for San Diego tomorrow.`

Real SkillsMP candidates were searched with network access enabled. Several candidates failed for external quality reasons: install failure, fixed-location sample output that failed semantic verification, or missing command dependencies. The relevant command-placeholder candidate reached the new policy mapping path:

- `source_ref=https://github.com/amkessler/nicar2026_skills_in_codex_claude/tree/main/.claude/skills/weather-forecast`
- `selected_command_template=uv run python skills/weather-forecast/scripts/get_coordinates.py "City, State"`
- `detected_placeholders=["City, State"]`
- `placeholder_mapping={"location":"San Diego","city":"San Diego","date_range":"tomorrow","query":"San Diego weather forecast tomorrow"}`
- `placeholder_policy_evidence.policy_source=llm_agent`
- `selected_command=uv run python skills/weather-forecast/scripts/get_coordinates.py "San+Diego"`
- `placeholder_failure_reason=""`
- final verification status: failed with `command_not_found` because the candidate required an unavailable `uv` execution path in the installed remote Skill environment.

Conclusion: passed for the P2-11 placeholder mapping blocker. The remaining failure for this real remote candidate was a dependency/candidate execution issue, not unresolved placeholders, whole-query location misuse, semantic mismatch from mapping, or a skipped verification. No SkillsMP remote candidate was disguised as a local/default Skill and no execution verification was bypassed.

### H. Route Boundary

Input: `帮我找北京故宫附近适合带孩子吃饭和玩的地方`

Result: `status=success`, `route_type=first_level_route`, `pending_state` absent, no `candidate_confirmation`, and no generated second-level Skill.

Evidence summary:

- `classification.route_type=first_level_route`
- `classification.whether_first_level_is_enough=true`
- `classifier_source=llm`
- `acquisition.status=local_hit`
- `acquisition.skill_id=skills/default/meituan-travel`
- `manifest.source_type=local_default`
- `execution.skill_id=skills/default/meituan-travel`
- `execution.policy_evidence.policy_source=llm_agent`
- `execution.report.steps[0].tool=data_ingest_fetch`
- `rendered_execution.data_source_summary=meituan`

The LLM classifier selected first-level directly in real validation, so `route_correction_reason` was empty. Automated validation separately covers the generic correction case where the LLM initially chooses `second_level_route` and a sufficient first-level capability corrects it.

Conclusion: passed. The Beijing local-life request is no longer mis-upgraded to auto-compose and `skills/default/meituan-travel` is reached only through registry/acquisition evidence.

### I. Real Missing-Capability Recovery

Input: `我下周要准备一次产品发布会，帮我整理会议准备、任务分工和后续跟进。`

Result: `status=waiting_input`, `pending_state=auto_compose_capability_choice`.

Evidence summary:

- `recoverable_capability_gap.required_capability_areas=["Non-tourism planning requires first-level capabilities that are not currently available."]`
- `covered_capability_areas=[]`
- `missing_capability_areas=["Non-tourism planning requires first-level capabilities that are not currently available."]`
- `missing_acquisition_evidence[0].capability_area` matched the missing capability area
- `missing_acquisition_evidence[0].acquisition_status=not_started`
- `choices=["continue_remote_search","continue_degraded","cancel"]`
- `can_continue_remote_search=true`
- `can_continue_degraded=false`
- `policy_evidence.policy_source=deterministic_guardrail`
- `policy_evidence.fallback_reason=route_auto_compose_fallback_failed`
- `safety_blocks[0].code=missing_first_level_capability`

Continuation input: `继续远程搜索缺失能力`

Continuation result: still `status=waiting_input`, `pending_state=auto_compose_capability_choice`, with preserved required/covered/missing capability metadata and remote-search acquisition evidence. The system did not collapse to terminal `status=failed` with `pending_state=null`.

Conclusion: passed. A real missing-capability request now enters recoverable pending and a continuation choice keeps state instead of losing the recovery path.

### J. Phase 10 Regression Checks

Weather input: `查一下上海明天天气`

- `status=success`
- `route_type=first_level_route`
- `acquisition.status=local_hit`
- `acquisition.skill_id=skills/default/open-meteo-weather`
- generic execution used `data_ingest_fetch`
- records contained real Shanghai Open-Meteo forecasts for 2026-04-26 through 2026-04-28
- no `remote_confirmation`

Trigger input: `每天早上8点帮我运行这个上海天气能力`

- `status=waiting_input`
- `pending_state=trigger_clarification`
- missing input: personal-space capability to run
- no trigger mutation before confirmation
- `policy_evidence.policy_source=deterministic_guardrail`

Chat-only input: `你好，用一句话说明你能帮我做什么。`

- `status=success`
- no Skill execution
- no OpenManus self-identification
- `policy_evidence.normalized_inputs.route_type=chat_only`

Cleanup:

```bash
find skills/user skills/second_level -mindepth 1 -maxdepth 2 -type d -print
# no output
```

No `.env`, logs, generated remote/user Skill, generated second-level Skill, or runtime artifacts were staged. `skills/default/open-meteo-weather` remains the checked-in stable default capability and is not validation pollution.

Overall Phase 10 conclusion: remote placeholder mapping, first-level route boundary, and real missing-capability recovery all passed. No P2-11 blocker remains from this continuation.

## Phase 11 Final Closeout: Remote SkillsMP LLM-Agent Placeholder Mapping

### Blocker

Final review found that the remote SkillsMP command placeholder path could still pass automated checks while real validation evidence was not strong enough: the prompt contained a San Diego-specific example and the report only documented San Diego. The final blocker is closed only when real remote-only validation with no manual `verification_inputs` shows a non-San Diego location mapped by `placeholder_policy_evidence.policy_source=llm_agent`.

### Fix Summary

- Removed the concrete San Diego command-placeholder example from `LLMAgentPolicyService`.
- Replaced it with an abstract JSON contract for `PolicyTask.COMMAND_PLACEHOLDERS`.
- Hardened test fake and legacy `args` payload handling so valid source evidence is preserved instead of overwritten.
- Added parser compatibility for `policy_source`, `parameters`, and `inputs` style payloads.
- Added a guardrail that blocks fallback/low-confidence placeholder mapping when no explicit placeholder inputs were supplied, preventing seeded rule extraction from masquerading as LLM-agent mapping.
- Kept execution verification active: unresolved placeholders, whole-query location mapping, command-not-found, dependency failures, semantic mismatch, and mock/demo output still block success.

### Automated Evidence

Final closeout tests added/updated:

- Non-San Diego remote placeholder mapping without manual `verification_inputs` uses Tokyo and returns `policy_source=llm_agent`.
- Multiple placeholder syntaxes map Paris through legacy-compatible `args`: `City, State`, `<location>`, `[city]`, and `{{location}}`.
- Query placeholder mapping uses a concise Singapore query and does not put control wording into the command.
- Low-confidence mapping without explicit placeholder inputs blocks before execution with `placeholder_policy_unavailable`.
- Whole-query location mapping remains blocked.

### Real Remote SkillsMP Validation

Run shape:

- real `.env`
- real LLM
- real SkillsMP/network
- `allow_local_search=false`
- `allow_remote_search=true`
- `allow_create_fallback=false`
- no manual `verification_inputs`
- locations: Tokyo and Paris

Candidate search and broad probe:

- SkillsMP search returned real weather candidates including `livid/display`, `LocalClaw weather.forecast`, `openclaw weather-forecast`, `amkessler weather-forecast`, `9mtm weather`, `ponybunny weather`, `dalehurley get-weather-forecast`, and others.
- Several candidates failed before placeholder mapping because they had no safe command, failed import/install, or were semantically mismatched.
- A real SkillsMP command candidate exposed the final parser issue: `https://github.com/ponybunny-ai/ponybunny/tree/main/skills/weather` returned `selected_command_template=curl -s "wttr.in/Location?format=3"`. Before the alias fix, LLM output was degraded to fallback because `Location` was treated as a schema mismatch.

Final real pass:

- `source_ref=https://github.com/ponybunny-ai/ponybunny/tree/main/skills/weather`
- location: Paris
- request: `Please get tomorrow weather forecast for Paris.`
- `selected_command_template=curl -s "wttr.in/Location?format=3"`
- `detected_placeholders=[{"raw":"Location","label":"Location","concept":"location","style":"doc_text"}]`
- `placeholder_mapping={"query":"Please get tomorrow weather forecast for Paris.","city":"Paris","date_range":"tomorrow","location":"Paris"}`
- `placeholder_policy_evidence.policy_source=llm_agent`
- `placeholder_policy_evidence.model_provider=uniflo/llm-agent-default`
- `placeholder_policy_evidence.confidence=1.0`
- `placeholder_policy_evidence.normalized_inputs={"location":"Paris"}`
- `placeholder_failure_reason=""`
- final `selected_command=curl -s "wttr.in/Paris?format=3"`
- `execution_status=completed`
- `execution_verified=true`
- output included `paris: ...`

Tokyo was also attempted against the same real SkillsMP source and failed with `skills_add_failed` before placeholder evidence, which is an external candidate/install outcome and not the final blocker. Paris satisfied the non-San Diego acceptance criteria.

Conclusion: passed. Remote command placeholder mapping now has real non-San Diego SkillsMP evidence with `policy_source=llm_agent`, short location mapping, resolved placeholder, no whole-query location, empty `placeholder_failure_reason`, and normal execution verification.

### Phase 11 Regression Checks

Weather input: `查一下上海明天天气`

- `status=success`
- `route_type=first_level_route`
- `acquisition.status=local_hit`
- `acquisition.skill_id=skills/default/open-meteo-weather`
- generic execution used `data_ingest_fetch`
- real Open-Meteo Shanghai forecast records returned
- no `remote_confirmation`

Local-life input: `帮我找北京故宫附近适合带孩子吃饭和玩的地方`

- `status=success`
- `route_type=first_level_route`
- `acquisition.status=local_hit`
- `acquisition.skill_id=skills/default/meituan-travel`
- `execution.policy_evidence.policy_source=llm_agent`
- no second-level candidate was generated

Missing-capability input: `我下周要准备一次产品发布会，帮我整理会议准备、任务分工和后续跟进。`

- `status=waiting_input`
- `pending_state=auto_compose_capability_choice`
- required/covered/missing capability areas were present
- not terminal `failed` with null pending

Trigger input: `每天早上8点帮我运行这个上海天气能力`

- `status=waiting_input`
- `pending_state=trigger_clarification`
- no trigger mutation before confirmation

Chat-only input: `你好，用一句话说明你能帮我做什么。`

- `status=success`
- no Skill execution
- no OpenManus self-identification
- `policy_evidence.normalized_inputs.route_type=chat_only`

Cleanup:

```bash
find skills/user skills/second_level -mindepth 1 -maxdepth 2 -type d -print
# no output after removing:
# skills/user/weather_forecast_display
# skills/user/weather_forecast_weather
# skills/user/weather_forecast_neomind-extension
```

No `.env`, logs, generated remote/user Skill, generated second-level Skill, `skill_runs`, temporary script, or runtime artifact is staged.

Overall Phase 11 conclusion: passed. No P2-11 remote placeholder blocker remains.

## Residual Scope

- Formal first-level renderer Skill remains P2-13, not part of this closeout.
- P2-12 dataflow linkage remains out of scope.
- Memory, recommendation, learning, Market, identity, and permission remain P3/P4 scope.
- Provider connector safety checks remain guardrails and are not treated as intent-understanding business logic.

## Phase 12 Closeout Continuation Validation

Date: 2026-04-26
Server: real `.env`, real LLM, real network/providers, `/api/chat` on `127.0.0.1:8001`.

### Automated Validation

Passed in this continuation run:

```bash
.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py -q
# 61 passed

.venv/bin/pytest tests/service/test_data_ingest_fetch_tool.py -q
# 7 passed

.venv/bin/pytest tests/service/test_skill_runtime_input_normalization.py -q
# 2 passed

.venv/bin/pytest tests/data_ingest/test_service.py -q
# 10 passed

.venv/bin/pytest tests/skill_library/test_skill_acquisition.py -q
# 45 passed

.venv/bin/pytest tests/skill_library/test_auto_composition.py -q
# 12 passed

.venv/bin/pytest tests/skill_library/test_natural_language_routing.py -q
# 24 passed

.venv/bin/pytest tests/skill_library/test_second_level_skill.py -q
# 7 passed

.venv/bin/pytest tests/task_triggers tests/service/test_task_trigger_api.py -q
# 17 passed

.venv/bin/pytest tests/personal_space -q
# 11 passed

.venv/bin/pytest tests/service/test_api_startup_import.py -q
# 3 passed

git diff --check
# passed
```

### A. 一级天气路径

Input: `查一下天津明天天气`

- API output: `status=success`, readable weather answer for `天津市 2026-04-27`.
- `route_type=first_level_route`
- `classifier_source=llm`
- `policy_source=llm_agent`
- skill id: `skills/default/open-meteo-weather`
- provider evidence: real `data_ingest_fetch` through Open-Meteo records, no mock/demo success.
- resolver evidence: `geo_coordinates`, canonical place `天津市`, latitude `39.3032619`, longitude `117.4163641`, timezone `auto`, source `nominatim`.
- field evidence: LLM-agent produced `query`, `city=天津`, `target_date=2026-04-27`.

Conclusion: passed.

### B. 复杂旅游二级路径

Input: `我5月2日到5月3日想带孩子去天津玩两天，帮我安排住宿、吃饭、景点和天气注意事项。`

- API output: `status=waiting_input`, `route_type=second_level_route`, `pending_state=candidate_confirmation`.
- Candidate presentation included capability explanation, required inputs, expected output, covered areas, missing areas, and risks.
- Confirmation input: `这个方案方向可以，请继续。`
- Parameter confirmation preserved the original business query and set `ignored_reply_as_dialog_intent=true`; the confirmation text was not appended to the business query.
- Execution confirmation input: `确认执行`
- Execution did not terminal fail. After generic timeout, API returned `pending_state=execution_recovery_choice` with options `wait`, `retry`, `switch_capability`, `remote_search`, `degrade_continue`, `cancel`.
- Failure evidence: `failure_type=provider_timeout`, `error_code=second_level_execution_timeout`, message `二级能力执行超过 90 秒仍未完成。`

Conclusion: partial pass. Routing, candidate confirmation, parameter contamination prevention, timeout policy, readable failure, and recoverable pending passed. Full post-execution review did not occur because the real second-level provider chain timed out.

### C. 保存与触发

Blocker: not completed in this continuation run because scenario B did not reach successful `post_execution_review`. No personal-space asset or trigger was created from a successful complex travel execution. This item must remain blocked until the real complex chain completes or a user-approved recovery path produces a valid non-fake result.

### D. 非旅游复杂需求

Input: `我下周要准备一次产品发布会，帮我整理任务清单、时间安排、物料准备和风险提醒。`

- API output: `status=waiting_input`
- `pending_state=auto_compose_capability_choice`
- Required/covered/missing capability areas were present.
- No tourism/weather/meituan candidate was recommended.
- No mock/demo success was returned.

Conclusion: passed.

### E. 远程 SkillsMP 路径回归

Input: `生成 https://example.com 的二维码` followed by `继续远程查找缺失能力`.

- API output entered `auto_compose_remote_confirmation`.
- Remote candidate source: `skillsmp`
- Candidate shown before install: `web-search`
- No download/install occurred before confirmation.

Confirmation input: `确认安装并验证`

- API returned recoverable `auto_compose_capability_choice`.
- Remote install evidence recorded `remote_install_failed`.
- Failure reason: remote installation did not produce a runnable local skill.
- The system did not convert the remote failure into a local/default success and did not skip verification.

Conclusion: passed for remote confirmation and honest recoverable failure behavior. The external candidate was not suitable/runnable for the requested QR capability.

### F. Cleanup

No `.env`, logs, `workspace/skill_runs`, generated user skill, generated remote skill, or generated second-level skill is staged. Runtime artifacts created during validation remain under ignored runtime roots and must be cleaned before a completion commit.

### Static Hard-Ban Scan

Command:

```bash
rg -n "天津|上海|北京|天气|旅游|酒店|餐厅|景点|明天|后天|周末|下周|继续|重新|不够|缺少|not this|open_meteo|meituan|skillsmp|if .*skill_id|if .*provider|if .*city|query contains" modules/orchestration/api/chat_service.py modules/skill_lifecycle/skill_registry/natural_language_routing_service.py modules/data_ingest/core/connectors.py modules/orchestration/skill_runtime -g '*.py'
```

Blocker: the scan still reports hardcoded trigger parsing terms in `chat_service.py` and provider/fixture strings in `data_ingest/core/connectors.py`. Main route policy and main skill argument generation no longer use city/business keyword parsing for P2-11 routing, but the repository still does not satisfy the user's strict hard-ban scan. This must remain blocked until the residual trigger parsing and provider fixture/static-data occurrences are either removed, moved to contract/config/test fixtures, or documented as non-decision provider adapter data with a narrower accepted scan.

### Phase 12 Conclusion

Blocked. Automated tests pass and the key P2-11 route/argument/recovery fixes are working through `/api/chat`, but final completion conditions are not met because:

- scenario C could not run after a successful complex execution;
- the strict hard-ban scan still has residual matches;
- cleanup/report/commit cannot be finalized as complete.

## Phase 12 Follow-up After Contract Generalization Review

Date: 2026-04-26

Additional implementation work completed after review:

- Removed the chat-service hardcoded provider passthrough field tuple and replaced it with fields derived from `input_schema`, `provider_config_schema.fields`, resolver `target_fields`, and policy allowed fields.
- Removed Meituan preset business city defaults from `skill.json` and `adapter_config.json`; only technical timeout remains.
- Added step-level `provider_config_schema` propagation so SkillEngine/tool normalization can require provider inputs from the skill contract rather than chat-service field lists.
- Added provider output date coverage blocking in `data_ingest_fetch` and first-level rendering guardrails.
- Added generic dialog mutation alias normalization so internal mutation labels map back to allowed actions without relaxing allowed-action gates.

Automated validation rerun:

```bash
.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py tests/service/test_skill_runtime_input_normalization.py tests/service/test_data_ingest_fetch_tool.py -q
# 72 passed

.venv/bin/pytest tests/skill_library/test_natural_language_routing.py tests/skill_library/test_skill_acquisition.py tests/skill_library/test_auto_composition.py tests/skill_library/test_second_level_skill.py -q
# 88 passed

git diff --check
# passed
```

Real validation evidence:

- A `查一下天津明天天气` passed with `route_type=first_level_route`, real Open-Meteo provider output, resolver evidence for `天津市`, and `target_date=2026-04-27`.
- B clean rerun after deleting old second-level validation artifacts produced an auto-composed candidate with `covered_capability_areas=["hotel","food","attraction","forecast"]` and `missing_capability_areas=[]`.
- B continuation preserved the original business query when the user replied `这个方案方向可以，请继续。`; the confirmation text did not pollute `query`.
- B execution reached `post_execution_review` and Meituan command evidence used `["mttravel","天津", <original query>]`, proving the previous default Beijing pollution was removed.

Remaining blocker:

## Phase 12 Contract-Driven Runtime Follow-up

Date: 2026-04-26

Implementation updates:

- Added schema-driven contract helpers for arbitrary field names, nested paths, required alternatives, provider mappings, and output coverage checks.
- Added contract-declared HTTP provider execution support in the connector base path. The runtime reads method, URL, params, response record mapping, timeout, and output verification from the active provider contract.
- Updated Open-Meteo default Skill contract to declare `required_one_of` alternatives for single date or range, provider mappings to `start_date`/`end_date`, HTTP execution mapping, and output coverage verification.
- Normalized non-numeric LLM confidence labels such as `high` into numeric confidence before schema validation.
- Made LLM-agent policy timeout configurable via `UNIFLO_LLM_AGENT_POLICY_TIMEOUT_SECONDS`, defaulting to 45 seconds in one central policy location.
- Raised Open-Meteo Skill execution timeout to 90 seconds through `execution_policy.timeout_seconds`; provider HTTP timeout remains contract-declared at 30 seconds.

Automated validation:

```bash
.venv/bin/pytest tests/service/test_skill_runtime_input_normalization.py -q
# 4 passed

.venv/bin/pytest tests/service/test_data_ingest_fetch_tool.py -q
# 9 passed

.venv/bin/pytest tests/data_ingest/test_service.py -q
# 11 passed

.venv/bin/pytest tests/service/test_chat_natural_language_continuation.py tests/service/test_data_ingest_fetch_tool.py tests/service/test_skill_runtime_input_normalization.py -q
# 75 passed

.venv/bin/pytest tests/skill_library/test_natural_language_routing.py tests/skill_library/test_skill_acquisition.py tests/skill_library/test_auto_composition.py tests/skill_library/test_second_level_skill.py -q
# 88 passed
```

Real validation: A date-range first-level weather

Input: `查一下天津5月2日到5月3日天气`

- Status: `success`
- Route: `first_level_route`
- Skill: `skills/default/open-meteo-weather`
- Policy source: `llm_agent`
- Normalized inputs: `location=Tianjin`, `date_range.start=2026-05-02`, `date_range.end=2026-05-03`
- Provider config: `start_date=2026-05-02`, `end_date=2026-05-03`, `location=天津市`, `latitude=39.14222`, `longitude=117.17667`, `timezone=Asia/Shanghai`
- Resolver evidence: `geo_coordinates`, source `open_meteo_geocoding`, confidence `0.9`
- Provider records: two real Open-Meteo records, dates `2026-05-02` and `2026-05-03`
- User-visible output: includes both `天津市 2026-05-02` and `天津市 2026-05-03`
- Timeout evidence: skill execution timeout `90.0`, source `skill_manifest_execution_policy`; provider HTTP timeout remains contract-declared `30.0`

Conclusion: A date-range blocker is fixed for the real provider path. P2-11 closeout is still not complete until B-E, cleanup, hard-ban scan, mock/demo scan, and full final validation all pass.

- B execution still displayed Open-Meteo records for `2026-04-26` through `2026-04-28` while the user requested `2026-05-02` through `2026-05-03`. This is now covered by stricter tool-level policy blocking for missing required provider inputs, but it was not rerun to a passing or structured partial state after the final tool-level blocking patch. Therefore C save + trigger + manual fire was not executed and final completion is still blocked.

Cleanup:

- Removed validation-created second-level skills `sls_884719a04ea9`, `sls_158b8a73adec`, and `sls_c0da132f6c81`.
- API server was stopped after validation.

Conclusion: still blocked. Do not commit until B is rerun after the final `data_ingest_fetch` blocking change and either reaches correct post-execution review with date coverage or returns a structured partial/unsupported recovery state. Scenario C must then be rerun from that valid state.
