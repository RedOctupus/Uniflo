# Contract: P2-7 Task Triggers

## API Surface

### Create Trigger

`POST /task-triggers`

Request:

```json
{
  "user_id": "default_user",
  "asset_id": "psa_...",
  "trigger_type": "one_shot",
  "schedule": {"run_at": "2026-04-26T00:00:00Z"},
  "timezone": "Asia/Shanghai",
  "input_values": {"query": "上海明天天气"}
}
```

Response success includes `status=success` and `trigger`.

### List Triggers

`GET /task-triggers/{user_id}`

Returns all non-deleted triggers for the user.

### Detail

`GET /task-triggers/{user_id}/{trigger_id}`

Returns the trigger or structured not-found failure.

### Control

`POST /task-triggers/{user_id}/{trigger_id}/pause`  
`POST /task-triggers/{user_id}/{trigger_id}/resume`  
`POST /task-triggers/{user_id}/{trigger_id}/disable`

### Delete

`DELETE /task-triggers/{user_id}/{trigger_id}`

Deletes the trigger record.

### Run Due

`POST /task-triggers/run-due`

Request may include `now` and `user_id`. Returns attempted, skipped, and failed trigger results.

### Manual Fire

`POST /task-triggers/{user_id}/{trigger_id}/fire`

Executes one active trigger immediately through personal-space asset execution.

## Runtime Tools

- `task_trigger_create`
- `task_trigger_list`
- `task_trigger_get`
- `task_trigger_control`
- `task_trigger_run_due`
- `task_trigger_fire`

All tools return structured JSON matching API result models.

## Chat Contract

Trigger creation and control use `pending_interaction` state with:

- `state_type=trigger_confirmation`
- proposed action: `create`, `pause`, `resume`, or `disable`
- candidate trigger or target trigger
- confirmation text and missing fields

No trigger is created or changed until explicit confirmation is received in the matching pending state.
