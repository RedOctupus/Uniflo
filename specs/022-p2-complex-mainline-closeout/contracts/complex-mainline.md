# Contract: P2-8 Complex Mainline

## Natural-Language Candidate Coverage

Route candidates include coverage metadata:

```json
{
  "candidate_id": "sls_...",
  "score": 0.44,
  "capability_coverage": {
    "required_capability_areas": ["local_life_travel_data", "weather_forecast", "itinerary_route_planning"],
    "covered_capability_areas": ["weather_forecast"],
    "missing_capability_areas": ["local_life_travel_data", "itinerary_route_planning"],
    "coverage_sufficient": false,
    "coverage_reason": "Covers weather but misses local travel data and itinerary planning."
  },
  "presentation": {
    "coverage_sufficient": false,
    "covered_capability_areas": ["weather_forecast"],
    "missing_capability_areas": ["local_life_travel_data", "itinerary_route_planning"]
  }
}
```

Coverage-insufficient candidates may be shown as partial context, but they must not be treated as a complete solution for the complex request.

## Auto-Compose Continuation Pending State

`/api/chat` stores an auto-compose continuation when first-level acquisition returns remote or dependency confirmation:

```json
{
  "state_type": "auto_compose_remote_confirmation",
  "original_user_input": "我下周末想带孩子去上海玩两天...",
  "metadata": {
    "auto_compose_continuation": {
      "request": {"user_need": "...", "max_first_level_skills": 3},
      "plan": {"first_level_needs": []},
      "acquisition_results": [],
      "current_need_index": 1,
      "pending_acquisition_request": {},
      "pending_acquisition_status": "remote_confirmation_required"
    }
  }
}
```

After user confirmation, chat resumes the same continuation and eventually returns either a candidate confirmation state or a structured failure.

## Provider Evidence

Candidate, acquisition, and execution metadata include provider evidence:

```json
{
  "provider": "open_meteo",
  "source_type": "local_factory",
  "source_ref": "weather_forecast",
  "adapter_name": "open_meteo",
  "is_mock_or_demo": false,
  "semantic_verification_status": "completed",
  "semantic_blocked_reason": ""
}
```

Remote command skills must use remote/source attribution and must not be reported as `adapter_name=mock` unless the skill is explicitly mock/demo.

## Data Source Constraint Propagation

Data-source execution resolves adapter config in this precedence:

1. execution inputs such as `city` or `location`
2. validation inputs
3. normalized constraints
4. query text extraction
5. preset adapter defaults

A query containing Shanghai/上海 must not execute with Beijing/北京 unless the user explicitly set Beijing.
