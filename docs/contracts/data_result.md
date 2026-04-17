# DataResult Contract

Producer:
- data_ingest

Consumer:
- business_logic
- orchestration

Required fields:
- `batch_id`
- `query`
- `platform`
- `category`
- `fetched_at`
- `ttl_seconds`
- `is_cached`
- `total`
- `records`
- `errors`

Rules:
- `total == len(records)`
- 数据接入模块只输出结构化对象，不输出自由文本替代记录数组
