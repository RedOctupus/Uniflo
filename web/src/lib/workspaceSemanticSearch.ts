import {
  fetchWorkspaceSearch,
  fetchWorkspaceSemanticRank,
  type SemanticSearchCandidateRow,
  type WorkspaceSearchHit,
  type WorkspaceSearchOptions,
} from "@/lib/api";

export type WorkspaceSemanticSearchResult = {
  hits: WorkspaceSearchHit[];
  truncated: boolean;
  scanned: number;
  rankedByAi: boolean;
  candidateCount: number | null;
  coarseExpansion: string[] | null;
  coarseExpansionWarning: string | null;
  semanticWarning: string | null;
};

/** File Hub / Library 共用的语义本地搜索：粗筛 →（可选）LLM 按内容排序。 */
export async function runWorkspaceSemanticSearch(
  term: string,
  rootId: string,
  opts: WorkspaceSearchOptions & { signal?: AbortSignal },
): Promise<WorkspaceSemanticSearchResult> {
  const quick = await fetchWorkspaceSearch(term, rootId, {
    ...opts,
    semantic: true,
    semanticQuick: true,
  });
  if (opts.signal?.aborted) {
    return {
      hits: [],
      truncated: false,
      scanned: 0,
      rankedByAi: false,
      candidateCount: null,
      coarseExpansion: null,
      coarseExpansionWarning: null,
      semanticWarning: null,
    };
  }

  let hits = quick.data;
  let rankedByAi = false;
  let semanticWarning =
    typeof quick.semantic_warning === "string" ? quick.semantic_warning : null;

  if (quick.rank_pending && quick.candidates?.length) {
    try {
      const ranked = await fetchWorkspaceSemanticRank(term, rootId, quick.candidates, {
        rerankModel: opts.rerankModel,
        signal: opts.signal,
      });
      if (!opts.signal?.aborted) {
        hits = ranked.data;
        rankedByAi = Boolean(ranked.ranked_by_ai);
        if (ranked.semantic_warning) {
          semanticWarning = ranked.semantic_warning;
        }
      }
    } catch (rankErr) {
      if (
        (typeof DOMException !== "undefined" &&
          rankErr instanceof DOMException &&
          rankErr.name === "AbortError") ||
        (rankErr instanceof Error && rankErr.name === "AbortError")
      ) {
        throw rankErr;
      }
      semanticWarning = semanticWarning ?? "rank_failed";
      hits = quick.data;
      rankedByAi = false;
    }
  }

  return {
    hits,
    truncated: quick.truncated,
    scanned: quick.scanned,
    rankedByAi,
    candidateCount: typeof quick.candidate_count === "number" ? quick.candidate_count : null,
    coarseExpansion:
      Array.isArray(quick.semantic_expansion) && quick.semantic_expansion.length > 0
        ? quick.semantic_expansion
        : null,
    coarseExpansionWarning:
      typeof quick.semantic_expansion_warning === "string"
        ? quick.semantic_expansion_warning
        : null,
    semanticWarning,
  };
}

export type { SemanticSearchCandidateRow };
