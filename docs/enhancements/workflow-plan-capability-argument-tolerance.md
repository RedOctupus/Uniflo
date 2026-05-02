# Workflow Plan Capability Argument Tolerance

## Summary

During P3.3 natural-language validation, the model first called
`workflow.plan_capabilities` with `plan.request` and `plan.context`, while the
tool required `plan.task` or `plan.goal`. The model recovered on the next
iteration by calling the tool again with valid arguments.

## Impact

This does not block the main workflow chain because the model can self-correct,
but it adds an extra model/tool round trip and makes traces noisier.

## Status

Deferred.

## Possible Fix

Add a small compatibility layer in `WorkflowTool` that maps `plan.request` to
`plan.task` when `task` and `goal` are missing, or tighten the tool schema and
lifecycle instructions so the model emits valid arguments on the first call.

