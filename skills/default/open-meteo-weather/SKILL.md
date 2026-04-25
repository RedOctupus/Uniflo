---
name: "open-meteo-weather"
description: "Provider-backed Open-Meteo weather forecast skill for natural-language weather requests."
---

# open-meteo-weather

- skill_id: `skills/default/open-meteo-weather`
- platform: `weather`
- category: `forecast`
- output_schema: `DataResult@v1`

```json
{
  "name": "open-meteo-weather",
  "description": "Fetch real weather forecasts through the Open-Meteo provider.",
  "steps": [
    {
      "id": "fetch_open_meteo_forecast",
      "tool": "data_ingest_fetch",
      "args": {
        "platform": "weather",
        "category": "forecast",
        "query": "{{query}}",
        "ttl_seconds": 1800,
        "force_refresh": false,
        "adapter_name": "open_meteo"
      },
      "description": "Call the Open-Meteo connector and return DataResult JSON."
    }
  ],
  "parameters": {
    "query": {
      "type": "string",
      "description": "Natural-language weather forecast request."
    }
  }
}
```
