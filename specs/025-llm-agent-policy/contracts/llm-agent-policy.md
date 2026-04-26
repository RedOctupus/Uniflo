# Contract: LLM-Agent Dialog + Tool Argument Policy

## Public Metadata Contract

Every migrated caller that uses policy decisions should expose bounded metadata under a `policy_evidence` or caller-specific evidence field:

```json
{
  "policy_source": "llm_agent",
  "model_provider": "deepseek/default",
  "confidence": 0.86,
  "allowed_action": "confirm_execution",
  "next_mutation": "execute_second_level_skill",
  "risk": "high",
  "normalized_inputs": {
    "query": "Shanghai weather tomorrow",
    "city": "Shanghai",
    "date_range": "tomorrow"
  },
  "field_sources": [
    {
      "field": "city",
      "source_type": "user_text",
      "source_text_excerpt": "Shanghai weather tomorrow",
      "confidence": 0.9
    }
  ],
  "schema_errors": [],
  "fallback_reason": "",
  "safety_blocks": []
}
```

User-facing content may summarize the decision, but should not dump full internal JSON.

## Dialog Policy Contract

Inputs:

- current user text
- original user request when available
- current pending state
- allowed actions for that state
- known inputs and missing inputs
- candidate, remote/dependency, trigger, or post-execution context

Output:

```json
{
  "decision": "confirm_execution",
  "confidence": 0.82,
  "allowed_action": "confirm_execution",
  "reason": "User clearly asks to proceed with the shown parameters.",
  "missing_inputs": [],
  "next_mutation": "execute_second_level_skill",
  "risk": "high",
  "source": "llm_agent",
  "model_provider": "configured-default",
  "safety_blocks": []
}
```

Rules:

- A decision not present in `allowed_actions` is blocked.
- Ambiguous or question replies return no mutation action.
- Remote install, dependency install, execution, save, and trigger mutations require explicit state-appropriate confirmation.
- Low confidence, invalid JSON, schema mismatch, and unavailable LLM return fallback evidence and do not imply success.

## Tool Argument Policy Contract

Inputs:

- user text and original request
- known confirmed inputs and defaults
- target tool name and schema
- Skill manifest/SKILL.md/input schema or second-level definition
- provider contract, including schema fields, nested fields, required groups, oneOf/anyOf alternatives, provider mappings, output verification, and command placeholder list when applicable
- resolver declarations such as `geo_coordinates`, including source fields, target fields, minimum confidence, timeout, and ambiguity behavior

Output:

```json
{
  "normalized_inputs": {
    "domain": "weather",
    "resource": "forecast",
    "query": "Shanghai weather tomorrow",
    "constraints": {
      "location": "Shanghai",
      "date_range": "tomorrow"
    },
    "adapter_config": {
      "location": "Shanghai"
    }
  },
  "field_sources": [],
  "missing_inputs": [],
  "schema_errors": [],
  "confidence": 0.84,
  "reason": "Mapped natural-language weather request to business data route.",
  "fallback_reason": "",
  "safety_blocks": [],
  "provider_config": {
    "location": "Shanghai",
    "latitude": 31.2304,
    "longitude": 121.4737,
    "timezone": "Asia/Shanghai"
  },
  "resolver_evidence": [
    {
      "resolver_type": "geo_coordinates",
      "source_field": "location",
      "input_value": "Shanghai",
      "canonical_name": "Shanghai",
      "latitude": 31.2304,
      "longitude": 121.4737,
      "timezone": "Asia/Shanghai",
      "confidence": 0.86,
      "source": "generic_geo_resolver"
    }
  ],
  "source": "llm_agent",
  "model_provider": "configured-default"
}
```

Rules:

- Required unresolved fields stay in `missing_inputs`.
- Fields outside the target schema are discarded or moved only into explicitly supported provider config.
- Accepted fields and provider config fields are derived from the active contract. The mapper must not use a fixed list of business field names.
- Nested object paths, arrays, enums, required groups, and oneOf/anyOf alternatives are contract-defined. Missing required alternatives block execution and request clarification/recovery.
- Provider/tool contract errors block success.
- Fallback does not claim LLM understanding success.

## Provider Execution Contract

