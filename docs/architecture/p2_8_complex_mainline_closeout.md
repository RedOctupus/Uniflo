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

## Natural Complex Interaction Bugfix 2

P2-8 now treats wrong local or personal-space candidates as a general constraint-matching problem rather than a city or travel-specific rule. Routing attaches `constraint_match` metadata produced by an LLM-assisted structured matcher. The matcher compares the current user request with candidate definitions, manifest-derived capability metadata, and saved personal-space inputs such as `default_inputs` and `last_successful_inputs`. Its output records whether the candidate matches, confidence, matched constraints, mismatched constraints, missing constraints, and the reason.

High-confidence mismatches are demoted or withheld from direct confirmation and cannot be marked as coverage-sufficient. This applies to any explicit conflict in task object, business domain, location, time, resource, entity, or saved-input constraints. The implementation does not special-case Hangzhou, Shanghai, tourism, landmarks, a fixed prompt, a fixed skill id, or a fixed asset id.

Candidate confirmation also recognizes natural mismatch feedback. If the user says the candidate is wrong, not the requested object, or asks to continue with a corrected target, `/api/chat` starts the same P2-5 fallback continuation instead of repeating confirmation for the mismatched candidate. Plain cancellation still cancels.

Natural input normalization now maps common date/time ranges, destinations, and people/party descriptions into compatible field aliases such as `dates`, `trip_dates`, `travel_dates`, `date_range`, `travelers`, `people`, `party`, `city`, `destination`, and `location`. If auto-compose has already produced a candidate but validation fails only because required user inputs are missing, chat moves into input completion pending and resumes after the user supplies natural-language values.

The P2-8 renderer remains an orchestration-level minimum renderer, not the formal P2-10 first-level renderer skill. It now aggregates multi-first-level execution results so supporting data such as weather does not hide the main complex business result. For travel requests this means itinerary, hotel, food, and route output is visible; for non-travel workflows this can include agenda, risk, task, and schedule summaries when those are present in execution evidence.

## Boundary

P2-8 does not implement P3 memory, recommendation, learning, formal dialog policy, or dynamic orchestration. It does not implement Market, Store, login, identity, permission governance, remote second-level skill retrieval, distributed scheduler workers, or a formal first-level renderer skill.

## Follow-ups

Remaining non-P2 items stay in follow-up tracks:

- P2-9: fuller dialog intent policy and multi-intent conversation governance.
- P2-10: formal first-level result renderer skill.
- P3: memory, recommendation, learning, and broader recovery.
- P4: identity, permissions, Market, provider governance, and remote distribution.
