# P2-9 Mainline Reliability Closeout

P2-9 closes the reliability gaps found during P2-8 real complex mainline validation. The slice does not expand the capability boundary; it makes existing P2 main routes honest about provider evidence, pending continuation, trigger execution status, inherited inputs, and unsupported complex tasks.

## Closed Guarantees

- Real-mode first-level and second-level routes reject mock, demo, placeholder, provider-error, and empty provider-backed output as success.
- Weather data requests route through the real Open-Meteo provider path unless explicit development mock usage is requested.
- Skill execution now has a generic LLM input normalization layer before tool invocation. It converts natural-language user inputs into tool-consumable arguments based on the tool args, skill context, and current user inputs, so provider-specific city/name aliases do not have to be hard-coded per installed skill.
- Vague arrangement requests create persistent clarification pending state, and user follow-up continues the original mainline instead of falling back to generic chat.
- Trigger creation inherits saved asset `default_inputs` and `last_successful_inputs`; control phrases such as daily update requests do not pollute business `query`.
- Trigger manual fire and due runs classify downstream second-level, first-level, provider, empty-result, and partial failures instead of reporting wrapper success.
- Unsupported non-tourism complex tasks return structured `FIRST_LEVEL_ACQUISITION_FAILED` recovery information rather than unrelated tourism/weather candidates or mock success.

## Validation

The P2-9 validation report is recorded in `specs/023-p2-mainline-reliability-closeout/validation-report.md`. Real validation used the local API with `.env`, real LLM classification, Open-Meteo weather data, and the local preset `skills/default/meituan-travel`.

Temporary validation assets, triggers, and generated second-level skill directories were deleted after validation. No `.env`, logs, runtime workspace artifacts, or generated mock skills are part of the committed slice.

## Deferred Work

P2-9 intentionally does not implement remote skill install/dependency closeout, second-level dataflow linking, full LLM dialog policy, formal first-level renderer skill, memory, recommendation, learning, identity, permissions, or Market governance. Those remain in P2-10 through P2-13 and P3/P4 as tracked in `docs/feature_requirements`.
