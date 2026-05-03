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

Likely areas to inspect:

- Whether route unmount closes the active SSE request and aborts the browser
  fetch/controller.
- Whether chat state is held only in page-local React state instead of a
  session-level store.
- Whether `/v1/chat/completions` streaming completion is persisted in a way the
  Web UI can reload by `session_id`.
- Whether existing session history APIs can distinguish `running`, `failed`,
  and `completed` assistant turns.

## Desired Fix Direction

- Keep in-flight chat request state outside the page component that unmounts on
  navigation.
- Persist assistant turns progressively or on completion so the session can be
  recovered after stream interruption.
- Add a reconnect/reload path when returning to a session that has a pending
  assistant turn.
- Add regression coverage for navigating away during a streaming response and
  returning after completion.

## Status

Open. Needs reproduction against the Web UI and a minimal fix in the chat
session/stream lifecycle.
