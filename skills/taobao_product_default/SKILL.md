---
name: "taobao-product-default"
description: "淘宝商品采集 skill，输出统一 DataResult。"
---

# taobao-product-default

- skill_id: `taobao_product_default`
- platform: `taobao`
- category: `product`
- output_schema: `DataResult@v1`

```json
{
  "name": "taobao-product-default",
  "description": "淘宝商品采集 skill，输出统一 DataResult。",
  "steps": [
    {
      "id": "collect_data",
      "tool": "data_ingest_fetch",
      "args": {
        "platform": "taobao",
        "category": "product",
        "query": "{{query}}",
        "ttl_seconds": 1800,
        "adapter_name": "mock"
      },
      "description": "Fetch product records from Taobao adapter."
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
