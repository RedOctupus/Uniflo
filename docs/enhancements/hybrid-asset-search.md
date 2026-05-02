# Hybrid Asset Search

## Summary

P3.3 starts with deterministic keyword search for user assets. The final search
shape should become hybrid retrieval: structured keyword scoring plus semantic
embedding retrieval, with optional recency and asset-type weighting.

## Current First Version

The first P3.3 version should keep search simple:

```text
LLM rewrites the user request into a short keyword query
-> assets.search matches title, description, path, and metadata
-> agent reads the returned SKILL.md path when an Application fits
```

This keeps the main agent loop easy to debug and avoids introducing an
embedding provider, vector store, index lifecycle, or rebuild policy before the
asset loop is proven.

## Future Target

The later search layer should support:

- keyword matching over structured fields;
- aliases or generated keywords for Applications and Skills;
- semantic embeddings for descriptions and source workflow summaries;
- optional Chinese tokenization or character n-grams;
- recency and usage-frequency weighting;
- asset-type weighting, for example prioritizing Applications for complex
  multi-step requests;
- explainable match output showing why an asset was selected.

The expected final score shape is hybrid:

```text
final_score =
  keyword_score
  + embedding_score
  + recency_score
  + usage_score
  + asset_type_weight
```

## Open Design Questions

- Where should embedding vectors be stored inside the workspace?
- Should embeddings be generated when assets are saved, lazily on first search,
  or by a background rebuild job?
- Which provider supplies embeddings when the user has no configured embedding
  model?
- How should asset edits, deletes, and Application rewrites invalidate vectors?
- How should search work offline or when embedding generation fails?

## Status

Deferred. This is not part of P3.3 first cut. Revisit after keyword-based
`assets.search` is implemented and validated with real saved Applications.
