# WorkflowState Contract

Producer:
- orchestration

Consumer:
- audit_trace
- frontend_client

Required fields:
- `task_id`
- `workflow_id`
- `request_context`
- `collected_data`
- `normalized_entities`
- `final_result`
- `trace_refs`
