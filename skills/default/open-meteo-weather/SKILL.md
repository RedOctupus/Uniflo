---
name: "open-meteo-weather"
description: "Provider-backed Open-Meteo weather forecast skill for natural-language weather requests."
---

# open-meteo-weather

- skill_id: `skills/default/open-meteo-weather`
- platform: `weather`
- category: `forecast`
- output_schema: `DataResult@v1`
- provider contract: declares required geo fields, single-date or range alternatives, HTTP request mapping, response record mapping, and output coverage verification.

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
        "adapter_name": "open_meteo",
        "adapter_config": "{{adapter_config}}",
        "provider_config_schema": {
          "required": ["latitude", "longitude"],
          "required_one_of": [
            ["target_date"],
            ["date_range.start", "date_range.end"],
            ["start_date", "end_date"]
          ],
          "fields": {
            "location": {"type": "string"},
            "latitude": {"type": "number"},
            "longitude": {"type": "number"},
            "timezone": {"type": "string"},
            "target_date": {"type": "string", "format": "date"},
            "date_range": {
              "type": "object",
              "properties": {
                "start": {"type": "string", "format": "date"},
                "end": {"type": "string", "format": "date"}
              }
            },
            "start_date": {"type": "string", "format": "date"},
            "end_date": {"type": "string", "format": "date"}
          }
        },
        "resolvers": [
          {
            "type": "geo_coordinates",
            "source_fields": ["location", "city", "destination", "query"],
            "target_fields": ["location", "latitude", "longitude", "timezone"],
            "required": true,
            "min_confidence": 0.55,
            "timeout_seconds": 8.0,
            "on_ambiguous": "ask_user"
          }
        ]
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
