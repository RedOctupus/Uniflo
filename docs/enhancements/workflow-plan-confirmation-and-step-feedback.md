# Workflow Plan Confirmation and Step Feedback

## Summary

For complex multi-step requests, the agent currently may plan and execute in one
continuous flow. A better product flow is to show the generated plan to the user
first, ask for confirmation or edits, then execute the plan step by step with
visible progress feedback.

## Impact

This is not required for P3.3 runner guard validation, but it is important for
trust, controllability, and future UI workflows. It also reduces wasted tool
calls when the generated plan does not match user intent.

## Status

Deferred.

## Desired Behavior

1. For complex requests, generate a workflow/capability plan.
2. Present the plan to the user before execution.
3. Ask the user to confirm, edit, or cancel.
4. After confirmation, execute each stage.
5. Emit visible feedback for every stage, such as:
   - started
   - waiting on tool
   - completed
   - blocked / needs user input
6. Continue to ask whether the completed reusable flow should be saved as an
   Application only after successful execution.

## Possible Fix

Introduce a plan-confirmation state in the agent loop or workflow tool, then add
trace events and UI affordances for staged execution. This should be designed
with the future frontend Application save card rather than bolted only into
prompt text.

