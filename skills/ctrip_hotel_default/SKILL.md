---
name: "ctrip-hotel-default"
description: "携程酒店采集 skill，输出统一 DataResult。"
---

# ctrip-hotel-default

- skill_id: `ctrip_hotel_default`
- platform: `ctrip`
- category: `hotel`
- output_schema: `DataResult@v1`

```json
{
  "name": "ctrip-hotel-default",
  "description": "携程酒店采集 skill，输出统一 DataResult。",
  "steps": [
    {
      "id": "collect_data",
      "tool": "data_ingest_fetch",
      "args": {
        "platform": "ctrip",
        "category": "hotel",
        "query": "{{query}}",
        "ttl_seconds": 3600,
        "adapter_name": "mock"
      },
      "description": "Fetch hotel records from Ctrip adapter."
    }
  ],
  "parameters": {
    "query": {
      "type": "string",
      "description": "Search query"
    }
  }
}
```
