---
name: "xiaohongshu-content-default"
description: "小红书内容采集 skill，输出统一 DataResult。"
---

# xiaohongshu-content-default

- skill_id: `xiaohongshu_content_default`
- platform: `xiaohongshu`
- category: `content`
- output_schema: `DataResult@v1`

```json
{
  "name": "xiaohongshu-content-default",
  "description": "小红书内容采集 skill，输出统一 DataResult。",
  "steps": [
    {
      "id": "collect_data",
      "tool": "data_ingest_fetch",
      "args": {
        "platform": "xiaohongshu",
        "category": "content",
        "query": "{{query}}",
        "ttl_seconds": 1800,
        "adapter_name": "mock"
      },
      "description": "Fetch content records from Xiaohongshu adapter."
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
