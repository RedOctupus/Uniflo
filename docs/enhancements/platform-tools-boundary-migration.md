# Platform Tools Boundary Migration

## Summary

`uniflo/agent/tools/` is currently the active tool implementation used by the
agent runtime. This is acceptable while only the agent loop calls tools. Once
other product modules need to call tools directly, the shared tool contracts and
implementations should move to `uniflo/tools/`.

## Trigger

Start this migration only when there is at least one real non-agent caller, such
as:

- workflow/Application executor outside the chat agent
- trigger execution that invokes tools directly
- asset processing or indexing jobs that need tools
- backend APIs that run tools without going through the agent conversation loop

Do not move tools only for directory cleanup.

## Impact

Moving too early risks breaking the verified agent runtime. Moving at the right
time makes tools platform capabilities instead of private agent internals.

## Status

Deferred.

## Possible Fix

1. Define stable tool base classes, schemas, registry, and execution contracts
   in `uniflo/tools/`.
2. Move or re-export implementations from `uniflo/agent/tools/`.
3. Update the agent runtime to import through the platform boundary.
4. Update new non-agent callers to use the same registry/contracts.
5. Keep backward-compatible imports temporarily if needed.
6. Remove `uniflo/agent/tools/` only after tests and runtime validation pass.
