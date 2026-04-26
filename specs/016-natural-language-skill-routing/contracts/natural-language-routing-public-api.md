# Contract: Natural-language Routing Public API

## Public Python API

```python
async def route_natural_language_interaction(
    request: NaturalLanguageRouteRequest | dict[str, Any],
) -> NaturalLanguageRouteResult | NaturalLanguageRouteFailure:
    ...
```

Rules:

- The public API delegates to the skill-lifecycle routing service.
- It must not own personal-space storage, second-level definition execution, P2-5 composition logic, or API formatting.
- Failures return `NaturalLanguageRouteFailure`.

## Runtime Tool

Tool name: `natural_language_interaction_route`

Required input:

- `user_input`
- `user_id`

Optional input:

- `candidate_limit`
- `min_candidate_score`
- `allow_auto_compose_fallback`
- `auto_compose_validation_inputs`
- `source_run_id`

Output:

- JSON serialization of `NaturalLanguageRouteResult` or `NaturalLanguageRouteFailure`.

## HTTP API

Endpoint: `POST /api/interaction/route`

Request body: same fields as `NaturalLanguageRouteRequest`.

Success response:

- `NaturalLanguageRouteResult` JSON.

Failure response:

- `NaturalLanguageRouteFailure` JSON in an HTTP error detail or direct failed payload.

Adapter rule:

- The route must delegate to `modules.skill_lifecycle.public_api.route_natural_language_interaction`.

## Main Agent Tool Collection

The main `Manus`/`UniFlo` visible tool collection must include `natural_language_interaction_route` along with existing skill tools. Prompt guidance must tell the agent to use this route for complex reusable natural-language tasks before asking the user to say skill terminology.