Provider-backed Skills may declare technical execution mapping in their provider contract:

```json
{
  "execution": {
    "type": "http",
    "method": "GET",
    "url": "https://provider.example/v1/search",
    "timeout_seconds": 30,
    "params": {
      "q": "{{adapter_config.search_text}}"
    },
    "records": {
      "array_path": "items",
      "fields": {
        "id": "{{item.id}}",
        "title": "{{item.title}}",
        "source_url": "{{item.url}}",
        "extra": {
          "published_at": "{{item.published_at}}"
        }
      }
    }
  }
}
```

Rules:

- The execution contract is technical protocol mapping only. It must not encode user intent, business routing, fixed validation prompts, or default business parameters.
- The runtime reads request and response mapping from the active contract. It must not branch on concrete Skill ids, providers, cities, or business scenarios.
- Timeout source and resolved provider config must be recorded in evidence.

## Provider Output Verification Contract

Provider-backed Skills may declare output checks:

```json
{
  "output_verification": {
    "coverage": [
      {
        "input": {"path": "adapter_config.required_value"},
        "record": {"paths": ["extra.value", "value"]}
      }
    ]
  }
}
```

Rules:

- Coverage checks compare contract-declared normalized/provider inputs against contract-declared output record paths.
- Specialized expansion such as a date range is allowed only when the active contract declares the expansion operation and source paths.
- Missing coverage returns `failed`, `partial`, `unsupported`, or `requires_clarification`; it must not be reported as success.

## Resolver Contract

Skills and tools may declare generic resolvers. Example:

```json
{
  "resolvers": [
    {
      "type": "geo_coordinates",
      "source_fields": ["location", "city", "destination", "query"],
      "target_fields": ["location", "latitude", "longitude", "timezone"],
      "required": true,
      "min_confidence": 0.55,
      "on_ambiguous": "ask_user"
    }
  ]
}
```

Rules:

- Runtime recognizes resolver contract fields, not concrete providers or cities.
- Resolver output must include canonical place, latitude, longitude, timezone or provider-equivalent fields, confidence, and evidence.
- Ambiguous, missing, low-confidence, or schema-invalid resolver output creates recoverable pending state.
- Provider-specific code may consume resolved coordinates when present, but must not contain city/provider validation prompt branches.

## Recoverable Failure Contract

Recoverable failures store pending state with:

```json
{
  "pending_state": "execution_recovery_choice",
  "failure_type": "provider_timeout",
  "failure_evidence": {},
  "recovery_options": ["wait", "retry", "switch_capability", "remote_search", "degrade_continue", "cancel"]
}
```

User-facing responses summarize reason, impact, options, and next step; they must not expose internal JSON as the only answer or describe failure as success.

## Caller Requirements

### `/api/chat`

- Pending interaction handling must call dialog policy before mutation.
- Candidate confirmation, input completion, parameter confirmation, remote/dependency confirmation, post-execution review, trigger clarification/confirmation, and clarification continuation must attach policy evidence.
- Execution may start only after policy decision plus allowed-action guardrail approve it.

### `data_ingest_fetch`

- Natural-language query, domain/resource, provider mode, constraints, and adapter config normalization should call tool argument policy.
- Empty provider output, wrong location, mock/demo, placeholder, or provider error remains failure.

### P2-2 Acquisition And P2-5 Auto-Compose

- Verification inputs and generated validation inputs should come from policy mapping where natural-language constraints are present.
- Remote/dependency pending continuation must keep P2-10 evidence and confirmation semantics.

### P2-7 Triggers

- Trigger target, schedule, input overrides, and control action mapping should use policy decisions.
- Trigger create/control remains confirmation-gated.

### Remote Command Skill CLI Placeholders

- Placeholder substitution should use policy mapping from confirmed inputs and provider/command schema.
- Unresolved placeholders block verification with structured evidence.

## Failure Contract

Return or record structured failure/waiting input when any of these occur:

- LLM unavailable, timeout, invalid JSON, low confidence, or schema mismatch.
- Disallowed action for pending state.
- Missing required input.
- Provider/tool contract violation.
- Empty, wrong-location, mock/demo, placeholder, help/usage, command-not-found, no-result, or provider-error output.
- Unresolved command placeholder.
