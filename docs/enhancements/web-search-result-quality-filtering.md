# Web Search Result Quality Filtering

## Summary

During P3.3 family-trip validation, `web_search` returned unrelated and
low-quality results, including spam/adult-looking pages, before the model found
usable sources.

## Impact

This does not block the asset/workflow/skill orchestration path, but it affects
answer quality, latency, and user trust. The model can often work around noisy
results, but the system should not rely only on the model to filter bad search
output.

## Status

Deferred.

## Possible Fix

Add lightweight result filtering before results reach the model:

- block obvious spam/adult domains and page titles
- prefer official, local government, known map/travel, or reputable review
  sources for local planning
- cap repeated low-quality search attempts
- record filtered result counts for debugging

