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
- Skill manifest/input schema or second-level definition
- provider contract and command placeholder list when applicable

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
  "source": "llm_agent",
  "model_provider": "configured-default"
}
```

Rules:

- Required unresolved fields stay in `missing_inputs`.
- Fields outside the target schema are discarded or moved only into explicitly supported provider config.
- Provider/tool contract errors block success.
- Fallback does not claim LLM understanding success.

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
