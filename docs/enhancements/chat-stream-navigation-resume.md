# Chat Stream Navigation Resume

## Context

The Web UI can lose an in-flight chat response when the user navigates away
from the active chat page and then returns before the agent finishes.

Observed scenario:

- User sends a natural language request in the AI chat page.
- Assistant enters the in-progress state and shows the Uniflo loading card.
- User switches to another page while the request is still running.
- User returns to the original chat/session page.
- The in-progress assistant turn appears interrupted and no final result is
  rendered.

Screenshot reference from the report:

```text
截屏2026-05-03 19.08.31.png
截屏2026-05-04 01.21.14.png
```

## Impact

This makes long-running real tasks unreliable from the user's perspective. The
backend may still be processing, but the frontend loses the active stream or
does not recover the final assistant message after remount/navigation.

The failure is especially visible for slower tasks such as workspace inspection
requests, for example:

```text
用户目录有哪些占用空间大的项目或文件
```

## Expected Behavior

- Navigating away should not cancel the server-side agent run unless the user
  explicitly stops it.
- Returning to the chat/session should reattach to the active stream when
  possible, or poll/reload the final message after the run completes.
- The UI should show a clear running/reconnecting/completed/failed state instead
  of leaving a dead loading card with no result.
- A completed response should be persisted and visible even if the original SSE
  connection was closed by route unmounting.

## Investigation Notes

Confirmed failure causes:

- Route unmount can close the browser-side SSE consumer while the backend turn
  continues.
- Chat state was too tied to the page component; returning to `/` could select
  an empty local view even though the backend session JSONL contained a
  checkpoint.
- Backend session files already recorded chat messages, but the Web UI needed a
  read-only session snapshot API keyed by chat `session_id`.
- Disconnect and explicit user cancellation needed separate semantics:
  navigating away should not cancel the backend task, while Stop should.
- Empty assistant tool-call messages from raw agent history could render as
  blank Uniflo bubbles unless the visible transcript projection filters them.
- A progress-only/tool-only stream could suppress the final visible
  `OutboundMessage.content`, because prior progress/thinking events were
  incorrectly treated as assistant content.

## Implemented Fix

- Added backend chat session resume APIs:
  - `GET /api/chat/sessions/{session_id}` returns a read-only snapshot with
    messages, safe metadata, and `idle` / `streaming` / `interrupted` /
    `cancelled` status.
  - `POST /api/chat/sessions/{session_id}/cancel` is the only explicit cancel
    path for active chat tasks.
- Added active chat task tracking in the API server so Stop can cancel the
  correct in-flight task without tying chat recovery to Run records.
- Added draft checkpoint writes during streaming token deltas so a remount or
  reload can recover visible assistant draft text.
- Changed SSE disconnect handling so backend work can continue and session
  checkpoints can still be saved, but late SSE events are dropped instead of
  accumulating in an unconsumed queue.
- Added `stream_had_content` tracking so progress/thinking/heartbeat events do
  not suppress a final visible assistant message for turns that only produce
  final `OutboundMessage.content`.
- Preserved visible assistant draft text when later tool checkpoints contain
  empty assistant content.
- Added explicit `cancelled` Run status and `run_cancelled` trace events for
  Stop/cancellation paths.
- Added frontend session lifecycle state:
  - active `sessionId` is persisted in browser storage;
  - the chat page fetches backend snapshots on mount/session switch;
  - right-sidebar history entries switch to and load the matching backend
    session;
  - stream state lives in `ChatStreamContext`, outside `AIHome` page-local
    state;
  - Stop calls the backend cancel endpoint before aborting the local stream.
- Filtered empty assistant messages in restored history so raw tool-call
  assistant messages do not render blank bubbles.
- Added frontend tests for snapshot normalization, history persistence, and
  `AIHome` resume behavior.

## Validation

Automated checks run after the fix:

```text
uv run pytest tests/test_api_chat_streaming.py tests/test_p1_runs_and_skills.py -q
25 passed

cd web && npm test -- --run
7 passed

cd web && npm run build
passed
```

Real-browser E2E checks covered:

- Send a real streaming chat from AI Home.
- Confirm user message, assistant draft/progress/thinking/raw stream, and Stop
  state are visible.
- Navigate to `/storage` during streaming.
- Return to `/` and confirm the same session restores from backend snapshot
  instead of showing the welcome state.
- Reload and confirm completed sessions restore with no stale
  `runtime_checkpoint`.
- Click Stop and confirm UI returns to non-streaming, backend snapshot is
  `cancelled`, session metadata has `cancelled: true`, and Run/Trace contain
  cancellation semantics.
- Reproduce a progress-only final-content path and confirm final visible
  assistant content reaches the SSE response instead of leaving only the user
  bubble.

## Remaining Notes

- This is a resume/reload implementation, not a true SSE cursor reattach
  protocol. Returning to a running session reloads the latest backend snapshot
  and polls while status remains `streaming`; it does not replay every missed
  SSE chunk.
- Chat resume intentionally does not depend on Run records. A chat can have
  zero, one, or multiple Runs; Runs remain execution/audit records.
- Multi-tab ownership and exactly-once token replay are still future
  enhancements if Uniflo needs collaborative or multi-device streaming.

## Status

Closed. Implemented and validated in commit `8a914982` (`Fix chat stream resume
lifecycle`) on `dev0.0.3`.
