# TraceRecord Contract

Producer:
- orchestration

Consumer:
- audit_trace
- frontend_client

Required fields:
- `task_id`
- `workflow_id`
- `step_id`
- `tool_or_skill_id`
- `input_summary`
- `output_summary`
- `status`
- `started_at`
- `finished_at`
- `artifact_path`
