# P2-8 Complex Mainline Closeout

## Status

Implemented as the P2 closeout slice for complex reusable natural-language mainline tasks.

## What Changed

P2-8 closes gaps that appeared when a user asks for a realistic multi-capability task without using internal terms such as skill, first-level skill, second-level skill, remote, or orchestration.

The representative request is a Shanghai family trip plan that needs local-life/travel data, weather, and itinerary/route planning. The system now treats this as a complex reusable task, not pure chat and not a single weather query.

## Mainline Behavior

1. Natural-language routing normalizes complex requests into required capability areas.
2. Local second-level candidates are scored by covered and missing capability areas, not only keyword overlap.
3. A weather-only candidate is marked coverage-insufficient for trip planning and presents missing local-life/travel and route-planning areas.
4. If the user rejects an insufficient candidate and asks to continue, `/api/chat` keeps the session and starts P2-5 auto-compose fallback.
5. Complex fallback allows up to three explicit sequential first-level skill refs.
6. Auto-compose still stays inside P2: it produces fixed sequential refs and does not introduce P3 dynamic orchestration.
7. Remote first-level confirmation can pause the whole auto-compose flow. Confirmation resumes the pending acquisition request, then continues the remaining needs, assembly, validation, candidate confirmation, and execution.
8. Rejection or semantic verification failure produces structured failure and does not report success.

## Capability Matching

First-level acquisition now expands natural travel and local-life wording such as hotel, accommodation, restaurant, food, attraction, ticket, route, itinerary, and travel recommendation into semantic platform/category/capability signals.

Local matching ranks runnable skills by manifest capabilities, domains, resources, intents, platform/category, description, source metadata, and tags. In the current repository this should prefer the default Meituan-style local-life/travel skill for hotel/food/attraction/ticket needs, but the implementation does not hardcode that skill id.

## Provider And Usability Boundaries

Remote command skills are attributed as remote command/provider skills instead of defaulting to `adapter_name=mock`.

Remote usability verification now requires output relevance when the validation input has key terms or location constraints. A Shanghai validation input with London-only or placeholder/help output fails semantic verification.

Mock/demo providers remain allowed only as explicit development artifacts and must not be counted as real validation success.

## Data Source Parameterization

Meituan-style data source execution resolves city/location from execution inputs, validation inputs, constraints, or query text before using adapter defaults. A Shanghai query is not overridden by a weak Beijing default adapter config.

The city resolution helper is generic to connector execution and is not tied to a single skill id.

## Trigger Regression

P2-7 trigger clarification, confirmation, daily trigger creation, and manual fire continue to use saved personal-space second-level assets. If an underlying provider later fails semantic verification or execution, the trigger path records structured failure rather than presenting fake success.

## Trigger Input Inheritance Closeout

P2-8 closeout now preserves confirmed execution inputs when a complex second-level skill is saved into personal space. Saved assets carry `default_inputs` and `last_successful_inputs`, populated from the same confirmed inputs used for the successful second-level execution. This includes trip-planning constraints such as `trip_dates`, `city`, `destination`, and the original reusable `query`.

When `/api/chat` proposes a P2-7 trigger for a saved asset, it builds the trigger `input_values` from the asset defaults first, then overlays the most recent successful inputs, then applies explicit business-input overrides from the user's trigger request. A pure scheduling phrase such as "每天早上 8 点更新" does not replace the saved trip query or drop `trip_dates`.

Trigger confirmation displays the final `input_values` that will be persisted. Manual fire and due-trigger execution continue to use the trigger's stored `input_values`; if an asset still lacks a required input, the execution path records a structured failure instead of fabricating parameters.

## Boundary

P2-8 does not implement P3 memory, recommendation, learning, formal dialog policy, or dynamic orchestration. It does not implement Market, Store, login, identity, permission governance, remote second-level skill retrieval, distributed scheduler workers, or a formal first-level renderer skill.

## Follow-ups

Remaining non-P2 items stay in follow-up tracks:

- P2-9: fuller dialog intent policy and multi-intent conversation governance.
- P2-10: formal first-level result renderer skill.
- P3: memory, recommendation, learning, and broader recovery.
- P4: identity, permissions, Market, provider governance, and remote distribution.
