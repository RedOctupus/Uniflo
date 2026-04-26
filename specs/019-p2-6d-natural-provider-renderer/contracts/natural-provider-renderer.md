# Contract: Natural Provider Renderer

## `/api/chat` Pending-State Continuation

All pending-state continuations share the existing `/api/chat` response shape and add metadata:

```json
{
  "content": "user-facing text",
  "status": "waiting_input | success | failed",
  "requires_input": true,
  "metadata": {
    "pending_state": "candidate_confirmation",
    "dialog_intent": {
      "intent": "confirm_candidate",
      "confidence": 0.9,
      "source": "deterministic",
      "safe_to_advance": true
    },
    "candidate_presentation": {
      "name": "Weather Forecast",
      "source": "local_second_level_definition",
      "provider": "open_meteo",
      "required_inputs": ["query"],
      "risks": []
    }
  }
}
```

## Parameter Extraction

Candidate confirmation and input completion return:

```json
{
  "metadata": {
    "pending_state": "parameter_confirmation",
    "inputs": {
      "query": "上海明天天气"
    },
    "parameter_extraction": {
      "source": "deterministic",
      "missing_inputs": [],
      "ignored_reply_as_dialog_intent": true
    }
  }
}
```

Confirmation text such as `用第一个`, `确认执行`, and `没问题，开始吧` must not be added to `query`.

## Candidate Presentation

Every second-level candidate response should include:

- display name
- match reason
- source
- provider/data source
- required inputs
- expected output
- risks and limitations

Mock/demo candidates must be labeled in content and metadata.

## Execution Rendering

Execution review responses include:

```json
{
  "content": "上海明天天气：最高... 数据源：Open-Meteo。是否保存...",
  "metadata": {
    "rendered_execution": {
      "user_facing_answer": "上海明天天气...",
      "data_source_summary": "open_meteo real provider",
      "limitations": [],
      "artifact_refs": ["..."],
      "renderer_source": "deterministic"
    },
    "execution": {
      "status": "completed"
    }
  }
}
```

Raw execution evidence remains available in metadata. The user-facing answer must not be only long JSON.

## Provider Policy

- Weather forecast fallback defaults to `open_meteo` or `http_open_meteo`.
- Mock fallback is allowed only when explicitly requested through creation request or development/mock allowance.
- Provider failure returns structured failure or a clear user-facing error; it must not be converted into mock success.
